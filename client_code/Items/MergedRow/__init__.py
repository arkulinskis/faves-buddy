from anvil import *

from ._anvil_designer import MergedRowTemplate
from ... import state


class MergedRow(MergedRowTemplate):
    """A merge that can be undone. item = {id, title, n, when}. Raises x-undo(id)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        m = self.item
        self.dom_nodes["t"].textContent = m["title"] or "Untitled"
        self.dom_nodes["s"].textContent = "%s merged into it, %s" % (state.plural(m["n"], "copy", "copies"), state.ago(m["when"]))

    @handle("undo_button", "click")
    def undo_button_click(self, **event_args):
        self.undo_button.enabled = False
        self.parent.raise_event("x-undo", id=self.item["id"])
