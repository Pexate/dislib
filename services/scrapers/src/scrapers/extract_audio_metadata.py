"""Extract track tags and audio properties as JSON for music API lookups."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

from mutagen import File


def _tag_value(tags: Any, *keys: str) -> str | None:
    if tags is None:
        return None

    for key in keys:
        values = tags.get(key)
        if values:
            value = values[0] if isinstance(values, (list, tuple)) else values
            text = str(value).strip()
            if text:
                return text
    return None


def _tag_number(value: str | None) -> int | None:
    if value is None:
        return None
    match = re.match(r"\s*(\d+)", value)
    return int(match.group(1)) if match else None


def _tag_values(tags: Any, key: str) -> list[str]:
    if tags is None:
        return []
    values = tags.get(key, [])
    if not isinstance(values, (list, tuple)):
        values = [values]
    return [
        genre.strip()
        for value in values
        for genre in str(value).split(";")
        if genre.strip()
    ]


def extract_metadata(file_path: Path) -> dict[str, Any]:
    """Return common track-identifying tags and technical audio properties."""
    if not file_path.is_file():
        raise FileNotFoundError(f"Audio file does not exist: {file_path}")

    audio = File(file_path, easy=True)
    if audio is None:
        raise ValueError(f"Unsupported or unreadable audio file: {file_path}")

    tags = audio.tags
    track_number = _tag_value(tags, "tracknumber", "track")
    disc_number = _tag_value(tags, "discnumber", "disc")

    return {
        "file": file_path.name.split(".")[0],
        "title": _tag_value(tags, "title", "song") or file_path.name.split(".")[0],
        "artist": _tag_value(tags, "artist", "performer"),
        "album": _tag_value(tags, "album"),
        "album_artist": _tag_value(tags, "albumartist", "album artist"),
        "track_number": _tag_number(track_number),
        "disc_number": _tag_number(disc_number),
        "date": _tag_value(tags, "date", "originaldate", "year"),
        "genres": _tag_values(tags, "genre"),
        "duration_seconds": round(audio.info.length, 3),
        "bitrate_bps": getattr(audio.info, "bitrate", None),
        "sample_rate_hz": getattr(audio.info, "sample_rate", None),
        "channels": getattr(audio.info, "channels", None),
        "bits_per_sample": getattr(audio.info, "bits_per_sample", None),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract audio tags and properties as JSON for music API lookups."
    )
    parser.add_argument("audio_file", type=Path, help="Audio file to inspect")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write JSON to this file instead of standard output",
    )
    args = parser.parse_args()

    try:
        metadata = extract_metadata(args.audio_file)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))

    result = json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
