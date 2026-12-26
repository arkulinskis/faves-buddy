import re

import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import HomeTemplate
from ... import fb, router, state

KINDS = [("Everything", ""), ("Places", "place"), ("Links", "link"), ("Pictures", "photo"), ("Notes", "note"), ("Ideas", "idea")]
STATUSES = [("Kept", "kept"), ("Kept + inbox", "all"), ("Archived", "archived")]
SORTS = [("Newest first", "new"), ("Oldest first", "old"), ("A to Z", "az"), ("Most loved", "loved"), ("Coming up", "soon")]
LINK = re.compile(r"^(https?://|www\.)\S+$|^[\w-]+(\.[\w-]+)+/\S*$", re.I)


class Home(HomeTemplate):
    """#home (also #home/cat/<id>, #home/tag/<t>): one field, one thing to do, then the library.
    The field searches as you type (titles, notes, reasons, the words inside pictures); a pasted link offers to save it
    with an optional reason; text that matches nothing can become a note. Below it ONE card from faves_home()["next"]
    (friends' additions, reminders, coming up, Sunday reads, inbox, lost pages, never opened), "Something else" shows the
    next. The library: category chips, the rest of the filters behind "Filter", "Show more".
    Server: faves_home(filters, local), list_faves(filters, offset), save_fave, load_samples, photos_unread, monthly_check."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.f: dict = dict(state.store_get("home.filters", None) or {"status": "kept"})
        self.f.pop("q", None)
        if len(args) > 1 and args[0] == "cat":
            self.f = dict(status="kept", cat=args[1])
        elif len(args) > 1 and args[0] == "tag":
            self.f = dict(status="kept", tag=args[1])
        elif fb._cache.get("q"):
            self.f["q"] = fb._cache["q"]
        self.offset = 0
        self.here = None
        self.alive = True
        self._qtimer = None
        self.next = []
        self.next_i = 0
        self.unread = 0
        self.skipped = 0
        state.heading(self.hello, 1)
        self.kind_box.items = KINDS
        self.status_box.items = STATUSES
        self.sort_box.items = SORTS
        for box, label in ((self.kind_box, "Kind"), (self.status_box, "Status"), (self.sort_box, "Sort"), (self.reason_box, "Why keep it?"),
                           (self.search_box, "Search your faves, or paste a link to save it")):
            state.set_control_attr(box, "aria-label", label)
        state.set_control_attr(self.reason_box, "maxlength", "140")
        state.live(self.total_label)
        if window.innerWidth < 520:
            self.search_box.placeholder = "Search, or paste a link"
        self.paste_part.visible = self.filter_part.visible = self.unread_part.visible = False
        state.set_control_attr(self.filter_button, "aria-expanded", "false")
        self.cat_chips.add_event_handler("x-chip", self._cat_picked)
        self.tag_chips.add_event_handler("x-chip", self._tag_picked)
        self._load()

    def leave(self):
        self.alive = False

    # ---- data
    def _filters_now(self):
        """What the server is asked for: searching also looks in the inbox."""
        f = dict(self.f)
        if f.get("q") and (f.get("status") or "kept") == "kept":
            f["status"] = "all"
        return f

    def _load(self):
        fb.boot()
        self.here = fb.geo(False)
        d = state.call("faves_home", self._filters_now(), fb.from_js(window.FB.localNow()))
        if d is None:
            return
        self.d = d
        fb.set_inbox(d["inbox"])
        me = state.me() or {}
        self.hello.text = "Hi %s 👋" % ((me.get("name") or "there").split(" ")[0])
        self.summary.text = "%s kept" % state.plural(d["total_kept"], "fave") if d["count_all"] else "Your collection starts here."
        broken = d.get("broken") or 0
        self.status_box.items = STATUSES + ([("Broken links (%d)" % broken, "broken")] if broken or self.f.get("status") == "broken" else [])
        empty = not d["count_all"]
        self.welcome.visible, self.collection.visible = empty, not empty
        self.next = list(d.get("next") or [])
        r = d.get("rediscover")
        if r:
            self.next.append({"kind": "rediscover", "n": 1, "faves": [r]})
        self.next_i = 0
        self._draw_next()
        if empty:
            return
        self.search_box.text = self.f.get("q") or ""
        self.unread = d.get("unread_photos") or 0
        self._filters()
        self._grid(d["faves"], d["total"], d["more"], False)
        self.samples_note.visible = bool(d.get("has_samples"))
        if d.get("links_due"):
            window.setTimeout(self._monthly, 1500)

    def _monthly(self):
        """A month has passed since the links were looked at: check a few, quietly. What it finds shows as the card."""
        if not self.alive:
            return
        r = state.call_quiet("monthly_check") or {}
        if self.alive and r.get("gone") and not any(x["kind"] == "gone" for x in self.next):
            self.next.append({"kind": "gone", "n": r["gone"], "copies": r.get("copies") or 0})
            self._draw_next()

    # ---- the one thing to do
    def _draw_next(self):
        self.next_part.visible = bool(self.next) and not self.f.get("q")
        if not self.next:
            return
        x = self.next[self.next_i % len(self.next)]
        k, n = x["kind"], x.get("n") or 0
        one = n == 1
        faves = x.get("faves") or []
        link, text = None, ""
        if k == "trip":
            title = "Friends added %s to “%s”" % (state.plural(n, "thing"), x.get("name") or "your list")
            sub, link, text = "Say yes or no to each. Nothing joins the list by itself.", router.href("list", x["list"]), "Look at them"
        elif k == "due":
            title, sub = "Back, as you asked", "You asked for %s today." % ("this one" if one else "these")
            link, text = "#inbox", "Open the inbox"
        elif k == "soon":
            title, sub = "Coming up", "In the next three days."
        elif k == "sunday":
            title = "A read for this Sunday" if one else "%d reads for this Sunday" % n
            sub = "Saved, never opened, short enough to finish."
        elif k == "inbox":
            title = "%s waiting in your inbox" % ("1 thing is" if one else "%d things are" % n)
            sub, link, text = "Each one already has a suggestion. Confirm them in a minute.", "#inbox", "Sort now"
        elif k == "gone":
            c = x.get("copies") or 0
            title = "1 saved page has disappeared" if one else "%d saved pages have disappeared" % n
            sub = ("The Internet Archive kept a copy of %s." % ("it" if one else ("all of them" if c >= n else "%d of them" % c))) if c else "See which ones, and look for a copy."
            link, text = "#tools/links", "Rescue " + ("it" if one else "them")
        elif k == "revisit":
            title = "%s you kept but never opened" % state.plural(n, "save")
            sub, link, text = "Still want them? A two-minute look, one card at a time.", "#revisit", "Have a look"
        else:
            title, sub = "Remember this one?", "You saved it %s." % (state.ago(faves[0].get("created")) if faves else "a while ago")
        state.set_attr(self.next_part, "data-kind", k)
        self.dom_nodes["next_title"].textContent = title
        self.dom_nodes["next_sub"].textContent = sub
        self.next_link.visible = bool(link)
        if link:
            state.set_attr(self.next_link, "href", link)
            self.dom_nodes["next_link_text"].textContent = text
        self.next_rows.items = [dict(f, _from=self.here, _extra=self._extra(k, f)) for f in faves]
        self.next_rows.visible = bool(faves)
        self.else_button.visible = len(self.next) > 1

    def _extra(self, kind, f):
        if kind == "sunday":
            m = (f.get("meta") or {}).get("read_min") or f.get("read_min")
            return "%d min" % m if m else ""
        return fb.when(f["event_at"], True) if kind == "soon" and f.get("event_at") else ""

    @handle("else_button", "click")
    def else_button_click(self, **event_args):
        self.next_i += 1
        self._draw_next()
        state.focus(self.else_button)

    # ---- the library
    def _filters(self):
        d, f = self.d, self.f
        self.kind_box.selected_value = f.get("kind") or ""
        self.status_box.selected_value = f.get("status") or "kept"
        self.sort_box.selected_value = f.get("sort") or "new"
        self._chips()
        self.tag_chips.items = [{"key": t, "label": "#" + t, "n": n, "on": f.get("tag") == t, "sm": True, "flat": True}
                                for t, n in d["tags"]]
        self.tag_chips.visible = bool(d["tags"])
        self._line()

    def _chips(self):
        self.cat_chips.items = fb.chip_items(fb.cats(), self.f.get("cat"), self.d["counts"], all_label="All", total=self.d["total_kept"], sm=True)

    def _line(self):
        """The line above the cards: what can be done with exactly what is on screen."""
        f = self.f
        n = len([1 for k in ("kind", "tag") if f.get(k)]) + (1 if (f.get("status") or "kept") != "kept" else 0) + (1 if (f.get("sort") or "new") != "new" else 0)
        self.filter_button.text = "Filter (%d)" % n if n else "Filter"
        q, plain = f.get("q"), (f.get("status") or "kept") == "kept" and not f.get("kind")
        pick = ("cat", f["cat"]) if f.get("cat") and not f.get("tag") else ("tag", f["tag"]) if f.get("tag") and not f.get("cat") else None
        can = bool(pick) and plain and not q
        self.near_link.visible = not q and not pick and bool(self.d.get("places"))
        self.decide_link.visible = can and (self.total or 0) > 10
        self.pack_link.visible = can and bool(self.total)
        if can and pick:
            state.set_attr(self.decide_link, "href", router.href("decide", *pick))
            state.set_attr(self.pack_link, "href", router.href("pack", *pick))
        self.unread_part.visible = bool(q) and self.unread > 0
        self.unread_text.text = "The words in %s haven't been read yet, so this search can't see them." % state.plural(self.unread, "older picture")
        self.unread_button.text = "Read %d of them" % min(4, self.unread) if self.unread > 1 else "Read it"

    total = 0

    def _grid(self, faves, total, more, append):
        q = self.f.get("q")
        self.total = total
        self.total_label.text = ("%s for “%s”" % (state.plural(total, "match", "matches"), q)) if q else state.plural(total, "fave")
        cards = [dict(x, _from=self.here, **({"_href": router.href("fave", x["id"], q)} if q and x.get("hits") else {})) for x in faves]
        self.grid.items = (list(self.grid.items or []) + cards) if append else cards
        none = not len(list(self.grid.items or []))
        self.no_match.visible = none
        self.no_match_text.text = "Try fewer words, or keep what you typed." if q else "Try another category, or change the filter."
        self.note_button.visible = none and bool(q)
        self.more_row.visible = bool(more)
        self._line()

    def _refilter(self):
        state.store_set("home.filters", {k: v for k, v in self.f.items() if k != "q"})
        fb._cache["q"] = self.f.get("q")
        self.offset = 0
        asked = self._filters_now()
        r = state.call_quiet("list_faves", asked, 0)
        if r and asked == self._filters_now():  # typing faster than the answers: keep the newest
            self._draw_next()
            self._grid(r["faves"], r["total"], r["more"], False)

    # ---- the field
    def _is_link(self):
        return bool(LINK.match((self.search_box.text or "").strip()))

    @handle("search_box", "change")
    def search_box_change(self, **event_args):
        link = self._is_link()
        self.paste_part.visible = link
        if self._qtimer is not None:
            window.clearTimeout(self._qtimer)
            self._qtimer = None
        if link:
            state.set_attr(self.preview_link, "href", router.href("add", "link", self.search_box.text.strip()))
            return
        self.note_button.text = "Save it as an idea" if re.match(r"^\s*idea\s*:", self.search_box.text or "", re.I) else "Save it as a note"
        self._qtimer = window.setTimeout(self._search_now, 300)

    def _search_now(self):
        self._qtimer = None
        q = (self.search_box.text or "").strip()
        if not self.alive or q == (self.f.get("q") or "") or not self.d.get("count_all"):
            return
        self.f["q"] = q
        self._refilter()

    @handle("search_box", "pressed_enter")
    def search_box_pressed_enter(self, **event_args):
        if self._is_link():
            self.save_button_click()
        elif self.d.get("count_all"):
            self._search_now()
        elif (self.search_box.text or "").strip():
            self.note_button_click()

    @handle("reason_box", "pressed_enter")
    def reason_box_pressed_enter(self, **event_args):
        self.save_button_click()

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        url = (self.search_box.text or "").strip()
        if self._save({"url": url, "title": "", "reason": self.reason_box.text or ""}, self.save_button):
            self.reason_box.text = ""

    @handle("note_button", "click")
    def note_button_click(self, **event_args):
        v = (self.search_box.text or "").strip()
        idea = bool(re.match(r"^idea\s*:", v, re.I))
        text = re.sub(r"^(idea|note)\s*:\s*", "", v, flags=re.I)
        if text:
            self._save({"title": text[:120], "note": text if len(text) > 120 else "", "kind": "idea" if idea else "note"}, self.note_button)

    def _save(self, fields, button):
        if not button.enabled:
            return False
        button.enabled = False
        try:
            r = state.call("save_fave", fields)
        finally:
            button.enabled = True
        if not r:
            return False
        f = r["fave"]
        state.toast(("Saved to your inbox as " if r.get("created") else "You had this already, in ") + fb.cat_label(f["cat"]), "ok")
        self.search_box.text = ""
        self.paste_part.visible = False
        self.f.pop("q", None)
        fb._cache["q"] = None
        self._load()
        return True

    # ---- filters
    @handle("filter_button", "click")
    def filter_button_click(self, **event_args):
        self.filter_part.visible = not self.filter_part.visible
        state.set_control_attr(self.filter_button, "aria-expanded", "true" if self.filter_part.visible else "false")

    @handle("kind_box", "change")
    def kind_box_change(self, **event_args):
        self.f["kind"] = self.kind_box.selected_value or None
        self._refilter()

    @handle("status_box", "change")
    def status_box_change(self, **event_args):
        self.f["status"] = self.status_box.selected_value
        self._refilter()

    @handle("sort_box", "change")
    def sort_box_change(self, **event_args):
        self.f["sort"] = self.sort_box.selected_value
        self._refilter()

    def _cat_picked(self, key, **event_args):
        k = state.focus_key()
        self.f["cat"] = key or None
        self._chips()
        state.refocus(self.cat_chips, k)
        self._refilter()

    def _tag_picked(self, key, **event_args):
        k = state.focus_key()
        self.f["tag"] = None if self.f.get("tag") == key else key
        self.tag_chips.items = [{"key": t, "label": "#" + t, "n": n, "on": self.f.get("tag") == t, "sm": True, "flat": True}
                                for t, n in self.d["tags"]]
        state.refocus(self.tag_chips, k)
        self._refilter()

    @handle("more_button", "click")
    def more_button_click(self, **event_args):
        self.offset += 60
        self.more_button.enabled = False
        try:
            r = state.call_quiet("list_faves", self._filters_now(), self.offset)
        finally:
            self.more_button.enabled = True
        if r:
            self._grid(r["faves"], r["total"], r["more"], True)

    # ---- near me, older pictures, samples
    def near_click(self, event):
        event.preventDefault()
        event.stopPropagation()
        from ...Dialogs.NearMe import NearMe
        alert(NearMe(), buttons=[], role="app-dialog", dismissible=True)

    @handle("unread_button", "click")
    def unread_button_click(self, **event_args):
        """Read a few older pictures on this device, then search again."""
        self.unread_button.enabled = False
        read = 0
        try:
            r = state.call("photos_unread", 4, self.skipped)
            batch = (r or {}).get("photos") or []
            for i, p in enumerate(batch):
                self.unread_button.text = "Reading %d of %d…" % (i + 1, len(batch))
                try:
                    got = fb.from_js(window.FB.readPhoto(p["image"], None))
                except Exception as e:  # one broken picture must not stop the others
                    print("couldn't read a picture: %r" % e)
                    self.skipped += 1
                    continue
                if not self.alive:
                    return
                state.call_quiet("save_photo_ocr", p["id"], got["text"], got["found"], None, None, got["words"])
                read += 1
        finally:
            self.unread_button.enabled = True
        if not read:
            self.unread_text.text = "Those pictures couldn't be opened here. Try again on another connection."
            self.unread_button.visible = False
            return
        self.unread = max(0, self.unread - read)
        self._refilter()
        state.toast(state.plural(read, "picture") + " read, on this device", "ok")

    @handle("samples_button", "click")
    def samples_button_click(self, **event_args):
        r = state.call("load_samples")
        if r:
            state.toast("%d sample faves added. Have a look around!" % r["added"], "ok")
            self._load()
