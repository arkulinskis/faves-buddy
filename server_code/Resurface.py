"""Bring saves back at the right time. There is no background job and no notification: everything here is worked out when
the app is opened, and Home shows ONE thing to do (next_up).

  back = "sunday"   asked for on the fave (Remind me -> On a Sunday); unopened reads are offered on Sundays anyway,
                    unless Sunday reads are switched off in Tools
  back = "near"     a place that should come back when the person is close
Nearness is worked out in the browser after a tap on "What's near me?": near_places() sends the person's own saved places
to their device, and the position never leaves it.
"""
import datetime as dt
import random

import anvil.server
from anvil.tables import app_tables

from . import common as C
from . import LinkHealth
from . import Revisit
from . import Store


def _local(local, now):
    """(day, weekday 0 = Sunday, hour) in the person's own time zone, as their browser says; UTC when it doesn't."""
    d = local if isinstance(local, dict) else {}
    dow, hour, day = d.get("dow"), d.get("hour"), d.get("day")
    if isinstance(dow, (int, float)) and 0 <= dow <= 6 and isinstance(hour, (int, float)) and isinstance(day, str) and len(day) == 10:
        return day, int(dow), int(hour)
    return now.strftime("%Y-%m-%d"), (now.weekday() + 1) % 7, now.hour


def sunday_reads(rows, day):
    """Up to three unopened reads: the ones asked back for Sundays first, then long enough to enjoy and short enough
    to finish (3 to 30 minutes). The same three all day."""
    pool = [r for r in rows if r["url"] and r["opened_at"] is None and r["status"] == "kept" and LinkHealth.link_of(r).get("state") != "gone"]
    asked = [r for r in pool if (r["meta"] or {}).get("back") == "sunday"]
    rest = [r for r in pool if r not in asked and 3 <= ((r["meta"] or {}).get("read_min") or 0) <= 30]
    random.Random(day).shuffle(rest)
    return (asked + rest)[:3]


def next_up(me, rows, now, local, settings):
    """What Home offers, most useful first. Each: {kind, n, faves?}. The page shows one; "Something else" shows the next."""
    day, dow, hour = _local(local, now)
    out = []
    waiting = 0
    for lst in app_tables.lists.search(owner=me):
        if lst["trip_token"]:
            waiting += len(app_tables.trip_adds.search(list=lst, status="waiting"))
            if waiting and not any(x["kind"] == "trip" for x in out):
                out.append({"kind": "trip", "n": 0, "list": lst.get_id(), "name": lst["name"]})
    if out:
        out[0]["n"] = waiting
    slim = lambda rs: [Store.fave(r, me, lists=[], slim=True) for r in rs]
    due = [r for r in rows if r["status"] == "inbox" and r["remind_at"] is not None and r["remind_at"] <= now]
    if due:
        out.append({"kind": "due", "n": len(due), "faves": slim(due[:3])})
    soon = sorted([r for r in rows if r["event_at"] is not None and now - dt.timedelta(hours=6) < r["event_at"] < now + dt.timedelta(days=3)
                   and r["status"] != "archived"], key=lambda r: r["event_at"])
    if soon:
        out.append({"kind": "soon", "n": len(soon), "faves": slim(soon[:3])})
    if dow == 0 and settings.get("sunday_reads") is not False:
        reads = sunday_reads(rows, day)
        if reads:
            out.append({"kind": "sunday", "n": len(reads), "faves": slim(reads)})
    inbox = len([r for r in rows if r["status"] == "inbox" and not (r["remind_at"] is not None and r["remind_at"] > now)])
    if inbox:
        out.append({"kind": "inbox", "n": inbox})
    gone = [r for r in rows if r["status"] != "archived" and LinkHealth.is_broken(r)]
    if gone:
        out.append({"kind": "gone", "n": len(gone), "copies": len([r for r in gone if LinkHealth.archive_of(r).get("url")])})
    waiting = len([r for r in rows if Revisit.waiting(r, now)])
    if waiting:
        out.append({"kind": "revisit", "n": waiting})
    return out


@anvil.server.callable(require_user=True)
def near_places():
    """The person's own places, for the "near me" list their browser works out itself."""
    me = C.require_user()
    out = []
    for r in app_tables.faves.search(*C.BIG, owner=me):
        if r["lat"] is not None and r["status"] != "archived":
            out.append(Store.fave(r, me, lists=[], slim=True))
    return C.ok(places=out[:3000])
