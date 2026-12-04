"""Voice questions: local Whisper (faked here), translated to English, audio never kept."""
import glob
import os
import tempfile
from types import SimpleNamespace as NS

from fastapi.testclient import TestClient

from mediamind.api import main
from mediamind.api.main import app

client = TestClient(app)
WEBM = b"\x1aE\xdf\xa3" + b"\0" * 2000            # bytes only; the fake model never decodes them


def fake(monkeypatch, lang="en", text="leg workouts", english=None, duration=4.0, seen=None):
    def whisper(path, language, task):
        assert os.path.exists(path)
        if seen is not None:
            seen.append((path, task, language))
        out = english if task == "translate" else text
        return out, NS(language=lang, duration=duration)
    monkeypatch.setattr(main, "_whisper", whisper)


def post(data=WEBM, ctype="audio/webm"):
    return client.post("/voice/transcribe", files={"audio": ("q.webm", data, ctype)})


def test_english_is_transcribed_once(monkeypatch):
    seen = []
    fake(monkeypatch, seen=seen)
    r = post().json()
    assert r == {"text": "leg workouts", "language": "en", "language_name": "English", "english": "leg workouts"}
    assert [t for _, t, _ in seen] == ["transcribe"]


def test_hindi_is_translated_to_english(monkeypatch):
    seen = []
    fake(monkeypatch, lang="hi", text="पनीर की रेसिपी दिखाओ", english="Show the paneer recipe", seen=seen)
    r = post().json()
    assert r["language_name"] == "Hindi" and r["text"] == "पनीर की रेसिपी दिखाओ" and r["english"] == "Show the paneer recipe"
    assert seen[1][1:] == ("translate", "hi")


def test_audio_file_is_deleted(monkeypatch):
    seen = []
    fake(monkeypatch, seen=seen)
    post()
    assert seen and not os.path.exists(seen[0][0])


def test_limits_and_bad_input(monkeypatch):
    fake(monkeypatch)
    assert post(ctype="image/png").status_code == 415
    assert post(data=b"x" * (main.VOICE_MAX_BYTES + 10)).status_code == 413
    fake(monkeypatch, duration=95)
    assert post().status_code == 413
    fake(monkeypatch, text="")
    assert post().status_code == 422


def test_missing_whisper_is_a_clear_503(monkeypatch):
    def boom(*a):
        raise ImportError("faster_whisper")
    monkeypatch.setattr(main, "_whisper", boom)
    assert post().status_code == 503
