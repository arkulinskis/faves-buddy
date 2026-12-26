"""Research pack: a topic (a category, a list, a tag or picked saves) as a formatted list of sources.

Formats: APA 7, MLA 9 and plain. The rules follow Purdue OWL's pages on electronic sources (checked 2026-12-26):
  APA  https://owl.purdue.edu/owl/research_and_citation/apa_style/apa_formatting_and_style_guide/reference_list_electronic_sources.html
       Author, A. A. (Year, Month Day). Title in italics. Site Name. URL     no author: the title comes first; no date: (n.d.)
       plus "Retrieved Month Day, Year, from"; author = the site's own organisation: the site name isn't repeated
  MLA  https://owl.purdue.edu/owl/research_and_citation/mla_style/mla_formatting_and_style_guide/mla_works_cited_electronic_sources.html
       Last, First. "Title." Site Name in italics, Day Mon. Year, URL. Accessed Day Mon. Year.
Nothing is ever guessed: a missing author, date or site is left out of the entry the way the style asks for and listed in
`missing`, so the page can say so. Authors and dates come from what the web page declares about itself (Fetch.parse_html)
or from what the person typed. Entries are lists of [text, italic] so every output (screen, Word, print) can show them.
The access date is the day the person last opened the page from here, or the day they saved it.
"""
import datetime as dt
import re
import unicodedata

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import Classify
from . import common as C
from . import Fetch
from . import Lifetime
from . import Store
from . import Taxonomy as T

FREE_SOURCES = 10
MAX_SOURCES = 300
STYLES = ("apa", "mla", "plain")
LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MLA = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
SITES = {"youtube.com": "YouTube", "vimeo.com": "Vimeo", "wikipedia.org": "Wikipedia"}
SUFFIX = ("jr", "sr", "ii", "iii", "iv")


# ------------------------------------------------------------------------------------------- names + dates
def people(author):
    """"Jane Q. Doe; Roe, Richard" -> [("Doe", "Jane Q."), ("Roe", "Richard")]. A comma means the person wrote the last
    name first; otherwise the last word (with small words before it, like "van der") is the last name."""
    out = []
    for name in re.split(r"\s*;\s*|\s+&\s+|\s+and\s+", author or ""):
        name = re.sub(r"\s+", " ", name).strip(" ,")
        if not name:
            continue
        if "," in name:
            last, first = [x.strip() for x in name.split(",", 1)]
            if first.lower().rstrip(".") not in SUFFIX:
                out.append((last, first))
                continue
            name = last
        w = name.split(" ")
        i = len(w) - 1
        while i > 1 and w[i - 1][:1].islower():
            i -= 1
        if w[-1][:1].islower():  # "MDN contributors": a group, not a person
            out.append((name, ""))
            continue
        out.append((" ".join(w[i:]), " ".join(w[:i])))
    return out


def _initials(first):
    out = []
    for w in first.split(" "):
        parts = [p for p in w.split("-") if p]
        if parts:
            out.append("-".join(p[0].upper() + "." for p in parts))
    return " ".join(out)


def _ymd(published):
    p = [int(x) for x in re.findall(r"\d+", published or "")[:3]]
    return (p + [0, 0, 0])[:3] if p else [0, 0, 0]


def _end(s):
    return s if re.search(r"[.?!\u2026]$", s) else s + "."


# ------------------------------------------------------------------------------------------- one source
def source_of(row):
    m = row["meta"] or {}
    dom = row["domain"] or Classify.domain_of(row["url"] or "")
    site = m.get("site_name") or next((v for k, v in SITES.items() if dom == k or dom.endswith("." + k)), "")
    video = "video" in (m.get("og_type") or "") or dom in ("youtube.com", "youtu.be", "vimeo.com") or "VideoObject" in (m.get("schema") or [])
    raw_link = m.get("link")
    ln: dict = raw_link if isinstance(raw_link, dict) else {}
    s = {"id": row.get_id(), "title": row["title"] or "", "url": row["url"], "author": m.get("author") or "", "org": bool(m.get("author_org")),
         "published": m.get("published") or "", "site": site, "domain": dom, "video": video, "accessed": C.iso((row["opened_at"] or row["created"] or C.now()).date()),
         "note": " ".join(x for x in (m.get("reason"), row["note"]) if x), "gone": ln.get("state") in ("gone", "archived"),
         "looked": bool(m.get("cite_looked"))}
    s["missing"] = [k for k in ("author", "published", "site") if not s[k]] + ([] if s["title"] and s["title"] != dom and s["title"] != "Untitled" else ["title"])
    return s


