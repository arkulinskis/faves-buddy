import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import TripTemplate
from ... import fb, router, state


class Trip(TripTemplate):
    """#trip/<token>: a list friends can add to without an account. They pick a place (OpenStreetMap search) or paste a
    link, say why in one line, and give a first name. The owner says yes first, unless they switched that off. A random
    key kept in this browser (FB.guestKey) lets a guest see and take back their own additions.
    Server: Trips.trip, trip_add, trip_take_back, trip_places."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.token = args[0] if args else ""
        self.kind = "place"
        self.picked = None
        self.found = []
        self.L: dict = {}
        self._map_open = False
        self._shown = False
        state.heading(self.name, 1)
        for box, label, size in ((self.place_box, "Name of the place", 80), (self.link_box, "Link", 1000), (self.title_box, "What is it?", 120),
                                 (self.note_box, "Why?", 200), (self.name_box, "Your first name", 20)):
            state.set_control_attr(box, "aria-label", label)
            state.set_control_attr(box, "maxlength", str(size))
        state.set_control_attr(self.name_box, "autocomplete", "given-name")
        self.places.add_event_handler("x-chip", self._place_pick)
        self.mine.add_event_handler("x-trip", self._take_back)
        self.guest = window.FB.guestKey()
        self.name_box.text = state.store_get("trip.name", "") or ""
        self.error.visible = self.place_note.visible = False
        self._kind()
        r = anvil.server.call("trip", self.token, self.guest)
        ok = bool(r.get("ok"))
        self.found_part.visible, self.missing.visible = ok, not ok
        if not ok:
            self.missing_text.text = r.get("error") or "Ask whoever sent it for a new one."
            return
        fb.set_cats(r.get("cats"))
        self._draw(r)

    def leave(self):
        self.map.destroy()

    def _draw(self, r):
        L = self.L = r["list"]
        router.set_title(L["name"])
        self.dom_nodes["em"].textContent = L.get("emoji") or "⭐"
        self.em.style["background"] = "color-mix(in srgb,%s 20%%,var(--c-bg))" % (L.get("color") or "#5b5bf0")
        self.name.text = L["name"]
        self.by.text = "%s asks: what should be on it?" % (L.get("owner") or "A friend")
        self.desc.text = L.get("description") or ""
        self.desc.visible = bool(L.get("description"))
        self.own_part.visible = bool(L.get("own"))
        if L.get("own"):
            state.set_attr(self.own_link, "href", router.href("list", L["list_id"]))
        self.dom_nodes["terms"].textContent = ("No account needed. %s Everyone with this link sees your first name and what you add." % (
            "%s says yes before it goes on the list." % (L.get("owner") or "The owner") if L.get("approve") else "It goes on the list right away."))
        self.mine.items = [dict(t, _guest=True) for t in L.get("mine") or []]
        self.mine_part.visible = bool(L.get("mine"))
        items = L["items"]
        self.counts.text = state.plural(len(items), "thing")
        self.grid.items = [dict(f, reason=f.get("trip_note"), _nostage=True, _href="", _actions=["open", "go"]) for f in items]
        self.none.visible = not items
        self.spots = [f for f in items if f.get("lat") is not None]
        self.map.visible = bool(self.spots)
        self._pins()

    spots: list = []

    @handle("", "show")
    def form_show(self, **event_args):
        self._shown = True
        self._pins()

    def _pins(self):
        if not self._shown or not self.spots:
            return
        if not self._map_open:
            self._map_open = True
            self.map.open(center=self.spots[0], zoom=13, cooperative=True)
        self.map.pins(self.spots, "go")
        self.map.fit(self.spots, 40)

    # ---- adding
    def _kind(self):
        for k, b in (("place", self.k_place), ("link", self.k_link)):
            b.classes["on"] = k == self.kind
            state.set_attr(b, "aria-pressed", "true" if k == self.kind else "false")
        self.place_part.visible, self.link_part.visible = self.kind == "place", self.kind == "link"

    def kind_click(self, event):
        self.kind = event.currentTarget.getAttribute("data-k")
        self._kind()

    @handle("place_box", "pressed_enter")
    def place_box_pressed_enter(self, **event_args):
        self.find_button_click()

    @handle("find_button", "click")
    def find_button_click(self, **event_args):
        q = (self.place_box.text or "").strip()
        if len(q) < 3:
            self._say("Type at least three letters of its name.")
            return
        self.find_button.enabled = False
        try:
            r = anvil.server.call("trip_places", self.token, q)
        finally:
            self.find_button.enabled = True
        if not r.get("ok"):
            self._say(r.get("error"))
            return
        self._say("")
        self.found, self.picked = r["places"], None
        self._chips()
        self.place_note.visible = not self.found
        self.place_note.text = "Nothing found. Add the town, or paste a link to it instead."

    def _chips(self):
        self.places.items = [{"key": str(i), "label": p["title"], "n": p.get("address") or "", "icon": "pin", "on": i == self.picked} for i, p in enumerate(self.found)]

    def _place_pick(self, key, **event_args):
        self.picked = int(key)
        k = state.focus_key()
        self._chips()
        state.refocus(self.places, k)

    def _say(self, text):
        self.error.text = text or ""
        self.error.visible = bool(text)

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        if self.kind == "place":
            if self.picked is None:
                self._say("Find the place and pick it from the results." if not self.found else "Pick one of the places above.")
                return
            p = self.found[self.picked]
            item = {"title": p["title"], "address": p.get("address"), "lat": p["lat"], "lng": p["lng"]}
        else:
            item = {"url": (self.link_box.text or "").strip(), "title": (self.title_box.text or "").strip()}
        item["note"] = self.note_box.text or ""
        self.add_button.enabled = False
        try:
            r = anvil.server.call("trip_add", self.token, self.guest, self.name_box.text or "", item)
        finally:
            self.add_button.enabled = True
        if not r.get("ok"):
            self._say(r.get("error"))
            return
        self._say("")
        state.store_set("trip.name", (self.name_box.text or "").strip())
        for b in (self.place_box, self.link_box, self.title_box, self.note_box):
            b.text = ""
        self.found, self.picked = [], None
        self._chips()
        self._draw(r)
        state.toast("Thank you! It waits for a yes." if r.get("waits") else "Added. Thank you!", "ok")

    def _take_back(self, id, answer, **event_args):
        r = anvil.server.call("trip_take_back", self.token, self.guest, id)
        if r.get("ok"):
            self._draw(r)
            state.toast("Taken back", "ok")
        else:
            state.toast(r.get("error"), "error")
