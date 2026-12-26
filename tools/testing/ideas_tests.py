"""The ten board ideas (run by test_server.py, in its namespace: call, as_user, ok, bad, denied, person, T, M, now)."""
S, D, FE, LH, CI = M["Store"], M["Dupes"], M["Fetch"], M["LinkHealth"], M["Cite"]
kim, lee = person("kim.private@example.com"), person("lee@example.com", "Lee Wong")

# ---- duplicate cleaner: the same page under five addresses, and pages that only look alike
SAME = [
    ["https://www.site.example/2026/a-long-read?utm_source=x&fbclid=1", "http://site.example/2026/a-long-read/", "https://m.site.example/2026/a-long-read",
     "https://site.example/2026/a-long-read/amp/", "https://amp.site.example/2026/a-long-read#comments"],
    ["https://en.m.wikipedia.org/wiki/Bagel", "https://en.wikipedia.org/wiki/Bagel", "http://en.wikipedia.org/wiki/Bagel#History"],
    ["https://youtu.be/dQw4w9WgXcQ?si=abc", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://m.youtube.com/watch?v=dQw4w9WgXcQ&feature=share",
     "https://www.youtube.com/shorts/dQw4w9WgXcQ"],
    ["https://site.example/docs/index.html", "https://site.example/docs/"], ["https://site.example/caf%C3%A9", "https://site.example/caf\u00e9"],
    ["https://site.example/list?b=2&a=1", "https://site.example/list?a=1&b=2"], ["https://site.example:443/x", "https://site.example/x"],
]
TRAPS = [
    ("https://shop.example/item?id=1", "https://shop.example/item?id=2"), ("https://www.youtube.com/watch?v=aaaaaaaaaaa", "https://www.youtube.com/watch?v=bbbbbbbbbbb"),
    ("https://www.google.com/search?q=ramen", "https://www.google.com/search?q=pho"), ("https://www.google.com/search?q=ramen", "https://www.google.com/search?q=ramen&tbm=isch"),
    ("https://en.wikipedia.org/wiki/Bagel", "https://fr.wikipedia.org/wiki/Bagel"), ("https://github.com/a/b?ref=main", "https://github.com/a/b?ref=dev"),
    ("https://app.example/#/one", "https://app.example/#/two"), ("https://app.example/#home", "https://app.example/#inbox"),
    ("https://blog.example/post?page=1", "https://blog.example/post?page=2"), ("https://site.example/Case", "https://site.example/case"),
    ("https://music.example/guitar", "https://music.example/guitar/amp"), ("https://a.example/x", "https://b.example/x"),
    ("https://alice.blog.example/", "https://bob.blog.example/"), ("https://site.example:8080/x", "https://site.example/x"),
    ("https://docs.example/d/abc/edit#gid=1", "https://docs.example/d/abc/edit#gid=2"), ("https://shop.example/p?color=red", "https://shop.example/p?color=blue"),
    ("https://www.youtube.com/watch?v=aaaaaaaaaaa", "https://www.youtube.com/watch?v=aaaaaaaaaaa&list=PL1"), ("https://site.example/a", "https://site.example/a/b"),
    ("https://news.example/story?lang=en", "https://news.example/story?lang=fr"), ("https://site.example/", "https://site.example/about"),
]
for group in SAME:
    assert len(set(D.same_page(u) for u in group)) == 1, [D.same_page(u) for u in group]
for a, b in TRAPS:
    assert D.same_page(a) != D.same_page(b), (a, b)
assert D.same_page("javascript:alert(1)") == "" and D.same_page("http://[bad") == ""


def raw(owner, url, **kw):
    base = dict(owner=owner, kind="link", title="A long read", url=url, url_norm=url, domain="site.example", category="read", confidence=0.5, confirmed=False,
                reasons=[], tags=[], status="inbox", stage="", osm={}, meta={}, saves=1, enriched=True, created=now, updated=now, is_demo=False, is_sample=False)
    base.update(kw)
    return T.faves.add_row(**base)


