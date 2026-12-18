"""Unit tests for pure logic: persistence, engine, quiz builders, grading, paths.

Run:  .venv\\Scripts\\python -m pytest -q
"""
import json
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models as M  # noqa: E402
from app import quiz  # noqa: E402
from app.data_store import DataStore  # noqa: E402
from app.engine import Progress  # noqa: E402

DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "genki-data.json")


@pytest.fixture
def store(tmp_path):
    return DataStore(str(tmp_path / "state" / "progress.json"))


# ---------- defaults must never be shared or mutated ----------
def test_fresh_progress_does_not_mutate_module_defaults(store):
    p = Progress(store)
    p.word_answer("v1-001", True)
    p.add_xp(5)
    assert M.DEFAULT_PROGRESS["words"] == {}, "DEFAULT_PROGRESS['words'] was mutated"
    assert M.DEFAULT_PROGRESS["dailyXp"] == {}, "DEFAULT_PROGRESS['dailyXp'] was mutated"


def test_reset_clears_words_every_time(store):
    p = Progress(store)
    p.word_answer("v1-001", True)
    p.reset()
    assert p.data["words"] == {}
    p.word_answer("v1-002", True)
    p.reset()
    assert p.data["words"] == {}, "second reset kept words (shared dict)"
    assert p.data["xp"] == 0


# ---------- import ----------
def test_import_merges_missing_keys(store):
    p = Progress(store)
    p.replace(store.import_json(json.dumps({"xp": 12, "words": {}})))
    p.add_xp(3)  # crashed with KeyError('dailyXp') before
    assert p.data["xp"] == 15
    assert p.data["dailyGoal"] == M.DEFAULT_PROGRESS["dailyGoal"]


@pytest.mark.parametrize("text", ["[1, 2]", '"hello"', '{"foo": 1}', '{"xp": "lots"}',
                                  '{"words": []}', "not json"])
def test_import_rejects_non_progress_files(store, text):
    with pytest.raises(ValueError):
        store.import_json(text)


# ---------- corrupt file recovery + backup pruning ----------
def test_corrupt_progress_recovers_from_newest_backup(store):
    p = Progress(store)
    p.add_xp(10)
    p.add_xp(7)  # second save copies the 10-XP file into backups/
    with open(store.path, "w", encoding="utf-8") as f:
        f.write("{ broken")
    p2 = Progress(store)
    assert p2.data["xp"] >= 10, "progress was silently reset instead of recovered"
    assert store.recovered_from is not None


def test_corrupt_progress_without_backups_keeps_bad_file(store):
    os.makedirs(os.path.dirname(store.path), exist_ok=True)
    with open(store.path, "w", encoding="utf-8") as f:
        f.write("{ broken")
    p = Progress(store)
    assert p.data["xp"] == 0
    p.add_xp(1)
    kept = [f for f in os.listdir(os.path.dirname(store.path)) if f.startswith("progress.corrupt")]
    assert kept, "the unreadable file must be kept aside, not overwritten"


def test_backups_are_pruned(store):
    os.makedirs(store.backup_dir, exist_ok=True)
    for i in range(80):  # 80 old backups, one per minute on one day
        open(os.path.join(store.backup_dir, f"progress-20261201-10{i // 60:02d}{i % 60:02d}.json"),
             "w").write("{}")
    store.save({"xp": 1})
    store.save({"xp": 2})
    names = os.listdir(store.backup_dir)
    assert len(names) <= DataStore.MAX_BACKUPS + DataStore.DAILY_BACKUP_DAYS


# ---------- session builder ----------
def test_session_items_terminates_when_every_item_is_none():
    out = {}

    def run():
        out["items"] = quiz.session_items([1, 2, 3], lambda pool, x: None)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(5)
    assert not t.is_alive(), "session_items looped forever"
    assert out["items"] == []


def test_session_items_empty_pool():
    assert quiz.session_items([], lambda p, x: x) == []


# ---------- grading ----------
def _gram_item(en):
    return {"kind": "type", "answers": [en], "fuzzy": True}


