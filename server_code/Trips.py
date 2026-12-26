"""Trip links: one link where friends add places and pages to a list, without an account (#trip/<token>).

It is separate from the read-only link (#s/<token>), which stays exactly as it was. The owner switches a trip link on for a
list, decides whether additions wait for a yes, and can end the link at any moment: the address then opens nothing, and
what friends added stays with the owner. A guest gives a first name only; no email, no account.
  owner   trip_set(list, on, approve) · trip_info(list) · trip_decide(add, "yes"/"no"/"undo")
  guest   trip(token, guest) · trip_add(token, guest, name, item) · trip_take_back(token, guest, id) · trip_places(token, q)
`guest` is a random key the browser makes; only its hash is stored, so a guest can see and take back their own additions.
An addition is a row in trip_adds. Said yes to (or straight away when nothing waits), it becomes a fave of the OWNER on the
list, with list_items.guest = the first name. The server never opens an address a guest typed: pages are read later, when the
owner's own inbox reads new links (Fetch keeps its protection against internal addresses).
Limits: 12 additions a day per guest, 60 a day and 40 waiting per list, 300 things on a trip list.
"""
import datetime as dt
import hashlib
import re

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables
import anvil.tables.query as q_

from . import common as C
from . import DemoData
from . import Fetch
from . import Lifetime
from . import Lists
from . import Store
from . import Taxonomy as T

FREE_TRIPS = 1
PER_GUEST, PER_DAY, WAITING, ON_LIST = 12, 60, 40, 300
ENDED = "This trip link has ended. Ask whoever sent it for a new one."


def _first_name(v):
    """One given name, letters only: never an email address or a full name."""
    v = C.text(v, 80)
    if "@" in v:
        return ""
    w = v.split(" ")[0].strip(".,;:")
    return w if re.match(r"^[^\W\d_][^\W\d_'\u2019-]{0,19}$", w) else ""


def _hash(guest):
    g = guest if isinstance(guest, str) else ""
    return hashlib.sha256(g.encode()).hexdigest()[:40] if re.match(r"^[A-Za-z0-9]{20,64}$", g) else ""


def _open(token):
    token = C.text(token, 40)
    return app_tables.lists.get(trip_token=token) if len(token) >= 16 else None


def _own(list_id):
    me = C.require_user()
    lst = C.row_by_id(app_tables.lists, list_id)
    return me, lst if lst is not None and lst["owner"] == me else None


def _add_dict(t):
    return {"id": t.get_id(), "name": t["name"], "title": t["title"], "url": t["url"], "note": t["note"] or "", "lat": t["lat"], "lng": t["lng"],
            "address": t["address"], "status": t["status"], "created": C.iso(t["created"])}


# ------------------------------------------------------------------------------------------- the owner
@anvil.server.callable(require_user=True)
def trip_set(list_id, on, approve=None):
    """Switch the friends link on or off, or change whether additions wait for a yes. Off ends the address for good;
    switching it on again makes a new one. One open trip is free; more at the same time are part of lifetime access."""
    me, lst = _own(list_id)
    if lst is None:
        return C.fail("Only the list's owner can do that.")
    if on and not lst["trip_token"]:
        others = [l for l in app_tables.lists.search(owner=me) if l["trip_token"] and l != lst and not l["is_demo"]]
        if len(others) >= FREE_TRIPS and not Lifetime.unlocked(me):
            r = C.fail("Your trip link for \u201c%s\u201d is still open. One at a time is free: end that one first, or get lifetime access." % others[0]["name"])
            r["locked"] = True
            return r
    _set_trip(lst, bool(on), approve)
    return _info(lst)


@C.in_tx
def _set_trip(lst, on, approve):
    if on:
        upd = {"trip_token": lst["trip_token"] or Store.token(24), "trip_on": True}
        if approve is not None or lst["trip_approve"] is None:
            upd["trip_approve"] = approve is not False
        lst.update(updated=C.now(), **upd)
    else:
        lst.update(trip_token=None, trip_on=False)


def _info(lst):
    adds = list(app_tables.trip_adds.search(tables.order_by("created"), list=lst, status="waiting"))
    return C.ok(on=bool(lst["trip_token"]), token=lst["trip_token"], approve=lst["trip_approve"] is not False, waiting=[_add_dict(t) for t in adds],
                added=len(app_tables.trip_adds.search(list=lst, status="added")))


