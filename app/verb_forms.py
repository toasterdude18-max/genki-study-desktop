"""Verb conjugation + verb-form drill builders.

Mirrors assets/verbforms.js in the pagelove web repo. Both implementations are
verified against that repo's data/conjugation-spec.json via
scripts/check_verbforms.py <path-to-spec>.
"""

U_ROWS = {
    "う": "わいうえを", "く": "かきくけこ", "ぐ": "がぎぐげご", "す": "さしすせそ",
    "つ": "たちつてと", "ぬ": "なにぬねの", "ぶ": "ばびぶべぼ", "む": "まみむめも",
    "る": "らりるれろ",
}

FORM_LABELS = {
    "masu": "ます-form", "masen": "ません-form", "mashita": "ました-form",
    "masendeshita": "ませんでした-form", "te": "て-form", "ta": "た-form",
    "nai": "ない-form", "nakatta": "なかった-form", "volitional": "volitional form",
    "potential": "potential form", "passive": "passive form", "causative": "causative form",
    "causativePassive": "causative-passive form", "ba": "ば-form", "nasai": "なさい-form",
}

# Each group = one hub entry, unlocked from the lesson that teaches it.
FORM_GROUPS = [
    {"key": "vf-polite", "label": "Polite forms", "unlock": 3, "forms": ["masu", "masen", "mashita", "masendeshita"]},
    {"key": "vf-te", "label": "て-form", "unlock": 6, "forms": ["te"]},
    {"key": "vf-short", "label": "Short forms", "unlock": 8, "forms": ["nai", "nakatta", "ta"]},
    {"key": "vf-potential", "label": "Potential", "unlock": 13, "forms": ["potential"]},
    {"key": "vf-volitional", "label": "Volitional", "unlock": 15, "forms": ["volitional"]},
    {"key": "vf-passive", "label": "Passive", "unlock": 21, "forms": ["passive"]},
    {"key": "vf-causative", "label": "Causative", "unlock": 22, "forms": ["causative"]},
    {"key": "vf-ba", "label": "ば-form", "unlock": 22, "forms": ["ba"]},
    {"key": "vf-nasai", "label": "なさい", "unlock": 22, "forms": ["nasai"]},
    {"key": "vf-causpass", "label": "Causative-passive", "unlock": 23, "forms": ["causativePassive"]},
]

REVERSE_GROUPS = [
    {"key": "vf-te-reverse", "label": "て-form → dictionary", "unlock": 6},
    {"key": "vf-ta-reverse", "label": "Past → dictionary", "unlock": 9},
]

KEIGO_SELF = {
    "いらっしゃる", "めしあがる", "くださる", "なさる", "おやすみになる", "ごらんになる",
    "おっしゃる", "〜ていらっしゃる", "おる", "まいる", "もうす", "いたす", "いただく",
    "ござる", "〜ておる", "〜でござる", "うかがう", "さしあげる", "はいけんする", "〜ともうします",
}


def _form_group(key):
    for g in FORM_GROUPS + REVERSE_GROUPS:
        if g["key"] == key:
            return g
    return None


def _show_pair(v):
    return f'{v["kanji"]}（{v["japanese"]}）' if v.get("kanji") else v["japanese"]


