# Genki Study (desktop)

Offline companion to the Pagelove web app. Same Genki I/II content (30 textbook +
10 expanded vocab per lesson, 30 grammar points per lesson), star-based mastery,
XP and streaks.

## Run

    run.bat        (or: .venv\Scripts\python app\main.py)

## Layout

    app\main.py        entry point (PySide6, Fusion style)
    app\paths.py       where data\, assets\ and app.log live (source + installed builds)
    app\tts.py         Japanese speech through Windows SAPI (comtypes)
    app\models.py      constants: star delays, SRS boxes, defaults
    app\data_store.py  JSON persistence with atomic saves + backups
    app\engine.py      XP / streak / stars / SRS logic
    app\quiz.py        quiz_vocab(lesson) and quiz_grammar(lesson) builders
    app\ui\            main window, dashboard, lesson page, quiz widget, settings
    data\genki-data.json   bundled content (regenerate from the web project's
                            tools/convert.mjs; keeps one source of truth)
    data\state\        progress.json + backups (newest 30 + one per day for 30 days)
    tests\            pytest suite (see docs\testing.md)

Progress starts fresh in data\state\progress.json.

## Dependencies

`requirements.in` is the human-readable manifest (PySide6-Essentials, comtypes);
`requirements.lock` is the hash-pinned lockfile, generated with
`pip-compile --generate-hashes --strip-extras -o requirements.lock requirements.in`.
Build and test tools live in `requirements-dev.txt`. Set up with:

    python -m venv .venv
    .venv\Scripts\python -m pip install --require-hashes -r requirements.lock
    .venv\Scripts\python -m pip install -r requirements-dev.txt

## Testing

See `docs\testing.md`. Quick check: `.venv\Scripts\python -m pytest -q tests`.

## Releasing

    .\scripts\build_release.ps1 -Version X.Y.Z [-WebRoot <pagelove repo>] [-Iscc <ISCC.exe>]
                                                   # tests, rebuild, installer, hash, page stamp
    gh release create vX.Y.Z <installer> <checksums.txt>