day = dt.timedelta(days=1)
as_user(kim)
five = [raw(kim, u, created=now - day * i, note="note %d" % i if i in (1, 3) else None, tags=["t%d" % i], rating=i or None, stage="want" if i == 2 else "",
            share_token="sharetokenfive%02d" % i if i in (0, 4) else None, status="kept" if i == 1 else "inbox",
            meta={"reason": "for the kitchen"} if i == 2 else {}) for i, u in enumerate(SAME[0])]
L1 = ok(call("save_list", None, {"name": "One", "faves": [five[3].get_id()]}))["list"]["id"]
trap = raw(kim, "https://shop.example/item?id=1", title="Item one"), raw(kim, "https://shop.example/item?id=2", title="Item two")
odd = raw(kim, "https://odd.example/x?utm_source=1", title="Red bicycle repair"), raw(kim, "https://odd.example/x", title="Banana bread")
d = ok(call("duplicates"))
assert len(d["groups"]) == 2 and d["extra"] == 5, d
g = next(g for g in d["groups"] if len(g["rest"]) == 4)
assert g["keep"]["id"] == five[1].get_id() and not g["unsure"], "the kept copy stays"
assert next(x for x in d["groups"] if x is not g)["unsure"], "titles with nothing in common are not merged in one go"
was = {r.get_id(): {k: r[k] for k in ("title", "note", "tags", "status", "rating", "stage", "created", "url", "share_token", "meta")} for r in five}
m = ok(call("merge_duplicates", [g["keep"]["id"], "nonsense", trap[0].get_id()]))
assert m["merged"] == 4 and len(m["merges"]) == 1
k = five[1]
assert "note 1" in k["note"] and "note 3" in k["note"] and set(k["tags"]) == {"t0", "t1", "t2", "t3", "t4"} and k["rating"] == 4 and k["stage"] == "want"
assert k["created"] == now - day * 4 and k["meta"]["reason"] == "for the kitchen" and S.lists_of_fave(k, kim) == [L1]
assert len(call("list_faves", {"status": "all"})["faves"]) == 5
as_user(None)
for i in (0, 4):
    assert ok(call("shared_fave", "sharetokenfive%02d" % i))["fave"]["id"] == k.get_id(), "a share link of a merged copy still opens"
    assert call("shared_fave", "sharetokenfive%02d" % i)["fave"]["owner"] == "Someone", "never a name from an email address"
as_user(lee)
bad(call("undo_merge", m["merges"]))
bad(call("merge_duplicates", [odd[0].get_id()]))
as_user(kim)
ok(call("update_fave", k.get_id(), {"title": "My own title"}))
assert ok(call("undo_merge", m["merges"]))["back"] == 4
for r in five:
    for f, v in was[r.get_id()].items():
        assert r[f] == v or (r is k and f == "title"), (f, r[f], v)
assert k["title"] == "My own title" and S.lists_of_fave(five[3], kim) == [L1] and S.lists_of_fave(k, kim) == []
bad(call("undo_merge", m["merges"]))
m = ok(call("merge_duplicates", [k.get_id()]))
ok(call("delete_fave", k.get_id()))
assert not len(T.faves.search(status="merged")) and not len(T.merges.search(owner=kim)), "deleting the kept one leaves nothing behind"

# ---- save with a reason
r = ok(call("save_fave", {"title": "Copper pans", "kind": "note", "reason": "for the kitchen"}))["fave"]
assert r["reason"] == "for the kitchen" and call("list_faves", {"status": "all", "q": "KITCHEN copper"})["total"] == 1
assert ok(call("update_fave", r["id"], {"reason": "x" * 400}))["fave"]["reason"] == "x" * 140
assert ok(call("update_fave", r["id"], {"reason": ""}))["fave"]["reason"] == ""

