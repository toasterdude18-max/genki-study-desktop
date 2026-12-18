"""Question builders and grading for the quizzes.

quiz_vocab / quiz_grammar    — the lesson's vocabulary and grammar rounds
quiz_words                  — mixed round from an explicit word list (weak-word drills)
quiz_keigo_en_jp / jp_en / hon_norm / norm_hon — the four honorific sub-drills

Every vocab item carries vocabId so the engine can update that word's stars,
and speakText / speakAnswer so the quiz widget can read Japanese aloud.
"""
import difflib
import random
import re


_KATA = "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロヮワヰヱヲンヴ"
_HIRA = "ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろゎわゐゑをんゔ"
_KANA_TABLE = str.maketrans(_KATA, _HIRA)


def norm(s):
    """Normalise for comparison: lowercase, strip punctuation, unify katakana to
    hiragana so both scripts are always accepted."""
    s = str(s or "").strip().lower()
    s = re.sub(r"[。．.、,!！?？\s〜~]", "", s)
    return s.translate(_KANA_TABLE)


def _english_answers(v):
    parts = [p for p in re.split(r"[;,/]", v["english"]) if p.strip()]
    return [re.sub(r"\(.*?\)", "", p).strip() for p in parts if re.sub(r"\(.*?\)", "", p).strip()]


def _show_pair(v):
    """kanji（kana） when a kanji form exists, otherwise the kana."""
    return f'{v["kanji"]}（{v["japanese"]}）' if v.get("kanji") else v["japanese"]


def _explain(v):
    return f'{_show_pair(v)} ({v["reading"]}) = {v["english"]}'


def _explain_g(g):
    base = f'{g["pattern"]} — {g["meaning"]}'
    if g.get("formation"):
        base += f'\n{g["formation"]}'
    ex = g.get("example")
    if ex:
        base += f'\n{ex["jp"]} = {ex["en"]}'
    return base


# All quizzes are typing-only — multiple choice was removed entirely.


# ---------- session builder ----------
SESSION_SIZE = 50


def session_items(pool, make, n=SESSION_SIZE):
    """Build a session of up to n items.

    Every presented word is scheduled to come back 8-10 items later, so a word
    is always re-presented within the next 10 words. When the pool is exhausted
    it reshuffles and keeps going (up to n items).
    """
    if not pool:
        return []
    bag = list(pool)
    random.shuffle(bag)
    pending = []  # [position, word]
    items = []
    attempts = 0
    max_attempts = n * 10 + len(pool)   # guard: builders may return None for some words
    while len(items) < n and attempts < max_attempts:
        attempts += 1
        due = [p for p in pending if p[0] <= len(items)]
        if due:
            _, w = due[0]
            pending.remove(due[0])
        else:
            if not bag:
                bag = list(pool)
                random.shuffle(bag)
            w = bag.pop()
            pending.append([len(items) + random.randint(8, 10), w])
        item = make(pool, w)
        if item is not None:
            items.append(item)
    return items


# ---------- vocabulary ----------
def vocab_item(vocab, v, direction="both"):
    """One typing question for a word. direction: "both" (random), "en-jp"
    (see English, type Japanese) or "jp-en" (see Japanese, type English)."""
    if direction == "en-jp":
        mode = "type-jp"
    elif direction == "jp-en":
        mode = "type-en"
    else:
        mode = random.choice(("type-jp", "type-en"))
    if mode == "type-jp":
        return {"kind": "type", "prompt": v["english"], "lang": "ja",
                "answers": [a for a in (v.get("kanji"), v["japanese"], v["reading"]) if a],
                "explain": _explain(v), "speakAnswer": v["japanese"], "vocabId": v["id"]}
    return {"kind": "type", "prompt": _show_pair(v), "promptJa": True, "lang": "en",
            "answers": _english_answers(v), "explain": _explain(v),
            "speakText": v["japanese"], "vocabId": v["id"]}


def quiz_words(vocab, n=SESSION_SIZE, direction="both"):
    """JP<->EN session from an explicit word list (re-presentation + refill)."""
    return session_items(vocab, lambda pool, v: vocab_item(pool, v, direction), n)


