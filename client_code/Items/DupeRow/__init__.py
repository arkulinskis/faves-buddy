from anvil import *

from ._anvil_designer import DupeRowTemplate
from ... import fb, state


class DupeRow(DupeRowTemplate):
    """One page saved under several addresses: a tick box, its title and every address. item = a group of Dupes.duplicates
    + on. Raises x-tick()."""

    def __init__(self, **properties):
        super().__init__(**properties)
        g = self.item
        self.box.checked = bool(g.get("on"))
        state.set_control_attr(self.box, "aria-label", "Merge " + (g["keep"]["title"] or "this page"))
        self.dom_nodes["t"].textContent = "%s (saved %d times)" % (g["keep"]["title"] or "Untitled", 1 + len(g["rest"]))
        self.dom_nodes["urls"].textContent = "\n".join(fb.short_url(x["url"]) for x in [g["keep"]] + g["rest"])
        self.unsure.visible = bool(g.get("unsure"))

    @handle("box", "change")
    def box_change(self, **event_args):
        self.item["on"] = bool(self.box.checked)
        self.parent.raise_event("x-tick")