# ---- search inside pictures
import base64
PIC = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake").decode()
p = ok(call("shot_save", {"photo": PIC, "title": "Poster", "ocr": "Fete de la Musique Theatre", "words": {"w": 400, "h": 300, "b": [["F\u00eate", 10, 20, 80, 30], ["Theatre", 5, 60, 90, 20], ["bad"], [1, 2, 3, 4, 5]]}}))["fave"]
old = ok(call("shot_save", {"photo": PIC, "title": "Older"}))["fave"]
f = call("list_faves", {"status": "all", "q": "f\u00eate"})["faves"]
assert f[0]["id"] == p["id"] and f[0]["hits"] == {"w": 400, "h": 300, "b": [[10, 20, 80, 30]]}
assert call("list_faves", {"status": "all", "q": "theatrs"})["faves"][0]["hits"]["b"] == [[5, 60, 90, 20]], "one wrong letter still finds text in a picture"
assert call("list_faves", {"status": "all", "q": "zzz"})["total"] == 0 and call("photo_hits", p["id"], "fete")["hits"]["w"] == 400
u = ok(call("photos_unread", 4))
assert u["left"] == 1 and u["photos"][0]["id"] == old["id"] and call("photos_unread", 4, [old["id"]])["left"] == 0
ok(call("save_photo_ocr", old["id"], "", {}, None, None, {"w": 10, "h": 10, "b": []}))
assert call("photos_unread")["left"] == 0, "a picture without text is only read once"
as_user(lee)
assert call("photo_hits", p["id"], "fete")["hits"] is None

# ---- dead link rescue
as_user(kim)
asked = []


def fake_http(url, data=None, headers=None):
    asked.append(url)
    if "archive.org" in url:
        if "down.example" in url:
            raise FE.FetchError("busy")
        snap = {"closest": {"available": True, "status": "200", "timestamp": "20240503101112", "url": "http://web.archive.org/web/20240503101112/x"}} if "gone.example" in url else {}
        return url, json.dumps({"archived_snapshots": snap}).encode(), "application/json"
    return url, b"<html><head><title>T</title><meta name=author content='By Jane Q. Doe'><meta property='article:published_time' content='2024-03-05T10:00:00Z'></head></html>", "text/html"


keep_http, keep_status = FE.http, FE.status
FE.http = fake_http
FE.status = lambda url: (403, url, None) if "block" in url else (404, url, None)
gone, nocopy, secret, block, down, fresh = [raw(kim, u, status="kept", created=now - day * 40) for u in (
    "https://gone.example/a-page", "https://none.example/a-page", "https://none.example/a?token=abc", "https://block.example/a", "https://down.example/a", "https://new.example/a")]
fresh["created"] = now
home = call("faves_home", None, {"day": "2026-12-27", "dow": 0, "hour": 9})
assert home["links_due"] == 5
r = ok(call("monthly_check"))
assert r["checked"] == 5 and r["gone"] == 4 and r["copies"] == 1, r
assert LH.archive_of(gone) == {"url": "https://web.archive.org/web/20240503101112/x", "at": "2024-05-03", "looked": gone["meta"]["archive"]["looked"]}
assert LH.archive_of(nocopy)["url"] is None and LH.archive_of(nocopy)["looked"] and not LH.archive_of(down)
assert LH.archive_of(secret)["url"] is None and not any("token" in a for a in asked), "an address that looks private is never sent"
assert LH.link_of(block)["state"] == "unsure" and call("monthly_check")["checked"] == 0
n = len(asked)
rep = ok(call("link_report"))
assert len(rep["gone"]) == 4 and len(asked) == n, "one request per dead link"
assert ok(call("link_fix", gone.get_id(), "use_archive"))["fave"]["link_state"] == "archived"
bad(call("link_fix", nocopy.get_id(), "use_archive"))
bad(call("link_fix", down.get_id(), "look"), "the archive didn't answer")
as_user(lee)
bad(call("link_fix", nocopy.get_id(), "look"))
as_user(kim)
ok(call("set_prefs", None, {"monthly_links": False}))
assert call("faves_home")["links_due"] == 0
for bad_url in ("http://127.0.0.1/x", "http://10.0.0.5/", "http://169.254.169.254/latest", "file:///etc/passwd", "http://[::1]/"):
    try:
        FE._safe(bad_url)
        raise SystemExit("reached " + bad_url)
    except FE.FetchError:
        pass

