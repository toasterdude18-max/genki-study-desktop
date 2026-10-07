"""Systematic audit of the conjugation registry (verb classes, adjective
classes, humble/extra-modest maps) in data/genki-data.json.

Checks:
  1. every verb has a conjugation class (ambiguous types must be in the map)
  2. verb-u/verb-ru/verb-irr types agree with the recorded class
  3. every adjective is adj-i or adj-na (no bare "adjective"), and no
     " (な)" remnants survive in japanese strings
  4. verbBase entries point at real verbs
  5. humble/extra-modest entries are classed verbs with kana/masu forms
  6. conjugation of every classed verb produces a て-form (sanity)

Usage:  python scripts\\audit_verbforms.py [path-to-genki-data.json]
Exit code 1 if any problem is found.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.verb_forms import conjugate  # noqa: E402

AMBIGUOUS = ("verb", "verb-intr", "verb-tr", "verb-hon", "verb-hum")
CLASS_BY_TYPE = {"verb-u": "u", "verb-ru": "ru", "verb-irr": "irr"}
HUMBLE_KANA = {
    "いただく": "いただく", "拝見する": "はいけんする", "伺う": "うかがう",
    "申す": "もうす", "差し上げる": "さしあげる", "参る": "まいる",
    "おる": "おる", "ござる": "ござる",
}


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "genki-data.json")
    data = json.load(open(path, encoding="utf-8"))
    problems = []
    ids = {v["id"] for l in data["lessons"] for v in l["vocab"]}

    for l in data["lessons"]:
        for v in l["vocab"]:
            t = v.get("type", "")
            cls = v.get("verbClass")
            # 1) every verb has a class
            if t in AMBIGUOUS and not cls:
                problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: verb without verbClass')
            # 2) typed verbs agree with class
            if t in CLASS_BY_TYPE and cls and cls != CLASS_BY_TYPE[t]:
                problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: '
                                f'type {t} but verbClass {cls}')
            # 3) adjectives
            if t == "adjective":
                problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: bare "adjective" type')
            if t in ("adj-i", "adj-na") and v.get("adjClass") != {"adj-i": "i", "adj-na": "na"}[t]:
                problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: adjClass mismatch')
            if " (な)" in v["japanese"] or "(な)" in v.get("reading", ""):
                problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: " (な)" remnant')
            # 4) verbBase targets
            if v.get("verbBase") and v["verbBase"] not in ids:
                problems.append(f'L{v["lesson"]} {v["id"]}: verbBase {v["verbBase"]} missing')
            # 5) humble / extra-modest validity
            for kind in ("humble", "extraModest"):
                h = v.get(kind)
                if h:
                    if not cls:
                        problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: '
                                        f'{kind} on a non-verb')
                    if not h.get("kana") or not h.get("masu"):
                        problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: '
                                        f'{kind} missing kana/masu')
                    if h.get("k") in HUMBLE_KANA and h["kana"] != HUMBLE_KANA[h["k"]]:
                        problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: '
                                        f'{kind} kanji/kana mismatch {h["k"]}/{h["kana"]}')
            # 6) conjugation sanity (te-form exists for classed, non-aru verbs)
            if cls:
                forms = conjugate(v)
                if forms is None:
                    problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: conjugate() failed')
                elif not forms.get("te"):
                    problems.append(f'L{v["lesson"]} {v["id"]} {v["japanese"]}: no te-form')

    out = "\n".join(problems) if problems else "no problems"
    report = os.path.join(os.path.dirname(path), "verbforms-audit-report.txt")
    with open(report, "w", encoding="utf-8") as f:
        f.write(out + "\n")
    print(f"verbforms audit: {len(problems)} problem(s) — report written to {report}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