def quiz_vocab(lesson, n=SESSION_SIZE):
    """Build a vocab session for one lesson (prefers textbook words, then extras)."""
    vocab = [v for v in lesson["vocab"] if not v.get("extra")] or lesson["vocab"]
    return quiz_words(vocab, n)


# ---------- grammar ----------
def grammar_item(grammar, g):
    """One grammar question in one of three typing directions: form the grammar
    from the base word (form-drill), type the example's English (jp-en), or type
    the example in Japanese (en-jp). Points without a formation or example are
    skipped."""
    ex = g.get("example")
    form = g.get("form")
    modes = []
    if form:
        modes.append("form-drill")
    if ex:
        modes.extend(["jp-en", "en-jp"])
    if not modes:
        return None
    mode = random.choice(modes)
    if mode == "form-drill":
        rule = g.get("formation") or g["pattern"]
        return {"kind": "type", "prompt": f'{form["base"]} → ?（{rule}）', "promptJa": True, "lang": "ja",
                "answers": [a for a in (form["kanji"], form["kana"]) if a],
                "explain": _explain_g(g), "speakAnswer": form["kana"]}
    if mode == "jp-en":
        return {"kind": "type", "prompt": ex["jp"], "promptJa": True, "lang": "en",
                "answers": [ex["en"]], "fuzzy": True, "explain": _explain_g(g),
                "speakText": ex["jp"]}
    return {"kind": "type", "prompt": ex["en"], "lang": "ja",
            "answers": [a for a in (ex["jp"], ex.get("kana")) if a],
            "explain": _explain_g(g), "speakAnswer": ex["jp"]}


def quiz_grammar(lesson, n=SESSION_SIZE):
    """Build a grammar session for one lesson."""
    return session_items(lesson["grammar"], grammar_item, n)


# ---------- honorific drills ----------
def _keigo_verbs(data, lesson_id):
    verbs = []
    for lesson in data["lessons"]:
        if lesson["id"] > lesson_id:
            break
        for v in lesson["vocab"]:
            if v.get("keigo"):
                verbs.append(v)
    return verbs


def _rev_map(verbs):
    m = {}
    for v in verbs:
        m.setdefault(v["keigoKana"], []).append(v)
    return m


def _keigo_label(v):
    return f'{v["keigo"]}（{v["keigoKana"]}・尊敬語）'


def keigo_groups(verbs):
    """[(keigoKana, bases), ...] for the honorific→normal direction."""
    return list(_rev_map(verbs).items())


def keigo_item(verbs, x, direction):
    """One honorific-drill question. x is a verb dict, or a (kana, bases) group
    for the honorific→normal direction."""
    if direction == "keigo-hon-norm":
        kana, bases = x
        v = random.choice(bases)
        answers = []
        for b in bases:
            answers += [a for a in (b["japanese"], b.get("kanji")) if a]
        bases_label = " / ".join(_show_pair(b) for b in bases)
        return {"kind": "type", "prompt": _keigo_label(v), "promptJa": True, "lang": "ja",
                "answers": sorted(set(answers)),
                "explain": f'{v["keigo"]}（{v["keigoKana"]}） ← {bases_label}',
                "speakText": v["keigoKana"], "speakAnswer": bases[0]["japanese"],
                "vocabId": v["id"]}
    if direction == "keigo-en-jp":
        return {"kind": "type", "prompt": x["english"], "lang": "ja",
                "answers": [a for a in (x["keigoKana"], x["keigo"], x["keigoMasu"],
                                       *x.get("keigoAlt", [])) if a],
                "explain": f'{_show_pair(x)} → {x["keigo"]}（{x["keigoKana"]}／{x["keigoMasu"]}）',
                "speakAnswer": x["keigoKana"], "vocabId": x["id"]}
    if direction == "keigo-jp-en":
        return {"kind": "type", "prompt": _keigo_label(x), "promptJa": True, "lang": "en",
                "answers": _english_answers(x),
                "explain": f'{x["keigo"]}（{x["keigoKana"]}） = {x["english"]} (honorific of {_show_pair(x)})',
                "speakText": x["keigoKana"], "vocabId": x["id"]}
    return {"kind": "type", "prompt": _show_pair(x), "promptJa": True, "lang": "ja",
            "answers": [a for a in (x["keigoKana"], x["keigo"], x["keigoMasu"],
                                   *x.get("keigoAlt", [])) if a],
            "explain": f'{_show_pair(x)} → {x["keigo"]}（{x["keigoKana"]}／{x["keigoMasu"]}）',
            "speakText": x["japanese"], "speakAnswer": x["keigoKana"],
            "vocabId": x["id"]}


