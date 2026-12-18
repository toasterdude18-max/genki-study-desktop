"""Offline Japanese text-to-speech via the Windows SAPI SpVoice COM object.

Talks to SAPI directly through comtypes (dynamic dispatch: no generated COM
wrappers, so it also works inside the frozen build). Speak calls are
asynchronous and purge whatever is playing, so speak() returns at once and
stop() cuts audio instantly. Everything runs on the Qt main thread.

History: up to 1.3.0 this used pyttsx3, whose command queue starts "busy" and
only drains inside runAndWait()/startLoop(). The app never ran that loop, so
say() queued text that was never spoken (see records decision 0003).
"""
from app import paths

SVSF_ASYNC = 1
SVSF_PURGE_BEFORE_SPEAK = 2
VOICE_HINTS = ("ja-jp", "japanese", "haruka", "ayumi", "ichiro", "sayaka", "nanami")

_voice = None      # the SpVoice COM object, set to the Japanese voice
_checked = False   # True once we have looked for a voice (success or not)


def _log(msg):
    paths.log("TTS", msg)


def _reset():
    global _voice, _checked
    _voice = None
    _checked = False


def _import_comtypes_client():
    """Import comtypes.client, surviving its first-run cache bug.

    On first use comtypes creates its comtypes\\gen package folder and then
    imports it in the same breath. On drives with coarse folder timestamps
    (FAT/exFAT, USB sticks) Python's import cache does not notice the new
    folder, so that import fails once. Clearing the caches and retrying works."""
    import importlib
    import sys
    try:
        import comtypes.client
        return comtypes.client
    except ImportError as first:
        _log(f"comtypes first import failed, retrying: {first!r}")
        for name in [m for m in sys.modules if m.startswith("comtypes.client")]:
            del sys.modules[name]
        importlib.invalidate_caches()
        import comtypes.client
        return comtypes.client


def _matches(token, hints):
    try:
        blob = f"{token.GetDescription()}|{token.Id}".lower()
    except Exception:
        return False
    return any(h in blob for h in hints)


def _init(hints=None):
    global _voice, _checked
    if _checked:
        return
    _checked = True
    try:
        client = _import_comtypes_client()
        voice = client.CreateObject("SAPI.SpVoice", dynamic=True)
        tokens = voice.GetVoices()
        for i in range(tokens.Count):
            token = tokens.Item(i)
            if _matches(token, hints or VOICE_HINTS):
                voice.Voice = token
                _voice = voice
                _log(f"voice found: {token.Id}")
                return
        _log("no Japanese voice found")
    except Exception as e:
        _voice = None
        _log(f"init failed: {e!r}")


def has_ja_voice():
    _init()
    return _voice is not None


def speak(text):
    """Speak now, replacing anything currently playing. Returns immediately."""
    _init()
    if _voice is None or not text:
        return
    try:
        _voice.Speak(str(text), SVSF_ASYNC | SVSF_PURGE_BEFORE_SPEAK)
    except Exception as e:
        _log(f"speak failed: {e!r}")
        _reset()                # self-heal: recreate the voice on the next call


def is_speaking():
    """True while audio is playing (SpeechRunState 2 = SRSEIsSpeaking)."""
    if _voice is None:
        return False
    try:
        return _voice.Status.RunningState == 2
    except Exception:
        return False


def stop():
    """Cut audio instantly (mute / quit / finish)."""
    if _voice is None:
        return
    try:
        _voice.Speak("", SVSF_ASYNC | SVSF_PURGE_BEFORE_SPEAK)
    except Exception as e:
        _log(f"stop failed: {e!r}")
        _reset()
