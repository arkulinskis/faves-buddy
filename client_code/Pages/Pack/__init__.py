import json

from anvil import *
from anvil.js import window

from ._anvil_designer import PackTemplate
from ... import fb, lifetime, router, state

HEAD = {"apa": "References", "mla": "Works Cited", "plain": "Sources"}
CHECK = {"apa": "APA wants titles in sentence case (only the first word and names with a capital): the titles here are as the pages wrote them.",
         "mla": "MLA wants the main words of a title with a capital: the titles here are as the pages wrote them.",
         "plain": "Names and dates are what the pages say about themselves, and pages can be wrong."}
GUIDE = {"apa": "https://owl.purdue.edu/owl/research_and_citation/apa_style/apa_formatting_and_style_guide/reference_list_electronic_sources.html",
         "mla": "https://owl.purdue.edu/owl/research_and_citation/mla_style/mla_formatting_and_style_guide/mla_works_cited_electronic_sources.html"}


class Pack(PackTemplate):
    """#pack, #pack/cat/<id>, #pack/list/<id>, #pack/tag/<t>: the pages saved on one topic as a source list in APA 7, MLA 9
    or plain, from titles, the author and date each page declares, and the person's own corrections. Missing parts are
    marked. Copy (with italics), Word, print, BibTeX, RIS. Server: Cite.pack_topics, research_pack, pack_look_up;
    update_fave for corrections. Ten sources are free, longer packs are lifetime access."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        self.style = state.store_get("pack.style", "apa")
        self.style = self.style if self.style in HEAD else "apa"
        self.source = {args[0]: args[1]} if len(args) > 1 and args[0] in ("cat", "list", "tag") else None
        self.d: dict = {}
        self.rows.add_event_handler("x-fix", self._fix)
        fb.boot()
        t = state.call("pack_topics") or {"cats": [], "tags": [], "lists": []}
        items = [("%s %s (%d)" % (fb.cat(k)["emoji"], fb.cat(k)["name"], n), "cat:" + k) for k, n in t["cats"]]
        items += [("List: " + x["name"], "list:" + x["id"]) for x in t["lists"]] + [("#%s (%d)" % (k, n), "tag:" + k) for k, n in t["tags"]]
        now = "%s:%s" % list(self.source.items())[0] if self.source else (items[0][1] if items else None)
        if now and now not in [v for _, v in items]:
            items.insert(0, (now.split(":", 1)[1], now))
        self.source_box.items = items
        self.source_box.visible = bool(items)
        self.source_box.selected_value = now
        state.set_control_attr(self.source_box, "aria-label", "Sources about")   # after the items: they draw a new <select>
        if now:
            k, v = now.split(":", 1)
            self.source = {k: v}
        self._load()

    def _load(self):
        for s, b in (("apa", self.b_apa), ("mla", self.b_mla), ("plain", self.b_plain)):
            b.classes["on"] = s == self.style
            state.set_attr(b, "aria-pressed", "true" if s == self.style else "false")
        d: dict = state.call("research_pack", self.source, self.style) if self.source else {"sources": []}
        if d is None:
            return
        self.d = d
        rows = d["sources"]
        self.pack_part.visible, self.empty.visible = bool(rows), not rows
        self.empty_text.text = "Save a few articles or videos on your topic, or pick another one above."
        if not rows:
            return
        self.title.text = "Source list: " + d["name"]
        self.dom_nodes["pack_h"].textContent = HEAD[self.style]
        self.rows.items = rows
        miss = [s for s in rows if s["missing"]]
        todo = [s for s in miss if s["mine"] and not s["looked"]]
        self.miss_part.visible = bool(miss)
        self.miss_text.text = "%s no author, date or website name. %s" % (
            "1 source has" if len(miss) == 1 else "%d sources have" % len(miss),
            "Faves Buddy can read the pages once more and look." if todo else "The pages don't say. If you find it, type it in with Correct.")
        self.look_button.visible = bool(todo)
        self.locked_part.visible = bool(d.get("locked") or d.get("over"))
        self.locked_button.visible = bool(d.get("locked"))
        self.locked_text.text = ("%d of %d sources are shown. Up to %d is free; longer lists are part of lifetime access, paid once." % (len(rows), d["total"], d["free"])
                                 if d.get("locked") else "The first %d of %d sources are shown." % (len(rows), d["total"]))
        self.dom_nodes["check_text"].textContent = CHECK[self.style] + (" Pages without a date show the day you read them." if self.style == "apa" else "")
        self.guide_link.visible = self.style in GUIDE
        if self.style in GUIDE:
            state.set_attr(self.guide_link, "href", GUIDE[self.style])

    @handle("source_box", "change")
    def source_box_change(self, **event_args):
        k, v = self.source_box.selected_value.split(":", 1)
        self.source = {k: v}
        router.replace("pack", k, v)
        self._load()

    def style_click(self, event):
        self.style = event.currentTarget.getAttribute("data-style")
        state.store_set("pack.style", self.style)
        self._load()

    def _fix(self, id, fields, **event_args):
        if state.call("update_fave", id, fields) is not None:
            state.toast("Corrected", "ok")
            self._load()

    @handle("look_button", "click")
    def look_button_click(self, **event_args):
        todo = [s["id"] for s in self.d["sources"] if s["missing"] and s["mine"] and not s["looked"]]
        found, total = 0, len(todo)
        self.look_button.enabled = False
        try:
            while todo:
                self.miss_text.text = "Reading %d of %d pages…" % (total - len(todo) + 1, total)
                r = state.call("pack_look_up", todo[:4])
                if r is None:
                    break
                found += r["found"]
                todo = todo[4:]
        finally:
            self.look_button.enabled = True
        state.toast("Found %s" % state.plural(found, "missing detail") if found else "The pages don't say.", "ok" if found else None)
        self._load()

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        if window.FB.packCopy(json.dumps(self.d)):
            state.toast("Copied, with italics", "ok")
        else:
            state.toast("Couldn't copy. Use Word or Print instead.", "error")

    def _file(self, kind, button):
        button.enabled = False
        try:
            d = state.call("research_pack", self.source, self.style, True) if kind != "docx" else self.d
        finally:
            button.enabled = True
        if d:
            window.FB.packFile(kind, json.dumps(d))
            state.toast("Downloaded", "ok")

    @handle("docx_button", "click")
    def docx_button_click(self, **event_args):
        self._file("docx", self.docx_button)

    @handle("bib_button", "click")
    def bib_button_click(self, **event_args):
        self._file("bib", self.bib_button)

    @handle("ris_button", "click")
    def ris_button_click(self, **event_args):
        self._file("ris", self.ris_button)

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        window.FB.packPrint(json.dumps(self.d))

    @handle("locked_button", "click")
    def locked_button_click(self, **event_args):
        if lifetime.gate("Longer source lists"):
            self._load()
