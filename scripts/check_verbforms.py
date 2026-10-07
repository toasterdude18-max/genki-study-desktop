"""Verifies app/verb_forms.py against the shared conjugation spec.

Usage:  python scripts/check_verbforms.py [path-to-conjugation-spec.json]
The spec lives in the pagelove repo (data/conjugation-spec.json); this script
takes its path as an argument so it can be run from either repo.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.verb_forms import conjugate  # noqa: E402

DEFAULT = r"C:\Users\tiger\genki-study-app\pagelove\data\conjugation-spec.json"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    spec = json.load(open(path, encoding="utf-8"))
    fails = 0
    for sv in spec["verbs"]:
        forms = conjugate({"japanese": sv["japanese"], "verbClass": sv["class"],
                           "godanInsert": sv["godanInsert"]})
        if forms is None:
            print(f'{sv["japanese"]}: conjugate() returned None')
            fails += 1
            continue
        for k, want in sv["forms"].items():
            got = forms.get(k)
            if str(got) != str(want):
                fails += 1
                print(f'{sv["japanese"]} {k}: got {got}, want {want}')
    print(f'{fails} FAILURE(S)' if fails else "ALL SPEC OK")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