def apa(s):
    y, mo, d = _ymd(s["published"])
    date = "(%s)" % (("%d, %s %d" % (y, LONG[mo - 1], d) if d else "%d, %s" % (y, LONG[mo - 1])) if mo else y) if y else "(n.d.)"
    title, tail = s["title"] or s["url"], " [Video]" if s["video"] else ""
    if s["author"]:
        if s["org"]:
            who = s["author"]
        else:
            ns = ["%s, %s" % (l, _initials(f)) if f else l for l, f in people(s["author"])]
            if len(ns) > 20:
                ns = ns[:19] + ["\u2026 " + ns[-1]]
                who = ", ".join(ns)
            else:
                who = ns[0] if len(ns) == 1 else ", ".join(ns[:-1]) + ", & " + ns[-1]
        out = [[_end(who) + " " + date + ". ", False], [title, True], [tail if tail else "", False]]
    else:
        out = [[title, True], [tail, False], [("" if re.search(r"[.?!]$", title) and not tail else ".") + " " + date, False]]
    ends = s["author"] and re.search(r"[.?!]$", title) and not tail
    out.append(["" if ends else ".", False])
    if s["site"] and not (s["org"] and s["site"].lower() == s["author"].lower()):
        out.append([" " + _end(s["site"]), False])
    if not y:
        a = _ymd(s["accessed"])
        out.append([" Retrieved %s %d, %d, from" % (LONG[a[1] - 1], a[2], a[0]), False])
    out.append([" " + s["url"], False])
    return _join(out)


def mla(s):
    out = []
    if s["author"]:
        if s["org"]:
            who = s["author"] if s["author"].lower() != (s["site"] or "").lower() else ""
        else:
            ns = people(s["author"])
            who = "%s, %s" % ns[0] if ns[0][1] else ns[0][0]
            if len(ns) == 2:
                who += ", and " + (" ".join(x for x in (ns[1][1], ns[1][0]) if x))
            elif len(ns) > 2:
                who += ", et al."
        if who:
            out.append([_end(who) + " ", False])
    out.append(["\u201c" + _end(s["title"] or s["url"]) + "\u201d ", False])
    if s["site"]:
        out += [[s["site"], True], [", ", False]]
    y, mo, d = _ymd(s["published"])
    if y:
        out.append([((str(d) + " ") if d else "") + ((MLA[mo - 1] + " ") if mo else "") + str(y) + ", ", False])
    a = _ymd(s["accessed"])
    out.append(["%s. Accessed %d %s %d." % (s["url"], a[2], MLA[a[1] - 1], a[0]), False])
    return _join(out)


def plain(s):
    y, mo, d = _ymd(s["published"])
    date = " ".join(str(x) for x in (d or "", LONG[mo - 1] if mo else "", y) if x) if y else ""
    bits = [s["author"], s["site"], date]
    return _join([[_end(s["title"] or s["url"]), False], [" " + ", ".join(b for b in bits if b) + "." if any(bits) else "", False], [" " + s["url"], False]])


def _join(parts):
    out = []
    for t, i in parts:
        if t and out and out[-1][1] == bool(i):
            out[-1][0] += t
        elif t:
            out.append([t, bool(i)])
    return out


FORMAT = {"apa": apa, "mla": mla, "plain": plain}


def _sort_key(entry):
    t = "".join(p[0] for p in entry)
    t = re.sub(r"^(the|a|an)\s+", "", re.sub(r"^[\W_]+", "", t), flags=re.I)
    return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))


# ------------------------------------------------------------------------------------------- BibTeX + RIS
def _tex(s):
    return re.sub(r"([&%$#_{}])", r"\\\1", (s or "").replace("\\", ""))


def bibtex(sources):
    out, used = [], {}
    for s in sources:
        y, mo, d = _ymd(s["published"])
        ns = people(s["author"]) if s["author"] and not s["org"] else []
        key = re.sub(r"[^a-z0-9]", "", _sort_key([[(ns[0][0] if ns else s["domain"] or "source"), 0]])) + (str(y) if y else "nd")
        used[key] = used.get(key, 0) + 1
        if used[key] > 1:
            key += "-%d" % used[key]
        f = []
        if s["author"]:
            f.append(("author", "{%s}" % _tex(s["author"]) if s["org"] else " and ".join("%s, %s" % (_tex(l), _tex(g)) if g else "{%s}" % _tex(l) for l, g in ns)))
        f.append(("title", "{%s}" % _tex(s["title"])))
        if s["site"]:
            f.append(("howpublished", _tex(s["site"])))
        if y:
            f.append(("year", str(y)))
        if mo:
            f.append(("month", str(mo)))
        f += [("url", s["url"]), ("urldate", s["accessed"])]
        if s["note"]:
            f.append(("note", _tex(" ".join(s["note"].split())[:500])))
        out.append("@misc{%s,\n%s\n}" % (key, ",\n".join("  %s = {%s}" % kv for kv in f)))
    return "\n\n".join(out) + "\n"