@anvil.server.callable(require_user=True)
def trip_info(list_id):
    me, lst = _own(list_id)
    return _info(lst) if lst is not None else C.fail("Only the list's owner can do that.")


@anvil.server.callable(require_user=True)
def trip_decide(add_id, answer):
    """yes: it goes on the list | no: it doesn't | undo: back to waiting (a yes is taken off the list again)."""
    me = C.require_user()
    if answer not in ("yes", "no", "undo"):
        return C.fail("Say yes or no.")
    r = _decide(me, add_id, answer)
    return r if isinstance(r, dict) else _info(r)


@C.in_tx
def _decide(me, add_id, answer):
    t = C.row_by_id(app_tables.trip_adds, add_id)
    if t is None or t["list"] is None or t["list"]["owner"] != me:
        return C.fail("That isn't there any more.")
    if answer == "yes" and t["status"] != "added":
        _put_on(t)
    elif answer == "no" and t["status"] == "waiting":
        t["status"] = "no"
    elif answer == "undo":
        if t["status"] == "added":
            _take_off(t)
        t["status"] = "waiting"
    return t["list"]


def _put_on(t):
    """The addition becomes the owner's fave on the list."""
    lst = t["list"]
    row, created = Store.create(lst["owner"], {"title": t["title"], "url": t["url"], "lat": t["lat"], "lng": t["lng"], "address": t["address"],
                                               "kind": "place" if t["lat"] is not None else None, "status": "kept"}, source="trip")
    li = Store.item_of(lst, row)
    if li is None:
        Store._add_to_list(lst["owner"], row, lst.get_id(), guest=t["name"])
    t.update(status="added", fave=row)


def _take_off(t):
    f = t["fave"]
    if f is None:
        return
    li = Store.item_of(t["list"], f)
    if li is not None and li["guest"] == t["name"]:
        li.delete()
    if f["source"] == "trip" and not len(app_tables.list_items.search(fave=f)) and not f["note"]:
        f.update(status="archived", updated=C.now())
    t["fave"] = None


# ------------------------------------------------------------------------------------------- friends (no account)
@anvil.server.callable
def trip(token, guest=None):
    """The trip as friends see it: what is on the list, plus their own additions that still wait."""
    DemoData.ensure_loaded()
    lst = DemoData.example_trip() if token == DemoData.DEMO_TRIP else _open(token)
    if lst is None:
        return C.fail(ENDED)
    me = C.me()
    d = Lists._list(lst, me, None, full=True)
    notes = {t["fave"].get_id(): t["note"] for t in app_tables.trip_adds.search(list=lst, status="added") if t["fave"] is not None and t["note"]}
    d["items"] = [{k: it.get(k) for k in ("id", "kind", "title", "url", "domain", "cat", "lat", "lng", "address", "image", "event_at", "desc",
                                          "read_min", "osm", "added_by")} for it in d["items"]]
    for it in d["items"]:
        it["trip_note"] = notes.get(it["id"]) or ""
    for k in ("members", "token", "trip", "trip_waiting", "role", "public"):
        d.pop(k, None)
    d["approve"] = lst["trip_approve"] is not False
    d["own"] = me is not None and lst["owner"] == me
    if d["own"]:
        d["list_id"] = lst.get_id()
    g = _hash(guest)
    d["mine"] = [_add_dict(t) for t in app_tables.trip_adds.search(tables.order_by("created", ascending=False), list=lst, guest=g)
                 if t["status"] in ("waiting", "added")][:40] if g else []
    return C.ok(list=d, cats=T.public(), signed_in=me is not None)


