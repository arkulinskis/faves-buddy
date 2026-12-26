from anvil import *

from ._anvil_designer import TripRowTemplate
from ... import state


class TripRow(TripRowTemplate):
    """Something a friend added through a trip link. For the owner: See it, No, Yes. For the friend (_guest): Take back.
    Raises x-trip(id, answer) with "yes", "no" or "back"."""

    def __init__(self, **properties):
        super().__init__(**properties)
        t = self.item
        guest = bool(t.get("_guest"))
        self.dom_nodes["t"].textContent = t["title"]
        where = t.get("address") or (t.get("url") or "").split("://", 1)[-1][:60]
        self.dom_nodes["s"].textContent = " · ".join(x for x in (
            ("Waiting for a yes" if t["status"] == "waiting" else "On the list") if guest else "from " + t["name"], where, state.ago(t["created"])) if x)
        self.note.visible = bool(t.get("note"))
        self.dom_nodes["n"].textContent = t.get("note") or ""
        url = t.get("url") or ("https://www.openstreetmap.org/?mlat=%s&mlon=%s#map=17/%s/%s" % (t["lat"], t["lng"], t["lat"], t["lng"]) if t.get("lat") is not None else "")
        self.see.visible = bool(url) and not guest
        if url:
            state.set_attr(self.see, "href", url)
        self.yes_button.visible = self.no_button.visible = not guest
        self.back_button.visible = guest

    def _say(self, answer, button):
        button.enabled = False
        self.parent.raise_event("x-trip", id=self.item["id"], answer=answer)

    @handle("yes_button", "click")
    def yes_button_click(self, **event_args):
        self._say("yes", self.yes_button)

    @handle("no_button", "click")
    def no_button_click(self, **event_args):
        self._say("no", self.no_button)

    @handle("back_button", "click")
    def back_button_click(self, **event_args):
        self._say("back", self.back_button)
