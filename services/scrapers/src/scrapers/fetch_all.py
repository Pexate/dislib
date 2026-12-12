"""Fetch artist metadata or enrich generated album and track catalog entries."""

import sys
import json
import time
import unicodedata
from concurrent.futures import Executor, ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from scrapers import musicbrainz_client as mbz
from scrapers import discogsdb_client as dgs
from scrapers import lastfm_client as lfm


OUTPUT_DIR = Path("./raw_metadata")


def _fetch_metadata(source, fetcher, *args, verbose=False):
    if verbose:
        print(f"    {source}: querying...", flush=True)
    started_at = time.perf_counter()
    try:
        result = fetcher(*args)
    except Exception as error:
        elapsed = time.perf_counter() - started_at
        print(f"    {source}: failed after {elapsed:.1f}s: {error}", flush=True)
        return None
    if verbose:
        status = "matched" if result is not None else "no match"
        elapsed = time.perf_counter() - started_at
        print(f"    {source}: {status} in {elapsed:.1f}s", flush=True)
    return result


def _fetch_parallel(
    executor: Executor,
    source_calls: dict[str, tuple[Callable[..., Any], tuple[Any, ...]]],
    verbose: bool = False,
) -> dict[str, Any]:
    futures = {
        source: executor.submit(
            _fetch_metadata,
            source,
            fetcher,
            *args,
            verbose=verbose,
        )
        for source, (fetcher, args) in source_calls.items()
    }
    return {source: future.result() for source, future in futures.items()}


def _discogs_track_metadata(album_metadata, track):
    if not isinstance(album_metadata, dict):
        return None

    tracklist = album_metadata.get("tracklist", [])
    track_title = track.get("title", "")
    normalized_title = _normalize_name(track_title)
    matches = [
        item
        for item in tracklist
        if _normalize_name(item.get("title", "")) == normalized_title
    ]
    if not matches:
        return None

    track_number = track.get("track_number")
    if track_number is not None:
        numbered_matches = [
            item
            for item in matches
            if "".join(
                character for character in str(item.get("position", ""))
                if character.isdecimal()
            ).endswith(str(track_number))
        ]
        if numbered_matches:
            matches = numbered_matches

    match = matches[0]
    return {
        "source": "discogs",
        "release_id": album_metadata.get("id"),
        **match,
    }


