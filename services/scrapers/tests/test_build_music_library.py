from pathlib import Path
from unittest.mock import patch

from mutagen import MutagenError
import pytest

from scrapers.build_music_library import scan_library


def test_scan_library_groups_and_sorts_tracks_by_album(tmp_path: Path) -> None:
    music_folder = tmp_path / "music"
    album_folder = music_folder / "record"
    album_folder.mkdir(parents=True)
    first = album_folder / "01.mp3"
    second = album_folder / "02.mp3"
    first.touch()
    second.touch()

    def fake_extract(path: Path) -> dict:
        track_number = 2 if path.name == "01.mp3" else 1
        return {
            "file": path.name,
            "title": f"Track {track_number}",
            "artist": "Band",
            "album": "Record",
            "album_artist": "Band",
            "track_number": track_number,
            "disc_number": 1,
            "date": "2020",
            "genres": ["punk"],
            "duration_seconds": 60,
        }

    with patch("scrapers.build_music_library.extract_metadata", side_effect=fake_extract):
        library = scan_library(music_folder)

    assert library["schema_version"] == 1
    assert library["errors"] == []
    assert len(library["albums"]) == 1
    album = library["albums"][0]
    assert (album["title"], album["artist"], album["date"]) == ("Record", "Band", "2020")
    assert album["genres"] == ["punk"]
    assert [track["track_number"] for track in album["tracks"]] == [1, 2]
    assert [track["file"] for track in album["tracks"]] == [
        "record/02.mp3",
        "record/01.mp3",
    ]


def test_scan_library_records_invalid_audio_and_skips_non_audio(tmp_path: Path) -> None:
    music_folder = tmp_path / "music"
    music_folder.mkdir()
    corrupt_audio = music_folder / "broken.flac"
    corrupt_audio.touch()
    (music_folder / "cover.jpg").touch()

    with patch(
        "scrapers.build_music_library.extract_metadata",
        side_effect=MutagenError("Invalid audio data"),
    ) as extract:
        library = scan_library(music_folder)

    extract.assert_called_once_with(corrupt_audio)
    assert library["albums"] == []
    assert library["errors"] == [
        {
            "file": "broken.flac",
            "error": "Invalid audio data",
        }
    ]


def test_scan_library_requires_existing_folder(tmp_path: Path) -> None:
    with pytest.raises(NotADirectoryError, match="Music folder does not exist"):
        scan_library(tmp_path / "missing")
