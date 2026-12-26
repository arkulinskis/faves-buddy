from anvil import *

from ._anvil_designer import TabsTemplate
from ... import fb, state


class Tabs(TabsTemplate):
    """#tabs, #tabs/<id> (that set only, opened): groups of tabs saved together (the extension, or an
    import). Server: tabsets, rename_tabset, keep_tabset, delete_tabset."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.sets.add_event_handler("x-reload", self._load)
        self.only = args[0] if args else None
        self._load()

    def _load(self, **event_args):
        fb.boot()
        r = state.call("tabsets") or {"tabsets": []}
        sets = r["tabsets"]
        if self.only and any(s["id"] == self.only for s in sets):
            sets = [dict(s, _open=True) for s in sets if s["id"] == self.only] + [s for s in sets if s["id"] != self.only]
        self.sets.items = sets
        self.empty.visible = not sets