def _normalize_name(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return "".join(character for character in normalized if character.isalnum())


def _descriptors(values):
    if isinstance(values, (str, dict)):
        values = [values]
    if not isinstance(values, list):
        return []

    descriptors = []
    for value in values:
        if isinstance(value, str):
            name = value.strip()
        elif isinstance(value, dict):
            name = value.get("name")
            name = name.strip() if isinstance(name, str) else ""
        else:
            continue
        if name:
            descriptors.append(name)
    return descriptors


def _merge_album_genres(album, album_sources):
    existing_genres = album.get("genres", [])
    if not isinstance(existing_genres, list) or not all(
        isinstance(genre, str) for genre in existing_genres
    ):
        raise ValueError("Album 'genres' must be a list of strings")

    descriptors = list(existing_genres)
    for source in ("musicbrainz", "discogs", "lastfm"):
        metadata = album_sources.get(source)
        if not isinstance(metadata, dict):
            continue
        descriptors.extend(_descriptors(metadata.get("genres")))
        descriptors.extend(_descriptors(metadata.get("styles")))
        descriptors.extend(_descriptors(metadata.get("tags")))

    unique_genres = {}
    for genre in descriptors:
        genre = genre.strip()
        if genre:
            unique_genres.setdefault(genre.casefold(), genre)
    album["genres"] = sorted(unique_genres.values(), key=str.casefold)


def enrich_library(
    library: dict[str, Any],
    verbose: bool = False,
    per_track: bool = False,
) -> dict[str, Any]:
    """Add source metadata to each existing album and track in a library JSON."""
    if not isinstance(library, dict):
        raise ValueError("Library JSON must contain a top-level object")
    albums = library.get("albums")
    if not isinstance(albums, list):
        raise ValueError("Library JSON must contain an 'albums' list")

    with ThreadPoolExecutor(max_workers=3) as executor:
        for album_index, album in enumerate(albums, start=1):
            if not isinstance(album, dict):
                raise ValueError("Each item in 'albums' must be an object")

            artist_name = album.get("artist")
            album_title = album.get("title")
            if not isinstance(artist_name, str) or not isinstance(album_title, str):
                raise ValueError("Each album must have string 'artist' and 'title' fields")
            if verbose:
                print(
                    f"[album {album_index}/{len(albums)}] {artist_name} - {album_title}",
                    flush=True,
                )

            album_sources = album.setdefault("sources", {})
            if not isinstance(album_sources, dict):
                raise ValueError("Album 'sources' must be an object")

            album_sources.update(
                _fetch_parallel(
                    executor,
                    {
                        "musicbrainz": (
                            mbz.fetch_album_full,
                            (artist_name, album_title),
                        ),
                        "discogs": (dgs.fetch_album_full, (artist_name, album_title)),
                        "lastfm": (lfm.fetch_album_full, (artist_name, album_title)),
                    },
                    verbose=verbose,
                )
            )
            _merge_album_genres(album, album_sources)
            if verbose:
                print(f"    mapped {len(album['genres'])} album genres", flush=True)

            tracks = album.setdefault("tracks", [])
            if not isinstance(tracks, list):
                raise ValueError("Album 'tracks' must be a list")
            for track_index, track in enumerate(tracks, start=1):
                if not isinstance(track, dict):
                    raise ValueError("Each item in 'tracks' must be an object")
                track_title = track.get("title")
                if not isinstance(track_title, str):
                    raise ValueError("Each track must have a string 'title' field")
                track_artist = track.get("artist") or artist_name
                if not isinstance(track_artist, str):
                    raise ValueError("Track 'artist' must be a string when provided")
                if verbose:
                    print(
                        f"  [track {track_index}/{len(tracks)}] {track_title}",
                        flush=True,
                    )

                track_sources = track.setdefault("sources", {})
                if not isinstance(track_sources, dict):
                    raise ValueError("Track 'sources' must be an object")

                track_sources["discogs"] = _discogs_track_metadata(
                    album_sources["discogs"], track
                )
                if per_track:
                    track_sources.update(
                        _fetch_parallel(
                            executor,
                            {
                                "musicbrainz": (
                                    mbz.fetch_track_full,
                                    (track_artist, track_title, album_title),
                                ),
                                "lastfm": (
                                    lfm.fetch_track_full,
                                    (track_artist, track_title),
                                ),
                            },
                            verbose=verbose,
                        )
                    )
                else:
                    track_sources["musicbrainz"] = None
                    track_sources["lastfm"] = None
                    if verbose:
                        print(
                            "    individual track lookups disabled (use --per-track)",
                            flush=True,
                        )

    return library


def enrich_library_file(
    library_path: Path,
    output_path: Path | None = None,
    verbose: bool = False,
    per_track: bool = False,
) -> Path:
    """Enrich a generated library JSON and write a separate output file."""
    if verbose:
        print(f"Loading library: {library_path}", flush=True)
    library = json.loads(library_path.read_text(encoding="utf-8"))
    enriched_library = enrich_library(
        library, verbose=verbose, per_track=per_track
    )
    if output_path is None:
        output_path = library_path.with_name(
            f"{library_path.stem}_enriched{library_path.suffix}"
        )
    if verbose:
        print(f"Writing enriched library: {output_path}", flush=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(enriched_library, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if verbose:
        print(f"Finished: {output_path}", flush=True)
    return output_path


def fetch_artist(name):
    print(f"Fetching '{name}'...")
    with ThreadPoolExecutor(max_workers=3) as executor:
        sources = _fetch_parallel(
            executor,
            {
                "musicbrainz": (mbz.fetch_artist_full, (name,)),
                "discogs": (dgs.fetch_artist_full, (name,)),
                "lastfm": (lfm.fetch_artist_full, (name,)),
            },
        )
    return {"artist_query": name, "sources": sources}


def main(artist_names):
    OUTPUT_DIR.mkdir(exist_ok=True)

    for name in artist_names:
        record = fetch_artist(name)
        safe_name = "".join(c if c.isalnum() else "_" for c in name.lower())
        out_path = OUTPUT_DIR / f"{safe_name}.json"
        out_path.write_text(json.dumps(record, indent=2))
        print(f"  saved -> {out_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Fetch artist metadata or enrich a generated music library."
    )
    parser.add_argument(
        "artist_names",
        nargs="*",
        help="Artists to fetch (the original artist metadata mode)",
    )
    parser.add_argument(
        "--library",
        type=Path,
        help="Generated music library JSON to enrich with album and track data",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output JSON path (defaults to <library>_enriched.json)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed progress while enriching a library",
    )
    parser.add_argument(
        "--per-track",
        action="store_true",
        help="Search MusicBrainz and Last.fm separately for every track (slower)",
    )
    args = parser.parse_args()

    if args.library is not None:
        if args.artist_names:
            parser.error("Provide either --library or artist names, not both")
        try:
            output_path = enrich_library_file(
                args.library,
                args.output,
                verbose=args.verbose,
                per_track=args.per_track,
            )
        except (OSError, json.JSONDecodeError, ValueError) as error:
            parser.error(str(error))
        print(f"  saved -> {output_path}")
    else:
        if args.verbose:
            parser.error("--verbose is only supported with --library")
        if args.per_track:
            parser.error("--per-track is only supported with --library")
        if not args.artist_names:
            parser.print_usage()
            sys.exit(1)
        if args.output is not None:
            parser.error("--output is only valid with --library")
        main(args.artist_names)
