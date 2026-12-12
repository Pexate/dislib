from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from scrapers.extract_audio_metadata import extract_metadata


def test_extract_metadata_normalizes_track_tags(tmp_path: Path) -> None:
    audio_path = tmp_path / "track.mp3"
    audio_path.touch()
    audio = SimpleNamespace(
        tags={
            "title": ["Track title"],
            "artist": ["Band name"],
            "album": ["Record"],
            "albumartist": ["Band name"],
            "tracknumber": ["03/12"],
            "discnumber": ["1/2"],
            "date": ["2024-05-01"],
            "genre": ["punk; hardcore", "d-beat"],
        },
        info=SimpleNamespace(
            length=123.4567,
            bitrate=192000,
            sample_rate=44100,
            channels=2,
            bits_per_sample=16,
        ),
    )

    with patch("scrapers.extract_audio_metadata.File", return_value=audio):
        metadata = extract_metadata(audio_path)

    assert metadata == {
        "file": "track",
        "title": "Track title",
        "artist": "Band name",
        "album": "Record",
        "album_artist": "Band name",
        "track_number": 3,
        "disc_number": 1,
        "date": "2024-05-01",
        "genres": ["punk", "hardcore", "d-beat"],
        "duration_seconds": 123.457,
        "bitrate_bps": 192000,
        "sample_rate_hz": 44100,
        "channels": 2,
        "bits_per_sample": 16,
    }


def test_extract_metadata_rejects_unreadable_audio(tmp_path: Path) -> None:
    audio_path = tmp_path / "not-audio.txt"
    audio_path.write_text("not audio")

    with patch("scrapers.extract_audio_metadata.File", return_value=None):
        with pytest.raises(ValueError, match="Unsupported or unreadable"):
            extract_metadata(audio_path)


def test_extract_metadata_requires_existing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Audio file does not exist"):
        extract_metadata(tmp_path / "missing.mp3")
