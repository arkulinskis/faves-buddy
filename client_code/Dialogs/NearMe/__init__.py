import json

import anvil.js
from anvil import *
from anvil.js import window

from ._anvil_designer import NearMeTemplate
from ... import fb, router, state

FAR = [(0.5, "500 m"), (1.5, "1.5 km"), (5, "5 km"), (25, "25 km")]


class NearMe(NearMeTemplate):
    """Saved places around the person, after a tap. near_places() sends their own places to the device and FB.nearby
    compares them with the position there: the position is never sent. Places marked "when I'm near it" come first."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.km = 1.5
        self.here = None
        self.places = []
        self.far.add_event_handler("x-chip", self._far)
        self.where.text = "Asking your browser where you are…"
        self._chips()
        self.none.visible = False
        self.add_event_handler("show", self._shown)

    def _shown(self, **event_args):
        anvil.js.get_dom_node(self).addEventListener("click", anvil.js.report_exceptions(self._clicked))
        window.setTimeout(self._find, 0)

    def _clicked(self, event):
        if event.target.closest("a.mp-row"):  # the row opens the fave: the dialog must not stay on top of it
            self.raise_event("x-close-alert", value=None)

    def _chips(self):
        self.far.items = [{"key": str(k), "label": label, "on": k == self.km, "sm": True} for k, label in FAR]

    def _find(self):
        self.here = fb.geo(True)
        if not self.here:
            self.where.text = "Your browser didn't share a position. Allow it for this site, or set a home spot in Tools."
            return
        self.where.text = "Your browser didn't share a position, so this is around your home spot." if self.here.get("home") else "Around where you are now."
        r = state.call_quiet("near_places") or {}
        self.places = r.get("places") or []
        self._draw()

    def _draw(self):
        near = fb.from_js(window.FB.nearby(json.dumps(self.places), json.dumps(self.here), self.km)) or []
        self.rows.items = [dict(p, _from=self.here, _extra="You asked for this one" if p.get("back") == "near" else "") for p in near]
        self.none.visible = not near
        self.none.text = "None of your %s within %s." % (state.plural(len(self.places), "saved place") + (" is" if len(self.places) == 1 else " are"),
                                                       dict((k, v) for k, v in FAR)[self.km]) if self.places else "You haven't saved any places yet."

    def _far(self, key, **event_args):
        self.km = next(k for k, _ in FAR if str(k) == key)
        k = state.focus_key()
        self._chips()
        state.refocus(self.far, k)
        if self.here:
            self._draw()

    def map_click(self, event):
        event.preventDefault()
        self.raise_event("x-close-alert", value=None)
        router.go("map")

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
