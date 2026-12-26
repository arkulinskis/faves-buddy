"""Duplicate cleaner (Tools -> Tidy duplicates): the same page saved under several addresses, merged into one fave.

  same_page(url)          the page an address points at, written one way: http or https, www / m. / mobile / amp, tracking
                          tags, index.html, a trailing slash and a plain #anchor don't matter. Everything that can change
                          WHICH page it is stays: ?id=, YouTube's v= and list=, searches, languages, ports, #/routes, ?ref=
                          (on GitHub that is a branch). When in doubt two addresses count as two pages.
  duplicates()            the groups, each with the copy that stays and the copies that would go into it. Groups whose
                          titles have nothing in common are marked `unsure` and are never merged in one go.
  merge_duplicates(ids)   merges groups. The kept fave gets every note, reason, tag, list, star, status and the earliest
                          date. The other copies aren't deleted: they are set aside (owner None, status "merged"), so
                          their share links still open the kept fave and Undo can bring them back.
  undo_merge(id)          puts the copies back exactly as they were. Things changed on the kept fave since then stay.
"""
import datetime as dt
import re
import urllib.parse
from typing import Any

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Fetch
from . import Store

# Only tags that never change what a page shows. Not "ref", "id", "source", "s", "t", "page", "lang".
TRACK = re.compile(r"^(utm_\w+|fbclid|gclid|dclid|gbraid|wbraid|msclkid|mc_cid|mc_eid|igshid|igsh|yclid|_hsenc|_hsmi|mkt_tok|_ga|_gl|"
                   r"ref_src|ref_url|cmpid|smid|wt\.mc_id|oly_enc_id|oly_anon_id|vero_id|vero_conv|__twitter_impression|amp|outputtype)$", re.I)
SITE_TRACK = {"youtube.com": {"si", "feature", "pp", "ab_channel"}, "open.spotify.com": {"si"}, "instagram.com": {"hl"},
              "medium.com": {"source"}, "x.com": {"s"}, "twitter.com": {"s"}}
MAX_GROUPS = 200
FIELDS = ("title", "note", "category", "confidence", "confirmed", "reasons", "tags", "status", "stage", "rating", "lat", "lng", "address",
          "osm", "meta", "saves", "remind_at", "event_at", "opened_at", "created", "enriched")
DATES = ("remind_at", "event_at", "opened_at", "created")


def _host(host):
    host = (host or "").lower().rstrip(".")
    parts = [p for p in host.split(".") if p]
    if len(parts) > 2 and parts[0] == "www":
        parts = parts[1:]
    if len(parts) > 2 and parts[0] in ("m", "mobile", "amp"):
        parts = parts[1:]
    elif len(parts) > 3 and parts[1] == "m":  # en.m.wikipedia.org
        parts = [parts[0]] + parts[2:]
    return ".".join(parts)


def same_page(url):
    """One spelling for every address of the same page ("" when it isn't a web address)."""
    url = (url or "").strip()
    try:
        u = urllib.parse.urlparse(url)
        port = u.port
    except ValueError:
        return ""
    if u.scheme.lower() not in ("http", "https") or not u.hostname:
        return ""
    host = _host(u.hostname)
    path = urllib.parse.quote(urllib.parse.unquote(u.path or "/"), safe="/:@!$&'()*+,;=~-._")
    q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True)]
    if host == "youtu.be" and len(path) > 1:
        q.append(("v", path.strip("/").split("/")[0]))
        host, path = "youtube.com", "/watch"
    elif host == "youtube.com":
        m = re.match(r"^/(?:shorts|embed|live)/([\w-]{6,})/?$", path)
        if m:
            q.append(("v", m.group(1)))
            path = "/watch"
    path = re.sub(r"/(?:index|default)\.(?:html?|php|aspx?)$", "/", path, flags=re.I)
    path = re.sub(r"\.amp(?=\.html$)", "", path, flags=re.I)
    path = re.sub(r"(/[^/]*(?:-[^/]*-|\d{4}|\.html?)[^/]*)/amp/?$", r"\1", path, flags=re.I)  # an article's AMP copy, not /guitar/amp
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    site = next((v for d, v in SITE_TRACK.items() if host == d or host.endswith("." + d)), set())
    q = sorted((k, v) for k, v in q if not TRACK.match(k) and k not in site)
    frag = u.fragment or ""
    frag = frag.split(":~:")[0]
    if path != "/" and re.match(r"^[A-Za-z][\w.-]*$", frag):
        frag = ""  # a heading on the same page (on a site's front page it may be an app's own page, so it stays)
    out = host + (":%d" % port if port and port not in (80, 443) else "") + path
    return out + ("?" + urllib.parse.urlencode(q) if q else "") + ("#" + frag if frag else "")