def conjugate(v):
    """All dictionary forms for a classed verb (kana). Null values mark forms
    that do not exist (e.g. potential of ある)."""
    cls = v.get("verbClass")
    jp = v.get("japanese", "")
    if not cls:
        return None

    if cls == "ru":
        s = jp[:-1]
        return {
            "stem": s, "masu": s + "ます", "masen": s + "ません", "mashita": s + "ました",
            "masendeshita": s + "ませんでした", "te": s + "て", "ta": s + "た",
            "nai": s + "ない", "nakatta": s + "なかった", "volitional": s + "よう",
            "potential": s + "られる", "passive": s + "られる", "causative": s + "させる",
            "causativePassive": s + "させられる", "ba": s + "れば", "nasai": s + "なさい",
        }

    if cls == "irr":
        if jp.endswith("する"):
            s = jp[:-2]
            return {
                "stem": s + "し", "masu": s + "します", "masen": s + "しません",
                "mashita": s + "しました", "masendeshita": s + "しませんでした",
                "te": s + "して", "ta": s + "した", "nai": s + "しない", "nakatta": s + "しなかった",
                "volitional": s + "しよう", "potential": s + "できる", "passive": s + "される",
                "causative": s + "させる", "causativePassive": s + "させられる",
                "ba": s + "すれば", "nasai": s + "しなさい",
            }
        if jp.endswith("くる"):
            s = jp[:-2]
            return {
                "stem": s + "き", "masu": s + "きます", "masen": s + "きません",
                "mashita": s + "きました", "masendeshita": s + "きませんでした",
                "te": s + "きて", "ta": s + "きた", "nai": s + "こない", "nakatta": s + "こなかった",
                "volitional": s + "こよう", "potential": s + "こられる", "passive": s + "こられる",
                "causative": s + "こさせる", "causativePassive": s + "こさせられる",
                "ba": s + "くれば", "nasai": s + "きなさい",
            }
        return None

    # godan
    last = jp[-1]
    row = U_ROWS.get(last)
    if not row:
        return None
    s = jp[:-1]
    i_k = "い" if v.get("godanInsert") else row[1]
    stem = s + i_k

    if jp == "いく":
        te, ta = "いって", "いった"
    elif last == "く":
        te, ta = s + "いて", s + "いた"
    elif last == "ぐ":
        te, ta = s + "いで", s + "いだ"
    elif last == "す":
        te, ta = s + "して", s + "した"
    elif last in ("ぬ", "ぶ", "む"):
        te, ta = s + "んで", s + "んだ"
    else:
        te, ta = s + "って", s + "った"

    a_k, e_k = row[0], row[3]
    o_k = "お" if last == "う" else row[4]
    is_aru = jp == "ある"
    caus_pass = s + "させられる" if last == "す" else s + a_k + "される"

    return {
        "stem": stem, "masu": stem + "ます", "masen": stem + "ません", "mashita": stem + "ました",
        "masendeshita": stem + "ませんでした", "te": te, "ta": ta,
        "nai": "ない" if is_aru else s + a_k + "ない",
        "nakatta": "なかった" if is_aru else s + a_k + "なかった",
        "volitional": s + o_k + "う",
        "potential": None if is_aru else s + e_k + "る",
        "passive": None if is_aru else s + a_k + "れる",
        "causative": None if is_aru else s + a_k + "せる",
        "causativePassive": None if is_aru else caus_pass,
        "ba": s + e_k + "ば",
        "nasai": None if is_aru else stem + "なさい",
    }


def kanji_form(v, kana_form):
    """Kanji variant of a conjugated kana form (e.g. 食べる -> たべて -> 食べて)."""
    k = v.get("kanji")
    if not k:
        return None
    i = len(k) - 1
    while i >= 0 and (("\u3041" <= k[i] <= "\u3096") or k[i] == "ー"):
        i -= 1
    okuri = k[i + 1:]
    if not okuri:
        return None
    prefix_len = len(v["japanese"]) - len(okuri)
    if prefix_len < 0:
        return None
    return k[: i + 1] + kana_form[prefix_len:]


# ---------- pools ----------
def form_pool(all_vocab, lesson_id):
    return [v for v in all_vocab
            if v["lesson"] <= lesson_id and v.get("verbClass") and not v.get("verbBase")]


def reverse_pool(all_vocab, lesson_id):
    return [v for v in all_vocab if v["lesson"] <= lesson_id and v.get("verbBase")]


def humble_pool(all_vocab, lesson_id):
    return [v for v in all_vocab
            if v["lesson"] <= lesson_id and v.get("verbClass") and not v.get("verbBase")
            and v["japanese"] not in KEIGO_SELF]


def extra_modest_pool(all_vocab, lesson_id):
    return [v for v in all_vocab
            if v["lesson"] <= lesson_id and v.get("verbClass") and not v.get("verbBase")
            and (v.get("extraModest") or v.get("verbClass") == "irr")
            and v["japanese"] not in KEIGO_SELF]


def humble_of(v):
    h = v.get("humble")
    if h:
        return {"k": h["k"], "kana": h["kana"], "masu": h["masu"]}
    f = conjugate(v)
    if not f:
        return None
    if v.get("verbClass") == "irr":
        return {"kana": f["stem"] + "いたす", "masu": f["stem"] + "いたします"}
    return {"kana": "お" + f["stem"] + "する", "masu": "お" + f["stem"] + "します"}


def extra_modest_of(v):
    h = v.get("extraModest")
    if h:
        return {"k": h["k"], "kana": h["kana"], "masu": h["masu"]}
    f = conjugate(v)
    if not f or v.get("verbClass") != "irr":
        return None
    return {"kana": f["stem"] + "いたす", "masu": f["stem"] + "いたします"}