# ---- research pack
j = raw(kim, "https://news.example/story", title="Why bread rises", status="kept", category="learn", note="Chapter 2")
assert ok(call("pack_look_up", [j.get_id()]))["found"] == 2 and j["meta"]["author"] == "Jane Q. Doe" and j["meta"]["published"] == "2024-03-05"
ok(call("update_fave", j.get_id(), {"site_name": "The News"}))
bad(call("update_fave", j.get_id(), {"published": "last spring"}))


def text_of(style, **kw):
    s = dict({"title": "Why bread rises", "url": "https://n.example/x", "author": "", "org": False, "published": "", "site": "", "video": False, "accessed": "2026-12-26"}, **kw)
    return "".join(("*%s*" % t.strip() if i else t) for t, i in CI.FORMAT[style](s))


assert text_of("apa", author="Jane Q. Doe", published="2024-03-05", site="The News") == "Doe, J. Q. (2024, March 5). *Why bread rises*. The News. https://n.example/x"
assert text_of("apa", author="Jane Doe; Vincent van Gogh; Roe-Lee, Anne-Marie", published="2024-03") == "Doe, J., van Gogh, V., & Roe-Lee, A.-M. (2024, March). *Why bread rises*. https://n.example/x"
assert text_of("apa", site="Health Canada", author="Health Canada", org=True, published="2020") == "Health Canada. (2020). *Why bread rises*. https://n.example/x"
assert text_of("apa", site="The News") == "*Why bread rises*. (n.d.). The News. Retrieved December 26, 2026, from https://n.example/x", text_of("apa", site="The News")
assert text_of("apa", title="Why?", author="Jane Doe", published="2024") == "Doe, J. (2024). *Why?* https://n.example/x", text_of("apa", title="Why?", author="Jane Doe", published="2024")
assert "[Video]. YouTube." in text_of("apa", video=True, site="YouTube", author="Jane Doe", published="2024")
assert text_of("mla", author="Jane Q. Doe", published="2024-03-05", site="The News") == "Doe, Jane Q. \u201cWhy bread rises.\u201d *The News*, 5 Mar. 2024, https://n.example/x. Accessed 26 Dec. 2026."
assert text_of("mla", author="Jane Doe; Sam Roe", site="S").startswith("Doe, Jane, and Sam Roe. \u201cWhy") and text_of("mla", author="A B; C D; E F").startswith("B, A, et al. ")
assert text_of("mla", title="Why?") == "\u201cWhy?\u201d https://n.example/x. Accessed 26 Dec. 2026."
assert text_of("plain") == "Why bread rises. https://n.example/x"
pk = ok(call("research_pack", {"cat": "learn"}, "apa", True))
one = next(s for s in pk["sources"] if s["id"] == j.get_id())
assert one["missing"] == [] and "author = {Doe, Jane Q.}" in pk["bibtex"] and "AU  - Doe, Jane Q." in pk["ris"] and "N1  - Chapter 2" in pk["ris"]
assert "author" in next(s for s in ok(call("research_pack", {}, "mla"))["sources"] if s["id"] == gone.get_id())["missing"]
CI.Lifetime, real = type("L", (), {"unlocked": staticmethod(lambda u=None: False)}), CI.Lifetime
for i in range(12):
    raw(kim, "https://many.example/%d" % i, title="Many %d" % i, tags=["thesis"], status="kept")
pk = ok(call("research_pack", {"tag": "thesis"}))
assert len(pk["sources"]) == 10 and pk["locked"] == 2 and pk["total"] == 12
CI.Lifetime = real
assert len(ok(call("research_pack", {"tag": "thesis"}))["sources"]) == 12
FE.http, FE.status = keep_http, keep_status

# ---- decide mode
dp = ok(call("decide_pool", {"tag": "thesis"}))
assert dp["total"] == 12 and any(t == ["thesis", 12] for t in dp["piles"]["tags"])
ids = [x["id"] for x in dp["items"]]
w = ok(call("decide_drop", ids[:2]))["was"]
assert ok(call("decide_pool", {"tag": "thesis"}))["total"] == 10 and T.faves.get_by_id(ids[0])["status"] == "archived"
as_user(lee)
assert ok(call("decide_undo", w))["back"] == 0 and ok(call("decide_drop", ids))["was"] == {}
as_user(kim)
assert ok(call("decide_undo", w))["back"] == 2 and ok(call("decide_pool", {"tag": "thesis"}))["total"] == 12