def _words(s):
    return set(w for w in re.findall(r"\w{3,}", (s or "").lower()) if w not in ("the", "and", "for", "com", "www"))


def _alike(a, b):
    """Could these two titles be the same page? True when either is missing or they share a word."""
    ta, tb = _words(a["title"]), _words(b["title"])
    plain = lambda r: not r["title"] or r["title"] == "Untitled" or (r["domain"] and r["title"] == r["domain"])
    return plain(a) or plain(b) or not ta or not tb or len(ta & tb) >= max(1, min(len(ta), len(tb)) // 3)


def _score(r):
    """Which copy stays: kept before inbox before archived, then the one with a picture or your own words, a normal
    https address before a mobile one, then the oldest."""
    u = urllib.parse.urlparse(r["url"] or "")
    odd = _host(u.hostname) != re.sub(r"^www\.", "", (u.hostname or "").lower()) or "/amp" in (u.path or "")
    m = r["meta"] or {}
    return (0 if r["photo_key"] else 1, {"kept": 0, "inbox": 1}.get(r["status"], 2), 0 if (r["note"] or m.get("reason")) else 1,
            1 if odd else 0, 0 if u.scheme == "https" else 1, len(u.query or ""), r["created"] or C.now())


def _groups(me):
    by = {}
    for r in app_tables.faves.search(owner=me):
        if not r["url"] or r["kind"] == "photo" or Fetch.is_maps_url(r["url"]):
            continue
        k = same_page(r["url"])
        if k:
            by.setdefault(k, []).append(r)
    out = []
    for rows in by.values():
        if len(rows) < 2:
            continue
        rows.sort(key=_score)
        keep, rest = rows[0], [r for r in rows[1:] if not r["photo_key"]]
        if rest:
            out.append((keep, rest))
    out.sort(key=lambda g: -len(g[1]))
    return out


def _mini(r):
    return {"id": r.get_id(), "title": r["title"] or "Untitled", "url": r["url"], "status": r["status"], "cat": r["category"] or "other",
            "created": C.iso(r["created"]), "note": (r["note"] or "")[:140], "reason": Store.reason_of(r), "tags": (r["tags"] or [])[:5]}


def count_for(rows):
    """How many extra copies there are in rows already loaded (for Home)."""
    seen, n = set(), 0
    for r in rows:
        if r["url"] and r["kind"] != "photo" and r["status"] != "archived" and not Fetch.is_maps_url(r["url"]):
            k = same_page(r["url"])
            n += k in seen
            seen.add(k)
    return n


@anvil.server.callable(require_user=True)
def duplicates():
    me = C.require_user()
    groups = _groups(me)
    merged = []
    for m in app_tables.merges.search(tables.order_by("created", ascending=False), owner=me):
        if m["keep"] is not None and len(merged) < 20:
            merged.append({"id": m.get_id(), "title": m["keep"]["title"], "n": len(m["gone"] or []), "when": C.iso(m["created"]),
                           "fave": m["keep"].get_id()})
    return C.ok(groups=[{"keep": _mini(k), "rest": [_mini(r) for r in rest], "unsure": not all(_alike(k, r) for r in rest)}
                        for k, rest in groups[:MAX_GROUPS]],
                extra=sum(len(rest) for _, rest in groups), merged=merged)


def _plain(v):
    return C.iso(v) if isinstance(v, (dt.datetime, dt.date)) else v


def _snap(r):
    return {k: _plain(r[k]) for k in FIELDS}


@tables.in_transaction
def _merge(me, keep_id, rest_ids):
    """Merge one group. Every row is read and checked again inside the transaction."""
    keep = C.row_by_id(app_tables.faves, keep_id)
    if keep is None or keep["owner"] != me:
        return None
    key = same_page(keep["url"])
    rest = [r for r in (C.row_by_id(app_tables.faves, i) for i in rest_ids)
            if r is not None and r != keep and r["owner"] == me and not r["photo_key"] and key and same_page(r["url"]) == key]
    if not rest:
        return None
    before, lists_added, copies = _snap(keep), [], []
    everyone = [keep] + rest
    notes = []
    for r in everyone:
        n = (r["note"] or "").strip()
        if n and not any(n in x for x in notes):
            notes.append(n)
    reasons = []
    for r in everyone:
        x = Store.reason_of(r)
        if x and x not in reasons:
            reasons.append(x)
    meta = {}
    for r in reversed(everyone):
        meta.update({k: v for k, v in (r["meta"] or {}).items() if v not in (None, "", [])})
    meta.pop("link", None)
    if (keep["meta"] or {}).get("link"):
        meta["link"] = keep["meta"]["link"]
    if reasons:
        meta["reason"] = " / ".join(reasons)[:600]
    tags = []
    for r in everyone:
        tags += [t for t in (r["tags"] or []) if t not in tags]
    if tags:
        meta["tags_edited"] = True
    first = lambda k: next((r[k] for r in everyone if r[k] is not None), None)
    sure = next((r for r in everyone if r["confirmed"]), keep)
    stages = [r["stage"] or "" for r in everyone]
    titles = [r["title"] for r in everyone if r["title"] and r["title"] not in ("Untitled", r["domain"])]
    status = next((s for s in ("kept", "inbox", "archived") if any(r["status"] == s for r in everyone)), "inbox")
    created = [r["created"] for r in everyone if r["created"]]
    opened = [r["opened_at"] for r in everyone if r["opened_at"]]
    keep.update(title=titles[0] if titles else keep["title"], note="\n\n".join(notes) or None, category=sure["category"],
                confidence=sure["confidence"], confirmed=bool(sure["confirmed"]), reasons=sure["reasons"], tags=tags, status=status,
                stage=next((s for s in ("loved", "been", "want") if s in stages), ""), rating=max(r["rating"] or 0 for r in everyone) or None,
                lat=first("lat"), lng=first("lng"), address=first("address"), osm=next((r["osm"] for r in everyone if r["osm"]), keep["osm"]),
                meta=meta, saves=sum(r["saves"] or 1 for r in everyone), remind_at=first("remind_at"), event_at=first("event_at"),
                opened_at=max(opened) if opened else None, created=min(created) if created else keep["created"],
                enriched=any(r["enriched"] for r in everyone), updated=C.now())
    for r in rest:
        items = []
        for li in list(app_tables.list_items.search(fave=r)):
            lst, by = li["list"], li["added_by"]
            if lst is None:
                li.delete()
                continue
            items.append({"list": lst.get_id(), "by": by.get_id() if by is not None else None, "added": C.iso(li["added"]),
                          "demo": bool(li["is_demo"]), "guest": li["guest"]})
            if Store.item_of(lst, keep) is None:
                app_tables.list_items.add_row(list=lst, fave=keep, added_by=by, added=li["added"], is_demo=bool(li["is_demo"]), guest=li["guest"])
                lists_added.append(lst.get_id())
            li.delete()
        for t in app_tables.trip_adds.search(fave=r):
            t["fave"] = keep
        copies.append({"id": r.get_id(), "status": r["status"], "items": items,
                       "tabset": r["tabset"].get_id() if r["tabset"] is not None else None})
        if r["tabset"] is not None and keep["tabset"] is None:
            keep["tabset"] = r["tabset"]
        r.update(owner=None, status="merged", tabset=None)
    gone: Any = rest
    m = app_tables.merges.add_row(owner=me, keep=keep, gone=gone, created=C.now(),
                                  before={"was": before, "now": _snap(keep), "copies": copies, "lists": lists_added})
    return {"id": m.get_id(), "n": len(rest)}


@anvil.server.callable(require_user=True)
def merge_duplicates(keep_ids):
    """Merge the groups whose kept copy is in keep_ids (up to 50 per call). Returns the merges, for Undo."""
    me = C.require_user()
    if not isinstance(keep_ids, list) or not keep_ids:
        return C.fail("Pick at least one page to merge.")
    groups = {k.get_id(): [r.get_id() for r in rest] for k, rest in _groups(me)}
    done = []
    for i in keep_ids[:50]:
        r = _merge(me, i, groups[i]) if isinstance(i, str) and i in groups else None
        if r:
            done.append(r)
    if not done:
        return C.fail("Those were already merged or changed. The list is up to date now.")
    return C.ok(merges=[d["id"] for d in done], merged=sum(d["n"] for d in done))


@anvil.server.callable(require_user=True)
def undo_merge(merge_ids):
    me = C.require_user()
    n = 0
    for i in (merge_ids if isinstance(merge_ids, list) else [merge_ids])[:50]:
        n += _undo(me, i)
    return C.ok(back=n) if n else C.fail("That merge was already undone.")


@tables.in_transaction
def _undo(me, merge_id):
    m = C.row_by_id(app_tables.merges, merge_id)
    if m is None or m["owner"] != me:
        return 0
    b, keep, n = m["before"] or {}, m["keep"], 0
    copies = {c["id"]: c for c in b.get("copies") or []}
    if keep is not None:
        now, upd = _snap(keep), {}
        for k in FIELDS:
            if now[k] == (b.get("now") or {}).get(k):  # not touched since the merge
                v = (b.get("was") or {}).get(k)
                upd[k] = Store.parse_when(v) if k in DATES else v
        keep.update(**upd)
        for lid in b.get("lists") or []:
            lst = C.row_by_id(app_tables.lists, lid)
            li = Store.item_of(lst, keep) if lst is not None else None
            if li is not None:
                li.delete()
    for r in m["gone"] or []:
        c = copies.get(r.get_id()) or {}
        ts = C.row_by_id(app_tables.tabsets, c.get("tabset"))
        r.update(owner=me, status=c.get("status") if c.get("status") in Store.STATUSES else "kept", tabset=ts)
        for it in c.get("items") or []:
            lst = C.row_by_id(app_tables.lists, it.get("list"))
            if lst is not None and Store.item_of(lst, r) is None:
                app_tables.list_items.add_row(list=lst, fave=r, added_by=C.row_by_id(app_tables.users, it.get("by")) or me,
                                              added=Store.parse_when(it.get("added")) or C.now(), is_demo=bool(it.get("demo")), guest=it.get("guest"))
        n += 1
    m.delete()
    return n


def kept_for(row):
    """The fave a merged copy went into (merges can chain), or None."""
    for _ in range(10):
        m = next(iter(app_tables.merges.search(gone=[row])), None)
        if m is None or m["keep"] is None:
            return None
        row = m["keep"]
        if row["status"] != "merged":
            return row
    return None


def forget(row):
    """The kept fave is being deleted for good: its set-aside copies go too."""
    for m in list(app_tables.merges.search(keep=row)):
        for r in m["gone"] or []:
            if r["status"] == "merged":
                forget(r)
                r.delete()
        m.delete()
