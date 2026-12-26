from anvil import *

from ._anvil_designer import SnoozeTemplate
from ... import fb, state


class Snooze(SnoozeTemplate):
    """Tonight / This weekend / Next week / In a month (snoozed in the inbox), On a Sunday (offered on Home as a Sunday
    read) and, for a place, When I'm near it (first in "What's near me?"). Closes with the server's reply, or None."""

    def __init__(self, fave_id, fave=None, **properties):
        super().__init__(**properties)
        self.fave_id = fave_id
        self.fave = fave or {}
        items = [{"label": c[0], "iso": c[1], "date": c[2]} for c in fb.snooze_choices()]
        if self.fave.get("url"):
            items.append({"label": "On a Sunday", "back": "sunday", "date": "Sunday reads"})
        if self.fave.get("lat") is not None:
            items.append({"label": "When I'm near it", "back": "near", "date": "What's near me?"})
        self.choices.items = items
        self.choices.add_event_handler("x-pick", self._pick)

    def _pick(self, choice, **event_args):
        if choice.get("back"):
            if self.fave.get("status") != "kept" and state.call("triage", self.fave_id, "keep") is None:
                return
            r = state.call("update_fave", self.fave_id, {"back": choice["back"]})
            if r is not None:
                state.toast("Kept. Home will offer it on a Sunday." if choice["back"] == "sunday" else "Kept. It comes first in What's near me?", "ok")
                self.raise_event("x-close-alert", value=r)
            return
        r = state.call("triage", self.fave_id, "snooze", None, choice["iso"])
        if r is not None:
            state.toast("Snoozed until " + choice["date"], "ok")
            self.raise_event("x-close-alert", value=r)

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
