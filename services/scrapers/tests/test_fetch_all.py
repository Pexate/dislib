import json
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scrapers import discogsdb_client, fetch_all, musicbrainz_client


def test_enrich_library_adds_album_and_track_sources_without_reorganizing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = {
        "schema_version": 1,
        "albums": [
            {
                "title": "Fast Record",
                "artist": "The Band",
                "date": "2024",
                "genres": ["punk"],
                "tracks": [
                    {
                        "title": "First Song",
                        "artist": "The Band",
                        "track_number": 1,
                        "file": "first.mp3",
                    }
                ],
            }
        ],
        "errors": [],
    }
    monkeypatch.setattr(
        fetch_all.mbz,
        "fetch_album_full",
        lambda artist, title: {
            "source": "musicbrainz",
            "title": title,
            "tags": ["Crust", "Punk"],
        },
    )
    monkeypatch.setattr(
        fetch_all.dgs,
        "fetch_album_full",
        lambda artist, title: {
            "source": "discogs",
            "id": 42,
            "genres": ["Punk", "Hardcore"],
            "styles": ["Powerviolence"],
            "tracklist": [
                {"position": "1", "title": "First Song", "duration": "0:45"}
            ],
        },
    )
    monkeypatch.setattr(
        fetch_all.lfm,
        "fetch_album_full",
        lambda artist, title: {
            "source": "lastfm",
            "tags": [{"name": "D-beat", "weight": 20}, {"name": "punk", "weight": 5}],
        },
    )
    mb_track = Mock()
    lastfm_track = Mock()
    monkeypatch.setattr(fetch_all.mbz, "fetch_track_full", mb_track)
    monkeypatch.setattr(fetch_all.lfm, "fetch_track_full", lastfm_track)

    enriched = fetch_all.enrich_library(library, verbose=True)

    assert enriched is library
    assert set(enriched) == {"schema_version", "albums", "errors"}
    album = enriched["albums"][0]
    assert album["date"] == "2024"
    assert album["genres"] == [
        "Crust",
        "D-beat",
        "Hardcore",
        "Powerviolence",
        "punk",
    ]
    assert album["sources"]["musicbrainz"]["title"] == "Fast Record"
    assert album["sources"]["discogs"]["id"] == 42
    assert album["sources"]["lastfm"]["source"] == "lastfm"
    mb_track.assert_not_called()
    lastfm_track.assert_not_called()
    track = album["tracks"][0]
    assert track["file"] == "first.mp3"
    assert track["sources"] == {
        "musicbrainz": None,
        "discogs": {
            "source": "discogs",
            "release_id": 42,
            "position": "1",
            "title": "First Song",
            "duration": "0:45",
        },
        "lastfm": None,
    }
    output = capsys.readouterr().out
    assert "[album 1/1] The Band - Fast Record" in output
    assert "musicbrainz: querying..." in output
    assert "musicbrainz: matched in" in output
    assert "[track 1/1] First Song" in output
    assert "individual track lookups disabled" in output


def test_per_track_searches_can_be_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    library = {
        "albums": [
            {
                "title": "Fast Record",
                "artist": "The Band",
                "genres": [],
                "tracks": [{"title": "First Song"}],
            }
        ]
    }
    monkeypatch.setattr(fetch_all.mbz, "fetch_album_full", lambda *args: None)
    monkeypatch.setattr(fetch_all.dgs, "fetch_album_full", lambda *args: None)
    monkeypatch.setattr(fetch_all.lfm, "fetch_album_full", lambda *args: None)
    mb_track = Mock(
        return_value={"source": "musicbrainz", "mbid": "recording-id"}
    )
    lastfm_track = Mock(
        return_value={"source": "lastfm", "tags": [{"name": "punk"}]}
    )
    monkeypatch.setattr(fetch_all.mbz, "fetch_track_full", mb_track)
    monkeypatch.setattr(fetch_all.lfm, "fetch_track_full", lastfm_track)

    enriched = fetch_all.enrich_library(library, per_track=True)

    mb_track.assert_called_once_with("The Band", "First Song", "Fast Record")
    lastfm_track.assert_called_once_with("The Band", "First Song")
    assert enriched["albums"][0]["tracks"][0]["sources"]["musicbrainz"]["mbid"] == (
        "recording-id"
    )
    assert enriched["albums"][0]["tracks"][0]["sources"]["lastfm"]["tags"] == [
        {"name": "punk"}
    ]