# ---------- drill items ----------
def verb_form_item(pool, v, group):
    import random
    fkey = random.choice(group["forms"])
    forms = conjugate(v)
    kana = forms.get(fkey) if forms else None
    if not kana:
        return None
    kanji = kanji_form(v, kana)
    label = FORM_LABELS[fkey]
    return {"kind": "type", "vocabId": v["id"], "prompt": f'{v["japanese"]}（{label}）',
            "promptJa": True, "lang": "ja", "answers": [a for a in (kana, kanji) if a],
            "explain": f'{_show_pair(v)}（{label}）→ {kana}', "speakAnswer": kana,
            "extra": bool(v.get("extra"))}


def reverse_form_item(base_vocab, v):
    base = next((b for b in base_vocab if b["id"] == v.get("verbBase")), None)
    if not base:
        return None
    return {"kind": "type", "vocabId": base["id"],
            "prompt": f'{v["japanese"]}（{v["english"]}）', "promptJa": True, "lang": "ja",
            "answers": [a for a in (base["japanese"], base.get("kanji")) if a],
            "explain": f'{v["japanese"]} = {_show_pair(base)}',
            "speakAnswer": base["japanese"], "extra": bool(base.get("extra"))}


def humble_item(pool, v, direction):
    h = humble_of(v)
    if not h:
        return None
    label = h["k"] + "（" + h["kana"] + "・謙譲語）" if h.get("k") else h["kana"]
    if direction == "humble-rev":
        return {"kind": "type", "vocabId": v["id"], "prompt": label, "promptJa": True, "lang": "ja",
                "answers": [a for a in (v["japanese"], v.get("kanji")) if a],
                "explain": f'{_show_pair(v)} ← {h["kana"]}', "speakAnswer": h["kana"],
                "extra": bool(v.get("extra"))}
    return {"kind": "type", "vocabId": v["id"], "prompt": f'{_show_pair(v)} → 謙譲語？',
            "promptJa": True, "lang": "ja",
            "answers": [a for a in (h["kana"], h.get("k"), h["masu"]) if a],
            "explain": f'{_show_pair(v)} → {h["kana"]}', "speakAnswer": h["kana"],
            "extra": bool(v.get("extra"))}


def extra_modest_item(pool, v, direction):
    h = extra_modest_of(v)
    if not h:
        return None
    label = h["k"] + "（" + h["kana"] + "・丁重語）" if h.get("k") else h["kana"]
    if direction == "em-rev":
        return {"kind": "type", "vocabId": v["id"], "prompt": label, "promptJa": True, "lang": "ja",
                "answers": [a for a in (v["japanese"], v.get("kanji")) if a],
                "explain": f'{_show_pair(v)} ← {h["kana"]}', "speakAnswer": h["kana"],
                "extra": bool(v.get("extra"))}
    return {"kind": "type", "vocabId": v["id"], "prompt": f'{_show_pair(v)} → 丁重語？',
            "promptJa": True, "lang": "ja",
            "answers": [a for a in (h["kana"], h.get("k"), h["masu"]) if a],
            "explain": f'{_show_pair(v)} → {h["kana"]}', "speakAnswer": h["kana"],
            "extra": bool(v.get("extra"))}


# ---------- preview rows ----------
def verb_form_rows(pool, group):
    rows = []
    for v in pool:
        forms = conjugate(v)
        lines = []
        for f in group["forms"]:
            if forms and forms.get(f):
                lines.append(f'{FORM_LABELS[f]}: {forms[f]}')
        rows.append({"stim": _show_pair(v), "ans": "\n".join(lines), "vid": v["id"]})
    return rows


def reverse_rows(inflected, all_vocab):
    rows = []
    for v in inflected:
        base = next((b for b in all_vocab if b["id"] == v.get("verbBase")), None)
        rows.append({"stim": f'{v["japanese"]} ({v["english"]})',
                     "ans": _show_pair(base) if base else "—",
                     "vid": base["id"] if base else None})
    return rows


def humble_rows(pool, direction):
    rows = []
    for v in pool:
        h = humble_of(v)
        label = (h["k"] + "（" + h["kana"] + "）") if (h and h.get("k")) else (h["kana"] if h else "—")
        rows.append({"stim": label if direction == "humble-rev" else _show_pair(v),
                     "ans": _show_pair(v) if direction == "humble-rev" else label, "vid": v["id"]})
    return rows


def extra_modest_rows(pool, direction):
    rows = []
    for v in pool:
        h = extra_modest_of(v)
        label = (h["k"] + "（" + h["kana"] + "）") if (h and h.get("k")) else (h["kana"] if h else "—")
        rows.append({"stim": label if direction == "em-rev" else _show_pair(v),
                     "ans": _show_pair(v) if direction == "em-rev" else label, "vid": v["id"]})
    return rows
