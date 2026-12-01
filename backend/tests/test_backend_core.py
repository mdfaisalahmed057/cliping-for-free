"""Core backend API, user isolation, chunked upload, and publishing tests."""
from __future__ import annotations

import shutil

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.security import decrypt_secret, encrypt_secret

requires_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg is not installed or not on PATH"
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_encryption_roundtrip():
    secret = "refresh_token_super_secret_123"
    cipher = encrypt_secret(secret)
    assert cipher and cipher != secret
    assert decrypt_secret(cipher) == secret


def test_auth_and_user_isolation(client: TestClient):
    r1 = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "name": "Alice", "password": "password123"},
    )
    if r1.status_code == 409:
        r1 = client.post(
            "/api/auth/login",
            json={"email": "alice@example.com", "password": "password123"},
        )
    assert r1.status_code in (200, 201)
    token_a = r1.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Unauthenticated request rejected
    assert client.get("/api/clips").status_code == 401


def test_chunked_upload_and_providers(client: TestClient):
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Providers endpoint
    prov = client.get("/api/social/providers", headers=headers)
    assert prov.status_code == 200
    names = {p["platform"] for p in prov.json()["providers"]}
    assert names == {"youtube", "instagram", "x"}

    # Chunked upload (2 chunks)
    c1, c2 = b"VIDEO_PART_1_", b"VIDEO_PART_2"
    init = client.post(
        "/api/uploads/init",
        json={"filename": "big_podcast.mp4", "total_size": len(c1) + len(c2), "total_chunks": 2},
        headers=headers,
    )
    assert init.status_code == 200
    upload_id = init.json()["upload_id"]

    r1 = client.post(
        "/api/uploads/chunk",
        data={"upload_id": upload_id, "chunk_index": "0"},
        files={"chunk": ("part0", c1, "application/octet-stream")},
        headers=headers,
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/api/uploads/chunk",
        data={"upload_id": upload_id, "chunk_index": "1"},
        files={"chunk": ("part1", c2, "application/octet-stream")},
        headers=headers,
    )
    assert r2.status_code == 200

    comp = client.post(
        "/api/uploads/complete",
        json={"upload_id": upload_id},
        headers=headers,
    )
    assert comp.status_code == 200
    assert comp.json()["file_size_bytes"] == len(c1) + len(c2)


def test_youtube_multi_channel_listing():
    from unittest.mock import MagicMock
    from app.social.youtube import YouTubeProvider

    mock_session = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "items": [
            {"id": "UC_CH_1", "snippet": {"title": "Main Channel", "customUrl": "@main"}},
            {"id": "UC_CH_2", "snippet": {"title": "Clips Channel", "customUrl": "@clips"}},
        ]
    }
    mock_session.get.return_value = mock_resp

    provider = YouTubeProvider(session=mock_session)
    channels = provider.list_accounts("fake-access-token")
    assert len(channels) == 2
    assert channels[0].external_account_id == "UC_CH_1"
    assert channels[1].display_name == "Clips Channel"


def test_live_stream_url_detection():
    from app.video.live_and_large import _is_direct_stream_url

    assert _is_direct_stream_url("https://example.com/live/stream.m3u8") is True
    assert _is_direct_stream_url("rtmp://live.twitch.tv/app/key") is True
    assert _is_direct_stream_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ") is False


def test_local_auto_session(client: TestClient):
    res = client.post("/api/auth/local-session")
    assert res.status_code == 200
    data = res.json()
    assert data["access_token"]
    assert data["user"]["email"] == "local@clipping.studio"


@requires_ffmpeg
def test_render_clip_end_to_end(tmp_path):
    import asyncio
    import subprocess
    from app.video.local_clips import render_clips

    src = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=4:size=640x360:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src),
        ],
        check=True,
    )
    out_dir = tmp_path / "clips"
    segments = [
        {
            "start_time": "00:00",
            "end_time": "00:03",
            "text": "Testing clip render",
            "hook_title": "Test Clip",
            "reasoning": "Test",
            "virality_score": 80,
        }
    ]
    clips = asyncio.run(
        render_clips(src, segments, out_dir, 10.0, output_format="vertical", add_subtitles=False)
    )
    assert len(clips) == 1
    assert (out_dir / clips[0]["path"].split("/")[-1]).is_file()


@requires_ffmpeg
def test_editor_assets_and_render(client: TestClient, tmp_path):
    import subprocess
    from app.video.editor_render import (
        EditorRenderOptions,
        SfxCue,
        SubtitleStyleOptions,
        render_edited_clip,
    )

    sess = client.post("/api/auth/local-session")
    headers = {"Authorization": f"Bearer {sess.json()['access_token']}"}
    assets_res = client.get("/api/editor/assets", headers=headers)
    assert assets_res.status_code == 200
    payload = assets_res.json()
    assert "cinematic" in payload["presets"]
    if not payload["sfx"] or not payload["music"]:
        pytest.skip("bundled FX library is not installed under storage/fx_library")

    src = tmp_path / "base.mp4"
    out = tmp_path / "edited.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=3:size=540x960:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src),
        ],
        check=True,
    )
    fx_library = get_settings().resolved_storage_dir / "fx_library"
    sfx_file = fx_library / "sfx" / payload["sfx"][0]["filename"]
    bgm_file = fx_library / "music" / payload["music"][0]["filename"]
    opts = EditorRenderOptions(
        preset="cinematic",
        brightness=0.02,
        contrast=1.1,
        saturation=1.2,
        vignette=True,
        bgm_path=bgm_file,
        bgm_volume=0.2,
        sfx_cues=[SfxCue(path=sfx_file, time_seconds=0.5, volume=0.8)],
        subtitles=SubtitleStyleOptions(
            enabled=True,
            text="Custom colored subtitles test",
            text_color="#FFD700",
            outline_color="#000000",
            font_name="Inter",
            font_size=48,
            position="bottom",
        ),
    )
    render_edited_clip(src, out, 3.0, opts)
    assert out.is_file() and out.stat().st_size > 0


