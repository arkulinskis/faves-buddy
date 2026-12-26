import json

from anvil import *
from anvil.js import window

from ._anvil_designer import SourceRowTemplate
from ... import state

WORDS = {"author": "author", "published": "date", "site": "website name", "title": "title"}


class SourceRow(SourceRowTemplate):
    """One source of a research pack: the formatted entry, what is missing, the person's note, and Correct (author, date,
    website). item = Cite.source_of + entry. Raises x-fix(id, fields)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        s = self.item
        window.FB.entryHtml(self.dom_nodes["entry"], json.dumps(s["entry"]))
        self.miss.visible = bool(s["missing"])
        self.dom_nodes["miss_text"].textContent = "Missing: " + ", ".join(WORDS[k] for k in s["missing"])
        self.gone_mark.visible = bool(s["gone"])
        self.note.visible = bool(s["note"])
        self.dom_nodes["note_text"].textContent = "Your note: " + s["note"]
        self.edit_button.visible = bool(s["mine"])
        self.edit_part.visible = False
        state.set_control_attr(self.edit_button, "aria-expanded", "false")
        state.set_control_attr(self.edit_button, "aria-label", "Correct " + (s["title"] or "this source"))
        self.author_box.text, self.date_box.text, self.site_box.text = s["author"], s["published"], s["site"]
        self.org_box.checked = bool(s["org"])

    @handle("edit_button", "click")
    def edit_button_click(self, **event_args):
        self.edit_part.visible = not self.edit_part.visible
        state.set_control_attr(self.edit_button, "aria-expanded", "true" if self.edit_part.visible else "false")
        if self.edit_part.visible:
            self.author_box.focus()

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self.parent.raise_event("x-fix", id=self.item["id"], fields={"author": self.author_box.text or "", "author_org": bool(self.org_box.checked),
                                                                      "published": self.date_box.text or "", "site_name": self.site_box.text or ""})
