"""Scan a music folder and write one JSON catalog grouped by album tags."""

import argparse
import json
from pathlib import Path
from typing import Any

from mutagen import MutagenError

from scrapers.extract_audio_metadata import extract_metadata


AUDIO_EXTENSIONS = {
    ".aac",
    ".aiff",
    ".aif",
    ".alac",
    ".ape",
    ".flac",
    ".m4a",
    ".mp4",
    ".mp3",
    ".ogg",
    ".opus",
    ".wav",
    ".wma",
}


def scan_library(library_path: Path) -> dict[str, Any]:
    """Extract supported audio files and group their tracks into albums."""
    if not library_path.is_dir():
        raise NotADirectoryError(f"Music folder does not exist: {library_path}")

    albums: dict[tuple[str, str], dict[str, Any]] = {}
    errors = []

    for file_path in sorted(library_path.rglob("*")):
        if not file_path.is_file() or file_path.suffix.lower() not in AUDIO_EXTENSIONS:
            continue

        try:
            track = extract_metadata(file_path)
        except (MutagenError, OSError, ValueError) as error:
            errors.append(
                {"file": file_path.relative_to(library_path).as_posix(), "error": str(error)}
            )
            continue

        relative_path = file_path.relative_to(library_path).as_posix()
        track["file"] = relative_path
        album_title = track["album"] or file_path.parent.name or library_path.name
        album_artist = track["album_artist"] or track["artist"] or "Unknown Artist"
        key = (album_artist.casefold(), album_title.casefold())

        if key not in albums:
            albums[key] = {
                "title": album_title,
                "artist": album_artist,
                "date": track["date"],
                "genres": [],
                "tracks": [],
            }

        album = albums[key]
        if album["date"] is None and track["date"] is not None:
            album["date"] = track["date"]
        album["genres"] = sorted(set(album["genres"]) | set(track["genres"]))
        album["tracks"].append(track)

    for album in albums.values():
        album["tracks"].sort(
            key=lambda track: (
                track["disc_number"] or 9999,
                track["track_number"] or 9999,
                track["title"].casefold(),
                track["file"].casefold(),
            )
        )

    return {
        "schema_version": 1,
        "albums": sorted(
            albums.values(),
            key=lambda album: (album["artist"].casefold(), album["title"].casefold()),
        ),
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a JSON catalog of the albums in a music folder."
    )
    parser.add_argument("music_folder", type=Path, help="Folder to scan recursively")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("music_library.json"),
        help="Output JSON file (default: music_library.json)",
    )
    args = parser.parse_args()

    try:
        library = scan_library(args.music_folder)
    except NotADirectoryError as error:
        parser.error(str(error))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(library, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"Saved {len(library['albums'])} albums to {args.output} "
        f"({sum(len(album['tracks']) for album in library['albums'])} tracks, "
        f"{len(library['errors'])} errors)"
    )


if __name__ == "__main__":
    main()
