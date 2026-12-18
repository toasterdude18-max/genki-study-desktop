"""TTS really speaks, repeatedly, and stops on demand (Windows SAPI).

Uses any installed voice (volume 0, so the test is silent) because test PCs may
not have a Japanese voice. The Japanese-voice lookup itself is covered by
has_ja_voice() in the UI click test when Haruka is installed.
"""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="SAPI is Windows-only")

from app import tts  # noqa: E402


def _wait(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def any_voice():
    tts._reset()
    tts._init(hints=("",))          # "" matches every voice
    if tts._voice is None:
        pytest.skip("no SAPI voices installed")
    tts._voice.Volume = 0
    yield
    tts.stop()
    tts._reset()


def test_speak_actually_starts_audio_and_repeats(any_voice):
    for word in ("one", "two", "three"):        # pyttsx3 never got past the queue
        tts.speak(f"{word} two three four five six seven")
        assert _wait(tts.is_speaking), f"speech did not start for {word!r}"
    tts.stop()
    assert _wait(lambda: not tts.is_speaking()), "stop() did not cut audio"


def test_speak_empty_text_is_ignored(any_voice):
    tts.speak("")
    assert not tts.is_speaking()


def test_no_voice_means_silent_noops():
    tts._reset()
    tts._init(hints=("no-such-voice-xyz",))
    assert tts._voice is None
    tts.speak("こんにちは")     # must not raise
    tts.stop()
    tts._reset()


def test_first_run_without_comtypes_gen_cache():
    """Fresh installs have no comtypes\\gen package yet; comtypes creates it on
    first import, but on drives with coarse folder timestamps (FAT/exFAT, e.g.
    D: here or a USB stick) Python's import cache misses the new folder and the
    same import fails. TTS must still start. The copy lives on the project's
    drive on purpose, to reproduce that."""
    import shutil
    import subprocess
    import tempfile
    import comtypes
    from pathlib import Path
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tmp_path = Path(tempfile.mkdtemp(prefix=".tmp-comtypes-", dir=root_dir))
    pkg = tmp_path / "comtypes"
    shutil.copytree(os.path.dirname(comtypes.__file__), pkg,
                    ignore=shutil.ignore_patterns("gen", "__pycache__"))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = ("import sys; sys.path.insert(0, sys.argv[1]); sys.path.insert(1, sys.argv[2]);"
            "import comtypes; assert comtypes.__file__.startswith(sys.argv[1]), comtypes.__file__;"
            "from app import tts; tts._init(hints=('',)); print('VOICE', tts._voice is not None)")
    try:
        out = subprocess.run([sys.executable, "-c", code, str(tmp_path), root],
                             capture_output=True, text=True, timeout=60)
    finally:
        shutil.rmtree(tmp_path, ignore_errors=True)
    assert "VOICE True" in out.stdout, out.stdout + out.stderr