# ---- resurface: Sundays and nearby
sun = raw(kim, "https://slow.example/essay", title="Slow essay", status="kept", meta={"read_min": 12}, created=now - day * 9)
nx = lambda dow: {x["kind"]: x for x in call("faves_home", None, {"day": "2026-12-27", "dow": dow, "hour": 9})["next"]}
assert sun.get_id() in [x["id"] for x in nx(0)["sunday"]["faves"]] and "sunday" not in nx(1)
ok(call("set_prefs", None, {"sunday_reads": False}))
assert "sunday" not in nx(0)
bad(call("update_fave", sun.get_id(), {"back": "near"}), "no place yet")
ok(call("update_fave", sun.get_id(), {"lat": 45.5, "lng": -73.5, "back": "near"}))
assert sun.get_id() in [x["id"] for x in ok(call("near_places"))["places"] if x["back"] == "near"]

# ---- trip links
as_user(kim)
trip_l = ok(call("save_list", None, {"name": "Lisbon", "faves": [sun.get_id()]}))["list"]["id"]
assert not T.lists.get_by_id(trip_l)["trip_token"]
tok = ok(call("trip_set", trip_l, True))["token"]
G1, G2 = "guest1" + "a" * 20, "guest2" + "b" * 20
as_user(None)
t = ok(call("trip", tok, G1))["list"]
assert t["owner"] == "Someone" and "members" not in t and "kim" not in json.dumps(t).lower() and "note" not in t["items"][0]
bad(call("trip_add", tok, G1, "someone@example.com", {"title": "X", "lat": 1, "lng": 2}))
bad(call("trip_add", tok, "short", "Ana", {"title": "X", "lat": 1, "lng": 2}))
bad(call("trip_add", tok, G1, "Ana", {"title": "Only words"}))
bad(call("trip_add", tok, G1, "Ana", {"url": "javascript:alert(1)"}))
a1 = ok(call("trip_add", tok, G1, "Ana Maria Silva", {"url": "https://pastry.example/tarts", "title": "Tarts", "note": "Go early"}))
assert a1["waits"] and a1["list"]["mine"][0]["name"] == "Ana" and len(a1["list"]["items"]) == 1
assert ok(call("trip", tok, G2))["list"]["mine"] == [], "a guest doesn't see what others proposed until it's on the list"
assert denied("trip_set", trip_l, False) and denied("trip_info", trip_l) and denied("trip_decide", "x", "yes")
as_user(lee)
bad(call("trip_decide", a1["list"]["mine"][0]["id"], "yes"))
bad(call("trip_info", trip_l))
as_user(kim)
assert {x["kind"]: x for x in call("faves_home")["next"]}["trip"]["n"] == 1
i = ok(call("trip_info", trip_l))
i = ok(call("trip_decide", i["waiting"][0]["id"], "yes"))
assert i["waiting"] == [] and i["added"] == 1
gl = ok(call("get_list", trip_l))["list"]
tarts = next(x for x in gl["items"] if x["title"] == "Tarts")
assert tarts["added_by"] == "Ana" and tarts["mine"] and not T.faves.get_by_id(tarts["id"])["enriched"], "the server doesn't open a guest's address by itself"
as_user(None)
assert [x["trip_note"] for x in ok(call("trip", tok, G2))["list"]["items"] if x["title"] == "Tarts"] == ["Go early"]
as_user(kim)
ok(call("trip_decide", T.trip_adds.search(title="Tarts")[0].get_id(), "undo"))
assert len(ok(call("get_list", trip_l))["list"]["items"]) == 1
ok(call("trip_set", trip_l, True, False))
as_user(None)
a2 = ok(call("trip_add", tok, G2, "Bo", {"title": "Miradouro", "lat": 38.71, "lng": -9.13}))
assert not a2["waits"] and any(x["title"] == "Miradouro" and x["added_by"] == "Bo" for x in a2["list"]["items"])
mine = a2["list"]["mine"][0]["id"]
assert any(x["title"] == "Miradouro" for x in ok(call("trip_take_back", tok, G1, mine))["list"]["items"]), "only your own additions"
assert not any(x["title"] == "Miradouro" for x in ok(call("trip_take_back", tok, G2, mine))["list"]["items"])
full = [call("trip_add", tok, G2, "Bo", {"title": "Spot %d" % n, "lat": 38 + n / 100, "lng": -9}) for n in range(14)]
assert [x["ok"] for x in full].count(True) == 11 and "tomorrow" in full[-1]["error"]
as_user(kim)
L2 = ok(call("save_list", None, {"name": "Rome"}))["list"]["id"]
TR = M["Trips"]
TR.Lifetime, real = CI.Lifetime.__class__ and type("L", (), {"unlocked": staticmethod(lambda u=None: False)}), TR.Lifetime
assert bad(call("trip_set", L2, True))["locked"]
TR.Lifetime = real
s1 = ok(call("set_public", trip_l, True))["token"]
ok(call("trip_set", trip_l, False))
as_user(None)
for r in (call("trip", tok, G2), call("trip_add", tok, G2, "Bo", {"title": "X", "lat": 1, "lng": 1}), call("trip_take_back", tok, G2, mine), call("trip_places", tok, "cafe")):
    assert "ended" in bad(r)["error"]
