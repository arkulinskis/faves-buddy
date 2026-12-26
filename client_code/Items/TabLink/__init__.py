from anvil import *
from anvil.js import window

from ._anvil_designer import TabLinkTemplate
from ... import fb, router, state


class TabLink(TabLinkTemplate):
    """A tab inside a tab set: emoji of its category, title, website."""

    def __init__(self, **properties):
        super().__init__(**properties)
        f = self.item
        state.set_attr(self.a, "href", router.href("fave", f["id"]))
        self.dom_nodes["em"].textContent = fb.cat(f.get("cat"))["emoji"]
        self.dom_nodes["t"].textContent = f.get("title") or ""
        d = f.get("domain") or ""
        if f.get("_last"):
            d = state.ago(window.FB.isoOf(f["_last"])) + " · " + d
        self.dom_nodes["d"].textContent = d