@pytest.mark.parametrize("typed", [
    "I am not a student.", "i am not a student", "I'm not a student", "Im not a student",
    "I am not student", "I am not a studnet", "I'm not a student!",
])
def test_close_english_sentences_are_accepted(typed):
    assert quiz.grade(_gram_item("I am not a student."), typed)


@pytest.mark.parametrize("typed", [
    "I am a student",            # negation dropped: meaning flipped
    "I am not a teacher",        # different noun
    "student",                   # far too short
    "", "<script>alert(1)</script>", "'; DROP TABLE words; --", "🍣🍣🍣",
])
def test_wrong_english_sentences_are_rejected(typed):
    assert not quiz.grade(_gram_item("I am not a student."), typed)


LONG = "I went to the library with my friend yesterday and studied Japanese."


@pytest.mark.parametrize("typed", [
    "I went to library with my friend yesterday and studied Japanese",
    "I went to the libary with my friend yesterday and studied japanese.",
    "i went to the library with my freind yesterday and studied Japanese",
    "I went to the library with my friend yesterday and I studied Japanese.",
])
def test_long_sentence_typos_accepted(typed):
    assert quiz.grade(_gram_item(LONG), typed)


@pytest.mark.parametrize("typed", [
    "I went to the park with my friend yesterday and studied Japanese.",     # noun swapped
    "I went to the library with my mother yesterday and studied Japanese.",  # noun swapped
    "I went to the library with my friend today and studied Japanese.",      # time swapped
    "She went to the library with my friend yesterday and studied Japanese.",
    "I went to the library with my friend yesterday.",                       # half missing
])
def test_long_sentence_meaning_changes_rejected(typed):
    assert not quiz.grade(_gram_item(LONG), typed)


def test_every_real_example_accepts_its_own_answer():
    data = json.load(open(DATA_PATH, encoding="utf-8"))
    for lesson in data["lessons"]:
        for g in lesson["grammar"]:
            ex = g.get("example")
            if ex:
                assert quiz.grade(_gram_item(ex["en"]), ex["en"].lower().rstrip(".")), ex["en"]


def test_numbers_must_match():
    assert not quiz.grade(_gram_item("It is 3 o'clock."), "It is 4 o'clock")
    assert quiz.grade(_gram_item("It is 3 o'clock."), "it's 3 oclock")


def test_strict_items_stay_strict():
    item = {"kind": "type", "answers": ["student"]}
    assert quiz.grade(item, "Student")
    assert not quiz.grade(item, "studnet")


def test_japanese_answers_ignore_kana_script():
    item = {"kind": "type", "answers": ["がくせい"]}
    assert quiz.grade(item, "ガクセイ")


def test_grammar_jp_en_items_are_fuzzy():
    data = json.load(open(DATA_PATH, encoding="utf-8"))
    g = next(x for x in data["lessons"][0]["grammar"] if x.get("example"))
    for _ in range(50):
        it = quiz.grammar_item(None, g)
        if it["lang"] == "en":
            assert it.get("fuzzy") is True
            return
    pytest.fail("no jp-en item produced")


# ---------- free practice removed ----------
def test_free_practice_setting_is_gone(store):
    store.save({"xp": 0, "freePractice": False, "words": {}})
    p = Progress(store)
    assert "freePractice" not in p.data
    assert "freePractice" not in M.DEFAULT_PROGRESS


# ---------- paths / runtime check ----------
def test_runtime_check_accepts_any_python_dll(tmp_path):
    from app import paths
    internal = tmp_path / "_internal"
    for rel in ("PySide6/Qt6Core.dll", "PySide6/Qt6Gui.dll", "PySide6/Qt6Widgets.dll",
                "PySide6/plugins/platforms/qwindows.dll", "python315.dll"):
        f = internal / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
    assert paths.missing_runtime_files(str(tmp_path)) == []
    os.remove(internal / "python315.dll")
    assert paths.missing_runtime_files(str(tmp_path)) == ["python3XX.dll"]


def test_frozen_app_dir_is_shared(monkeypatch, tmp_path):
    from app import paths
    exe_dir = tmp_path / "Genki Study"
    (exe_dir / "data").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "Genki Study.exe"))
    assert paths.app_dir() == str(exe_dir)
    assert paths.log_path() == str(exe_dir / "data" / "state" / "app.log")
