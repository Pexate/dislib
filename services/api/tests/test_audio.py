from pathlib import Path

from fastapi.testclient import TestClient

from api.config import Settings
from api.main import app


def test_audio_stream_supports_range_requests(
    tmp_path: Path, monkeypatch
) -> None:
    (tmp_path / "sample.mp3").write_bytes(b"0123456789")
    monkeypatch.setattr(
        "api.main.get_settings",
        lambda: Settings(audio_dir=tmp_path),
    )

    with TestClient(app) as client:
        response = client.get(
            "/audio/sample.mp3",
            headers={"Range": "bytes=2-5"},
        )

    assert response.status_code == 206
    assert response.content == b"2345"
    assert response.headers["content-range"] == "bytes 2-5/10"
    assert response.headers["content-type"].startswith("audio/")


def test_audio_stream_does_not_serve_files_outside_audio_directory(
    tmp_path: Path, monkeypatch
) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    outside_file = tmp_path / "outside.mp3"
    outside_file.write_bytes(b"not audio")
    (audio_dir / "outside.mp3").symlink_to(outside_file)
    monkeypatch.setattr(
        "api.main.get_settings",
        lambda: Settings(audio_dir=audio_dir),
    )

    with TestClient(app) as client:
        response = client.get("/audio/outside.mp3")

    assert response.status_code == 404
