# Testing Genki Study (desktop)

## One-time setup

    python -m venv .venv
    .venv\Scripts\python -m pip install --require-hashes -r requirements.lock
    .venv\Scripts\python -m pip install -r requirements-dev.txt

## Commands and what "passing" looks like

| Level | Command | Passing means |
|---|---|---|
| Static | `.venv\Scripts\python -m compileall -q app scripts tests` | no output, exit 0 |
| Unit + UI (offscreen) | `.venv\Scripts\python -m pytest -q tests` | `N passed`, 0 failed (TTS tests skip only on a PC with no SAPI voices at all) |
| Real-click UI regression | `.venv\Scripts\python scripts\ui_click_test.py` | last line starts `REAL-CLICK TEST PASS` |
| Content audits | `.venv\Scripts\python scripts\audit_verbforms.py data\genki-data.json` and `... scripts\audit_keigo.py` | `0 problem(s)` |
| Conjugator spec | `.venv\Scripts\python scripts\check_verbforms.py <path-to-pagelove>\data\conjugation-spec.json` | `ALL SPEC OK` (needs the web repo) |
| Build | `.\scripts\build_release.ps1 -Version X.Y.Z` | `RELEASE READY` (the script re-runs pytest and the click test first and stops on failure) |
| Installer smoke | see "Installer smoke test" below | app opens, log shows `window ready vX.Y.Z` |

## Where tests live / test data

- `tests/test_core.py`: persistence (atomic save, backups, recovery, import validation), word stars, session builder, grading (strict and "close enough"), paths and runtime check.
- `tests/test_tts.py`: SAPI speech really starts, repeats and stops (uses any installed voice at volume 0, so it's silent); first-run comtypes cache bug.
- `tests/test_ui.py`: offscreen Qt checks for Settings reset/import, Free practice removed, close-answer feedback and colours, empty-drill notice.
- `scripts/ui_click_test.py`: drives the real window with mouse and keyboard events.
- All tests use a throw-away `progress.json` in a temp folder; real progress in `data\state` is never touched. The comtypes first-run test makes a `.tmp-comtypes-*` folder in the project and deletes it afterwards.
- No Japanese voice on the test PC: voice-specific checks print `SKIP` instead of failing. Install one (Windows Settings → Time & language → Speech → Add voices → Japanese) to cover them.

## Installer smoke test (scripted, safe)

1. Check that no Genki Study install is registered (HKCU uninstall key containing `6E0B7F3A`), so the test can't take over a real install's entry.
2. `Genki-Study-Setup-vX.Y.Z.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="<temp folder>" /TASKS=""`
3. Start `<temp folder>\Genki Study.exe` and wait 10 s. `data\state\app.log` must show `BOOT window ready vX.Y.Z` with no `init failed` or `UNHANDLED`.
4. Close the app, run `unins000.exe /VERYSILENT`, then check that the registry entry is gone and delete the temp folder.

## Manual test checklists

### Feature: close-enough grammar answers
Who: any user
1. Open Lesson 1 → Practice → Grammar Quiz → Choose → Grammar points → Start.
2. When an English answer is asked for (a Japanese sentence is shown), type the meaning with a small slip, e.g. "Im not a studnet".
   Expected: green "Correct! (close enough) — model answer: I am not a student."
3. On another sentence, drop or add "not", or change a noun (e.g. "teacher" for "student").
   Expected: red "Not quite — …".
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: Japanese audio
Who: a PC with a Japanese Windows voice installed
1. Settings → tick "Read Japanese aloud".
2. Open any lesson → Practice → Vocabulary Quiz → Start → Start.
   Expected: each Japanese prompt is read aloud, every time (not just the first); 🔊 replays it; 🔇 stops it at once.
3. On a PC without a Japanese voice: the Settings box is greyed out and explains how to add a voice.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: progress safety (reset / import / recovery)
Who: any user
1. Answer a few words, then Settings → Export backup → save the file.
2. Settings → Reset all progress → Yes.
   Expected: top bar shows 0 XP and the dashboard shows 0 at once (no need to switch pages).
3. Settings → Import backup → pick the exported file.
   Expected: "Progress restored."; XP and stars come back straight away.
4. Import a file that isn't progress (any other .json).
   Expected: "Import failed" message; progress is unchanged.
5. Close the app. Open `data\state\progress.json` in Notepad, delete a few characters to break it, save, and start the app.
   Expected: "Progress restored" warning; progress is back from the newest backup; a `progress.corrupt-<date>.json` copy is in `data\state`.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: settings page
1. Settings.
   Expected: no "Free practice" option; daily goal and sound settings are still there and remembered after a restart.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: retype when wrong (EP style)
Who: any user
1. Lesson 1 → Practice → Vocabulary Quiz → Start → Start. Type a wrong answer and press Enter.
   Expected: red banner showing the right answer and "Type the correct answer to continue". Pressing Enter again doesn't move on.
2. Type the correct answer and press Enter.
   Expected: green "✓ Got it"; the button says Next; Enter moves on. Your score doesn't go up for the retyped answer.
3. Settings → untick "Retype wrong answers…", then repeat step 1.
   Expected: Enter moves straight on after a wrong answer.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: hints
1. In any quiz, click Hint twice.
   Expected: the first two letters of the answer (kana for Japanese answers) appear in the box.
2. Finish the answer correctly.
   Expected: "Correct!"; the word's stars don't change.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: pick your own words, length and direction
1. Lesson 3 → Practice → Vocabulary Quiz → Start. Tick 3 words.
   Expected: the button reads "Start (3 ticked)".
2. Set Questions = 10 and Direction = English → Japanese, then click Start.
   Expected: 10 questions, only those 3 words, always answered in Japanese.
3. Close and reopen the app, then open any word list.
   Expected: 10 and English → Japanese are still selected.
Result: ☐ pass ☐ fail — tester, date, notes

### Feature: redo mistakes and weak words
1. Finish a 10-question quiz with at least 2 wrong.
   Expected: the result card shows "Redo mistakes (N)"; clicking it quizzes only those questions.
2. Go back to the Dashboard.
   Expected: the "Weak words" line counts the words you missed; "Practise weak words" is enabled.
3. Click "Practise weak words".
   Expected: a drill of only your missed, not-yet-green words, from any lesson. "‹ Dashboard" returns home.
Result: ☐ pass ☐ fail — tester, date, notes