def quiz_keigo_en_jp(data, lesson_id, n=SESSION_SIZE):
    """English → Japanese session."""
    return session_items(_keigo_verbs(data, lesson_id),
                         lambda p, v: keigo_item(p, v, "keigo-en-jp"), n)


def quiz_keigo_jp_en(data, lesson_id, n=SESSION_SIZE):
    """Japanese → English session."""
    return session_items(_keigo_verbs(data, lesson_id),
                         lambda p, v: keigo_item(p, v, "keigo-jp-en"), n)


def quiz_keigo_hon_norm(data, lesson_id, n=SESSION_SIZE):
    """Honorific → normal session."""
    groups = keigo_groups(_keigo_verbs(data, lesson_id))
    return session_items(groups, lambda p, g: keigo_item(p, g, "keigo-hon-norm"), n)


def quiz_keigo_norm_hon(data, lesson_id, n=SESSION_SIZE):
    """Normal → honorific session."""
    return session_items(_keigo_verbs(data, lesson_id),
                         lambda p, v: keigo_item(p, v, "keigo-norm-hon"), n)


# ---------- preview table rows (Education Perfect style) ----------
def vocab_rows(lesson):
    """[(stimulus, answer, vocabId)] for the lesson's words."""
    rows = []
    for v in lesson["vocab"]:
        rows.append({"stim": _show_pair(v),
                     "ans": f'{v["english"]} · {v["reading"]}', "vid": v["id"]})
    return rows


def grammar_rows(lesson):
    rows = []
    for g in lesson["grammar"]:
        ex = g.get("example")
        ans = g["meaning"]
        if g.get("formation"):
            ans += f'\n{g["formation"]}'
        if ex:
            ans += f'\n{ex["jp"]} = {ex["en"]}'
        rows.append({"stim": g["pattern"], "ans": ans, "vid": None})
    return rows


def keigo_rows(data, lesson_id, direction):
    """Preview rows for an honorific sub-drill."""
    verbs = _keigo_verbs(data, lesson_id)
    rows = []
    if direction == "keigo-norm-hon":
        for v in verbs:
            rows.append({"stim": _show_pair(v),
                         "ans": f'{v["keigo"]}（{v["keigoKana"]}／{v["keigoMasu"]}）', "vid": v["id"]})
    elif direction == "keigo-en-jp":
        for v in verbs:
            rows.append({"stim": v["english"],
                         "ans": f'{v["keigo"]}（{v["keigoKana"]}／{v["keigoMasu"]}）', "vid": v["id"]})
    elif direction == "keigo-jp-en":
        for v in verbs:
            rows.append({"stim": _keigo_label(v), "ans": v["english"], "vid": v["id"]})
    else:  # keigo-hon-norm
        for kana, bases in _rev_map(verbs).items():
            rows.append({"stim": _keigo_label(bases[0]),
                         "ans": " / ".join(_show_pair(b) for b in bases),
                         "vid": bases[0]["id"]})
    return rows


# ---------- EP-style helpers ----------
_KANA_ONLY = re.compile(r"^[\u3040-\u30ffー〜・\s]+$")


def hint_target(item):
    """The answer a hint spells out: for Japanese answers the first kana-only
    one (easier to type than kanji), otherwise the first answer."""
    answers = [a for a in item["answers"] if a]
    if item.get("lang") == "ja":
        kana = [a for a in answers if _KANA_ONLY.match(a)]
        if kana:
            return kana[0]
    return answers[0]


def hint_text(item, letters):
    """The first `letters` characters of the hint target."""
    return hint_target(item)[:max(0, letters)]


def pool_key(x):
    """The vocab id a pool entry belongs to (matches the preview row's vid),
    or None for entries that have no word (grammar points)."""
    if isinstance(x, tuple):                 # honorific→normal group: (kana, bases)
        return x[1][0]["id"]
    if isinstance(x, dict):
        if x.get("verbBase"):
            return x["verbBase"]             # inflected form: row shows its base verb
        return x.get("id")
    return None