@anvil.server.callable
def trip_add(token, guest, name, item):
    """A friend adds one page or place. Answers with the trip as it is now."""
    g, n = _hash(guest), _first_name(name)
    if _open(token) is None:
        return C.fail(ENDED)
    if not g:
        return C.fail("Please reload the page and try again.")
    if not n:
        return C.fail("Your first name, please (just the first name, no email).")
    f = item if isinstance(item, dict) else {}
    url, title, note = C.text(f.get("url"), 1000), C.text(f.get("title"), 120), C.text(f.get("note"), 200)
    if url and not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    if url and not re.match(r"^https?://[^\s/$.?#][^\s]*\.[^\s]{2,}", url, re.I):
        return C.fail("That link doesn't look right. Copy it from the address bar.")
    lat, lng = Store._num(f.get("lat"), -90, 90), Store._num(f.get("lng"), -180, 180)
    if lat is None or lng is None:
        lat = lng = None
    if url and Fetch.is_maps_url(url):
        p = Fetch.parse_maps_url(url)
        lat, lng = (p["lat"], p["lng"]) if lat is None and p.get("lat") is not None else (lat, lng)
        title = title or C.text(p.get("name"), 120)
    if not title and not url:
        return C.fail("Add a link, or pick a place.")
    if not url and lat is None:
        return C.fail("Pick the place from the list, or paste a link to it.")
    if C.rate_limited("trip_add", 30, 3600):
        return C.fail("That's a lot at once. Try again in an hour.")
    r = _add_tx(C.text(token, 40), g, n, {"title": title or url, "url": url or None, "note": note or None, "lat": lat, "lng": lng,
                                         "address": C.text(f.get("address"), 200) or None})
    return r if not r.get("ok") else dict(trip(token, guest), waits=r["waits"])


@C.in_tx
def _add_tx(token, g, name, f):
    lst = _open(token)
    if lst is None:
        return C.fail(ENDED)
    since = C.now() - dt.timedelta(days=1)
    today = list(app_tables.trip_adds.search(list=lst, created=q_.greater_than(since)))
    if len([t for t in today if t["guest"] == g]) >= PER_GUEST:
        return C.fail("That's %d things today, thank you! You can add more tomorrow." % PER_GUEST)
    if len(today) >= PER_DAY or len(app_tables.trip_adds.search(list=lst, status="waiting")) >= WAITING:
        return C.fail("This trip got a lot of ideas today. Try again tomorrow.")
    if len(app_tables.list_items.search(list=lst)) >= ON_LIST:
        return C.fail("This trip list is full (%d things)." % ON_LIST)
    same = [t for t in today if t["guest"] == g and t["title"] == f["title"] and t["url"] == f["url"] and t["status"] in ("waiting", "added")]
    if same:
        return C.ok(waits=same[0]["status"] == "waiting")
    t = app_tables.trip_adds.add_row(list=lst, name=name, guest=g, status="waiting", fave=None, created=C.now(), **f)
    lst["updated"] = C.now()
    if lst["trip_approve"] is False:
        _put_on(t)
    return C.ok(waits=t["status"] == "waiting")


@anvil.server.callable
def trip_take_back(token, guest, add_id):
    g, lst = _hash(guest), _open(token)
    if lst is None:
        return C.fail(ENDED)
    _take_back(lst, g, add_id)
    return trip(token, guest)


@C.in_tx
def _take_back(lst, g, add_id):
    t = C.row_by_id(app_tables.trip_adds, add_id)
    if g and t is not None and t["list"] == lst and t["guest"] == g and t["status"] in ("waiting", "added"):
        if t["status"] == "added":
            _take_off(t)
        t["status"] = "back"


@anvil.server.callable
def trip_places(token, q):
    """Place search for a friend's addition (OpenStreetMap), only while the link is open."""
    lst, q = _open(token), C.text(q, 80)
    if lst is None:
        return C.fail(ENDED)
    if len(q) < 3:
        return C.ok(places=[])
    if C.rate_limited("trip_places", 40, 3600):
        return C.fail("That's a lot of searching. Try again later, or paste a link.")
    spot = next((li["fave"] for li in app_tables.list_items.search(list=lst) if li["fave"] is not None and li["fave"]["lat"] is not None), None)
    try:
        found = Fetch.place_search(q, spot["lat"] if spot else None, spot["lng"] if spot else None, limit=6)
    except Exception as e:
        print("trip place search failed: %r" % e)
        return C.fail("Place search doesn't answer right now. Paste a link instead.")
    return C.ok(places=[{"title": p.get("title") or p.get("name"), "address": p.get("address") or "", "lat": p.get("lat"), "lng": p.get("lng")} for p in found])