def test_enrich_library_file_writes_separate_catalog(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    input_path = tmp_path / "music_library.json"
    input_path.write_text(
        json.dumps({"schema_version": 1, "albums": [], "errors": []}),
        encoding="utf-8",
    )

    output_path = fetch_all.enrich_library_file(input_path, verbose=True)

    assert output_path == tmp_path / "music_library_enriched.json"
    assert json.loads(input_path.read_text(encoding="utf-8"))["albums"] == []
    assert json.loads(output_path.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "albums": [],
        "errors": [],
    }
    output = capsys.readouterr().out
    assert f"Loading library: {input_path}" in output
    assert f"Writing enriched library: {output_path}" in output
    assert f"Finished: {output_path}" in output


def test_enrich_library_preserves_local_genres_when_sources_have_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(fetch_all.mbz, "fetch_album_full", lambda *args: None)
    monkeypatch.setattr(fetch_all.dgs, "fetch_album_full", lambda *args: None)
    monkeypatch.setattr(fetch_all.lfm, "fetch_album_full", lambda *args: None)
    library = {
        "albums": [
            {"title": "Record", "artist": "Band", "genres": ["Punk"], "tracks": []}
        ]
    }

    enriched = fetch_all.enrich_library(library)

    assert enriched["albums"][0]["genres"] == ["Punk"]


def test_album_sources_are_fetched_concurrently(monkeypatch: pytest.MonkeyPatch) -> None:
    barrier = Barrier(3)

    def fetch(source: str, *args: str) -> dict[str, str]:
        barrier.wait(timeout=2)
        return {"source": source, "tags": []}

    monkeypatch.setattr(
        fetch_all.mbz, "fetch_album_full", lambda *args: fetch("musicbrainz", *args)
    )
    monkeypatch.setattr(
        fetch_all.dgs, "fetch_album_full", lambda *args: fetch("discogs", *args)
    )
    monkeypatch.setattr(
        fetch_all.lfm, "fetch_album_full", lambda *args: fetch("lastfm", *args)
    )
    library = {
        "albums": [
            {"title": "Record", "artist": "Band", "genres": [], "tracks": []}
        ]
    }

    enriched = fetch_all.enrich_library(library)

    assert {
        source: enriched["albums"][0]["sources"][source]["source"]
        for source in ("musicbrainz", "discogs", "lastfm")
    } == {
        "musicbrainz": "musicbrainz",
        "discogs": "discogs",
        "lastfm": "lastfm",
    }


def test_musicbrainz_lookup_selects_exact_album_and_track(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(musicbrainz_client.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        musicbrainz_client.mb,
        "search_release_groups",
        lambda **kwargs: {
            "release-group-list": [
                {"id": "wrong", "title": "Fast Records"},
                {
                    "id": "album-id",
                    "title": "Fast Record!",
                    "first-release-date": "2024",
                    "primary-type": "Album",
                },
            ]
        },
    )
    monkeypatch.setattr(
        musicbrainz_client.mb,
        "get_release_group_by_id",
        lambda mbid, includes: {
            "release-group": {"tag-list": [{"name": "punk"}]}
        },
    )
    monkeypatch.setattr(
        musicbrainz_client.mb,
        "search_recordings",
        lambda **kwargs: {
            "recording-list": [
                {"id": "wrong", "title": "First Songs"},
                {"id": "track-id", "title": "First Song", "length": "45000"},
            ]
        },
    )

    album = musicbrainz_client.fetch_album_full("The Band", "Fast Record")
    track = musicbrainz_client.fetch_track_full(
        "The Band", "First Song", "Fast Record"
    )

    assert album == {
        "source": "musicbrainz",
        "mbid": "album-id",
        "title": "Fast Record!",
        "date": "2024",
        "primary_type": "Album",
        "tags": ["punk"],
    }
    assert track == {
        "source": "musicbrainz",
        "mbid": "track-id",
        "title": "First Song",
        "length_ms": "45000",
        "first_release_date": None,
    }


def test_discogs_album_lookup_requires_matching_artist_and_title(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = SimpleNamespace(
        page=lambda page: [SimpleNamespace(id=1), SimpleNamespace(id=2)]
    )
    monkeypatch.setattr(discogsdb_client.d, "search", lambda *args, **kwargs: results)
    monkeypatch.setattr(
        discogsdb_client,
        "get_album_details",
        lambda release_id: {
            "source": "discogs",
            "id": release_id,
            "title": "Fast Record",
            "artists": [
                {"id": 7, "name": "Other Band" if release_id == 1 else "The Band"}
            ],
            "tracklist": [],
        },
    )

    album = discogsdb_client.fetch_album_full("The Band", "Fast Record")

    assert album is not None
    assert album["id"] == 2


@pytest.mark.parametrize(
    "library",
    [[], {}, {"albums": [None]}],
)
def test_enrich_library_rejects_invalid_library_shape(library: object) -> None:
    with pytest.raises(ValueError):
        fetch_all.enrich_library(library)
