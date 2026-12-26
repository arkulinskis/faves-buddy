"""Search inside pictures. The text is read on the person's own device (theme/assets/fb-media.js, FB.media.ocr); the server
keeps it on the fave (meta.ocr) and, in the table photo_words, where every word sits on the picture, so a search can mark it.

  store_words(row, words)   words = {"w": width, "h": height, "b": [[text, x, y, w, h], ...]} in picture pixels
  hits_for(rows, q)         {fave id: {"w", "h", "b": [[x, y, w, h], ...]}} for the words of a search
  photos_unread()           pictures saved before their text was read, a few at a time, for "Read older pictures"
Text reading makes small mistakes (Rlen for Rien), so a word of five letters or more also matches with one letter wrong,
only for text in pictures.
"""
import re
import unicodedata

import anvil.server
import anvil.tables.query as q_
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Store

NO_TEXT = "\u2014"  # read, and there was nothing to read: not offered again
MAX_WORDS = 500


def fold(s):
    """Lower case without accents: "cafe" finds "Café"."""
    s = (s or "").lower()
    if s.isascii():
        return s
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def _one_off(a, b):
    """True when a and b differ by at most one letter (changed, missing or extra)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:]
    return a[i:] == b[i + 1:] if len(a) < len(b) else a[i + 1:] == b[i:]


def close_enough(words, ocr):
    tokens = set(re.findall(r"\w{4,}", fold(ocr)))
    return all(len(w) >= 5 and any(_one_off(w, t) for t in tokens) for w in words)


def _num(v, hi):
    return max(0, min(hi, int(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else 0


def store_words(row, words):
    if not isinstance(words, dict):
        return
    w, h = _num(words.get("w"), 20000), _num(words.get("h"), 20000)
    out = []
    raw = words.get("b")
    for b in (raw if isinstance(raw, list) else [])[:MAX_WORDS]:
        if isinstance(b, (list, tuple)) and len(b) == 5 and isinstance(b[0], str) and C.text(b[0], 40):
            out.append([C.text(b[0], 40)] + [_num(x, 20000) for x in b[1:]])
    if not w or not h:
        return
    value = {"w": w, "h": h, "b": out}
    old = app_tables.photo_words.search(fave=row)
    if len(old):
        old[0].update(words=value, created=C.now())
    else:
        app_tables.photo_words.add_row(fave=row, words=value, created=C.now())


def hits_for(rows, q):
    want = [w for w in fold(q).split() if len(w) > 1]
    if not rows or not want:
        return {}
    out = {}
    for pw in app_tables.photo_words.search(fave=q_.any_of(*rows)):
        d = pw["words"] or {}
        marks = []
        for t, x, y, w, h in d.get("b") or []:
            f = fold(t).strip(".,;:!?()[]\"'")
            if any(k in f or (len(k) >= 5 and len(f) >= 4 and _one_off(k, f)) for k in want):
                marks.append([x, y, w, h])
        if marks and pw["fave"] is not None:
            out[pw["fave"].get_id()] = {"w": d["w"], "h": d["h"], "b": marks[:40]}
    return out


def _unread(r):
    return bool(r["photo_key"]) and r["status"] != "archived" and not (r["meta"] or {}).get("ocr")


def unread_count(rows):
    return len([r for r in rows if _unread(r)])


@anvil.server.callable(require_user=True)
def photos_unread(limit=4, skip=None):
    """The next few pictures without read text (skip: ids the browser couldn't open)."""
    me = C.require_user()
    skip = set(i for i in (skip or []) if isinstance(i, str)) if isinstance(skip, list) else set()
    rows = [r for r in app_tables.faves.search(*C.BIG, tables.order_by("created", ascending=False), owner=me) if _unread(r)]
    todo = [r for r in rows if r.get_id() not in skip]
    n = max(1, min(8, int(limit))) if isinstance(limit, (int, float)) else 4
    return C.ok(left=len(todo), photos=[{"id": r.get_id(), "title": r["title"], "image": Store.photo_url(r)} for r in todo[:n]])


@anvil.server.callable(require_user=True)
def photo_hits(fave_id, q):
    """Where a search's words are on one picture (the fave's own page)."""
    me = C.require_user()
    r = C.row_by_id(app_tables.faves, fave_id)
    if r is None or not Store.can_view(me, r) or r["kind"] != "photo":
        return {"hits": None}
    return {"hits": hits_for([r], C.text(q, 80)).get(r.get_id())}