def ris(sources):
    out = []
    for s in sources:
        y, mo, d = _ymd(s["published"])
        r = ["TY  - " + ("VIDEO" if s["video"] else "ELEC"), "TI  - " + s["title"]]
        if s["author"]:
            r += ["AU  - " + s["author"]] if s["org"] else ["AU  - " + (("%s, %s" % (l, f)) if f else l) for l, f in people(s["author"])]
        if y:
            r += ["PY  - %d" % y, "DA  - %d/%s/%s/" % (y, "%02d" % mo if mo else "", "%02d" % d if d else "")]
        if s["site"]:
            r.append("T2  - " + s["site"])
        r += ["UR  - " + s["url"], "Y2  - " + s["accessed"].replace("-", "/") + "/"]
        if s["note"]:
            r.append("N1  - " + " ".join(s["note"].split())[:900])
        out.append("\r\n".join(r + ["ER  - "]))
    return "\r\n\r\n".join(out) + "\r\n"


# ------------------------------------------------------------------------------------------- the page
def _rows(me, f):
    f = f if isinstance(f, dict) else {}
    if f.get("list"):
        lst = C.row_by_id(app_tables.lists, f["list"])
        if Store.role(me, lst) is None:
            return None, ""
        return [li["fave"] for li in app_tables.list_items.search(tables.order_by("added"), list=lst) if li["fave"] is not None], lst["name"]
    rows = [r for r in app_tables.faves.search(*C.BIG, tables.order_by("created"), owner=me) if r["status"] in ("kept", "inbox")]
    if f.get("cat") in T.BY_ID:
        return [r for r in rows if (r["category"] or "other") == f["cat"]], T.BY_ID[f["cat"]]["name"]
    if f.get("tag"):
        tag = C.text(f["tag"], 30).lower()
        return [r for r in rows if tag in (r["tags"] or [])], "#" + tag
    return rows, "Everything"


@anvil.server.callable(require_user=True)
def research_pack(source=None, style="apa", files=False):
    """The sources of a topic, formatted and in alphabetical order. files=True adds the BibTeX and RIS texts.
    Up to FREE_SOURCES sources are free; longer packs are part of lifetime access (the reply then holds the first ten and
    says how many wait)."""
    me = C.require_user()
    style = style if style in STYLES else "apa"
    rows, name = _rows(me, source)
    if rows is None:
        return C.fail("That list isn't there any more, or it isn't shared with you.")
    links = [r for r in rows if r["url"] and not Fetch.is_maps_url(r["url"]) and r["kind"] != "photo"]
    total, open_ = len(links), Lifetime.unlocked(me)
    cap = MAX_SOURCES if open_ else FREE_SOURCES
    out = []
    for r in links[:cap]:
        s = source_of(r)
        s["mine"] = r["owner"] == me
        if not s["mine"]:
            s["note"] = ""
        s["entry"] = FORMAT[style](s)
        out.append(s)
    out.sort(key=lambda s: _sort_key(s["entry"]))
    d = C.ok(name=name, style=style, sources=out, total=total, left_out=len(rows) - total, locked=max(0, total - cap) if not open_ else 0,
             over=max(0, total - cap) if open_ else 0, free=FREE_SOURCES, today=C.iso(C.now().date()))
    if files:
        d.update(bibtex=bibtex(out), ris=ris(out))
    return d


@anvil.server.callable(require_user=True)
def pack_topics():
    """What a pack can be made from: categories, lists and tags with web pages in them."""
    me = C.require_user()
    cats, tags = {}, {}
    for r in app_tables.faves.search(*C.BIG, owner=me):
        if r["url"] and r["status"] in ("kept", "inbox") and r["kind"] not in ("photo", "place"):
            cats[r["category"] or "other"] = cats.get(r["category"] or "other", 0) + 1
            for t in r["tags"] or []:
                tags[t] = tags.get(t, 0) + 1
    lists = [{"id": l.get_id(), "name": l["name"]} for l in app_tables.lists.search(tables.order_by("updated", ascending=False), owner=me)]
    lists += [{"id": m["list"].get_id(), "name": m["list"]["name"]} for m in app_tables.members.search(user=me) if m["list"] is not None]
    return {"cats": sorted([[k, v] for k, v in cats.items()], key=lambda x: -x[1]), "tags": sorted([[k, v] for k, v in tags.items()], key=lambda x: -x[1])[:30],
            "lists": lists[:60]}


@anvil.server.callable(require_user=True)
def pack_look_up(fave_ids):
    """Read up to 4 of these pages again for the author and date they declare. What the person typed stays."""
    me = C.require_user()
    if C.rate_limited("pack_look_up", 100, 3600):
        return C.fail("That's a lot of pages for one hour. Try again later.")
    found = 0
    for i in (fave_ids if isinstance(fave_ids, list) else [])[:4]:
        r = C.row_by_id(app_tables.faves, i)
        if r is None or r["owner"] != me or not r["url"]:
            continue
        try:
            page = Fetch.read_page(r["url"])
        except Exception as e:
            print("pack look-up: %r" % e)
            page = {}
        m = dict(r["meta"] or {}, cite_looked=True)
        for k in ("author", "published", "site_name"):
            if page.get(k) and not m.get(k):
                m[k] = page[k]
                found += 1
                if k == "author":
                    m["author_org"] = bool(page.get("author_org"))
        r["meta"] = m
    return C.ok(found=found)