# ---------- grading ----------
_CONTRACTIONS = [
    (r"\bcan't\b", "can not"), (r"\bcannot\b", "can not"), (r"\bwon't\b", "will not"),
    (r"\bshan't\b", "shall not"), (r"\bain't\b", "am not"),
    (r"n't\b", " not"), (r"'re\b", " are"), (r"'ve\b", " have"), (r"'ll\b", " will"),
    (r"'d\b", " would"), (r"\bi'm\b", "i am"), (r"\bim\b", "i am"),
    (r"\b(it|that|there|here|what|who|where|he|she)'s\b", r"\1 is"),
    (r"\b(it|that|there|what|he|she)s\b(?= )", r"\1 is"),
]
_DROP = {"a", "an", "the"}
_NEGATIONS = {"not", "no", "never", "nothing", "nobody", "none", "neither", "nor"}


def _sentence_tokens(s):
    s = str(s or "").lower().replace("’", "'")
    for pat, rep in _CONTRACTIONS:
        s = re.sub(pat, rep, s)
    s = s.replace("'", "")                       # takeshi's -> takeshis, o'clock -> oclock
    s = re.sub(r"[^\w\s]", " ", s)               # punctuation and symbols -> spaces
    return [t for t in s.split() if t not in _DROP]


_FILLER = {"is", "are", "am", "was", "to", "of", "in", "at", "on", "for", "it", "that",
           "do", "does", "did", "very", "really", "so", "too", "also", "just", "i", "and"}


def _typo_distance(x, y):
    """Optimal-string-alignment distance (insert/delete/substitute/transpose)."""
    d = [[0] * (len(y) + 1) for _ in range(len(x) + 1)]
    for i in range(len(x) + 1):
        d[i][0] = i
    for j in range(len(y) + 1):
        d[0][j] = j
    for i in range(1, len(x) + 1):
        for j in range(1, len(y) + 1):
            cost = 0 if x[i - 1] == y[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and x[i - 1] == y[j - 2] and x[i - 2] == y[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(x)][len(y)]


def _is_typo(x, y):
    """A misspelling of the same word, not a different word: both words are at
    least 4 letters, and 1 edit apart (2 for words of 8+ letters)."""
    if min(len(x), len(y)) < 4:
        return False
    return _typo_distance(x, y) <= (2 if max(len(x), len(y)) >= 8 else 1)


def close_enough(typed, model):
    """True when an English sentence matches the model answer closely enough.

    Forgiven: case, punctuation, contractions (I'm / Im / I am), articles
    (a / an / the), spelling slips inside a word (libary, freind), and one
    missing or extra short filler word (is, to, very, ...).
    Never forgiven: a different word, a changed negation or number, or more
    than one missing/extra word — those change the meaning."""
    a, b = _sentence_tokens(typed), _sentence_tokens(model)
    if not a or not b:
        return False
    if a == b:
        return True
    if [t for t in a if t in _NEGATIONS] != [t for t in b if t in _NEGATIONS]:
        return False
    if [t for t in a if t.isdigit()] != [t for t in b if t.isdigit()]:
        return False
    extra_words = 0
    typos = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        typed_part, model_part = a[i1:i2], b[j1:j2]
        if op == "replace" and len(typed_part) == len(model_part):
            for x, y in zip(typed_part, model_part):
                if not _is_typo(x, y):
                    return False
                typos += 1
            continue
        # insert / delete / uneven replace: words added or missing
        if op == "replace":
            return False
        for w in typed_part + model_part:
            if w not in _FILLER:
                return False
            extra_words += 1
    return extra_words <= 1 and typos <= 3


def grade(item, answer):
    typed = norm(answer)
    if not typed:
        return False
    if typed in [norm(a) for a in item["answers"]]:
        return True
    if item.get("fuzzy"):
        return any(close_enough(answer, a) for a in item["answers"])
    return False


def is_exact(item, answer):
    """True when the answer matched exactly (no fuzzy forgiveness needed)."""
    return norm(answer) in [norm(a) for a in item["answers"]]