assert ok(call("shared_list", s1))["list"]["name"] == "Lisbon", "the read-only link is another link"
as_user(kim)
assert ok(call("trip_set", trip_l, True))["token"] != tok, "an ended link never works again"
ok(call("invite", trip_l, "lee@example.com", "viewer"))
as_user(lee)
call("my_lists")
v = ok(call("get_list", trip_l))["list"]
assert "token" not in v and "trip" not in v and all(not x["can_remove"] for x in v["items"]) and "kim.private" not in json.dumps(v)
bad(call("trip_set", trip_l, False))
bad(call("list_add", trip_l, []))

# ---- tab bankruptcy (the extension's door)
CL = M["Clip"]
tabs = [{"url": "https://tabs.example/%d" % n, "title": "Tab %d" % n, "last": 1700000000000 + n, "win": n % 2} for n in range(150)]
s = CL._do(kim, "save_set", {"items": tabs[:100], "group": "Everything open"})
assert s["ok"] and s["total"] == 100
s = CL._do(kim, "save_set", {"items": tabs[100:], "id": s["id"]})
s = CL._do(kim, "save_set", {"items": tabs[100:], "id": s["id"]})
assert s["total"] == 150 and s["added"] == 0, "a piece sent twice isn't counted twice"
c = CL._do(kim, "check_set", {"id": s["id"]})
assert sorted(c["urls"]) == sorted(t["url"] for t in tabs)
assert CL._do(lee, "check_set", {"id": s["id"]})["ok"] is False and CL._do(lee, "save_set", {"items": tabs[:1], "id": s["id"]})["ok"] is False
assert len(CL._do(kim, "tabset_urls", {"id": s["id"]})["urls"]) == 150 and len(CL._do(kim, "tabset_urls", {"id": s["id"], "all": True})["windows"]) == 150
as_user(kim)
ts = next(x for x in call("tabsets")["tabsets"] if x["id"] == s["id"])
assert ts["count"] == 150 and [x["title"] for x in ts["recent"]] == ["Tab %d" % n for n in range(149, 139, -1)] and len(ts["urls"]) == 150
w = CL._do(kim, "save_many", {"items": [{"url": tabs[0]["url"], "title": "Tab 0"}], "group": "Old extension"})
assert w["ok"] and w["again"] == 1 and CL._do(kim, "tabset_urls", {"id": w["tabset"]})["urls"] == [tabs[0]["url"]], "a page saved before can still be reopened from its set"

# ---- export
e = call("export_all")
assert any(L1 != x["id"] for x in e["lists"]) and len(e["faves"]) > 150 and all("lists" in x for x in e["faves"])
as_user(None)
