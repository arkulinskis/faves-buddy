import anvil.js
from anvil import *
from anvil.js import window

from ._anvil_designer import DecideTemplate
from ... import fb, router, state

TEN = 10


class Decide(DecideTemplate):
    """#decide, #decide/cat/<id>, #decide/list/<id>, #decide/tag/<t>: choose ten from a big pile, two at a time.
    The one you tap goes to the back of the queue, the other is archived at once (decide_drop), so stopping half way loses
    nothing. Keep both / Neither / Undo (decide_undo puts them back as they were). Ends when ten remain: make them a list,
    or bring the others back. Server: Revisit.decide_pool, decide_drop, decide_undo; Lists.save_list."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.queue: list = []
        self.history: list = []   # (queue before, {id: status before})
        self.name = ""
        self.start = 0
        self.busy = False
        state.heading(self.title, 1)
        state.heading(self.done_title, 2)
        state.live(self.left_label)
        state.set_control_attr(self.list_box, "aria-label", "Name of the list")
        self.piles.add_event_handler("x-chip", self._pile)
        self._off_keys = window.FB.onKeys(anvil.js.report_exceptions(self._key))
        fb.boot()
        self.source = {args[0]: args[1]} if len(args) > 1 and args[0] in ("cat", "list", "tag", "all") else None
        self._load()

    def leave(self):
        self._off_keys()

    def _load(self):
        d = state.call("decide_pool", self.source or {})
        if d is None:
            router.go("home")
            return
        self.d = d
        self.queue = list(d["items"]) if self.source else []
        self.name, self.start, self.history = d["name"], len(self.queue), []
        self._draw()

    def _pile(self, key, **event_args):
        kind, value = key.split(":", 1)
        router.go("decide", kind, value)

    def _draw(self):
        n = len(self.queue)
        deck, done = n > TEN, bool(self.history) and n <= TEN
        self.deck_part.visible, self.done_part.visible, self.start_part.visible = deck, done, not deck and not done
        if deck:
            self.left_label.text = "%d left in %s, %d to go" % (n, self.name, n - TEN)
            self.dom_nodes["bar"].style.width = "%d%%" % int(round((self.start - n) * 100.0 / max(1, self.start - TEN)))
            for f, cover, t, s, w, btn in ((self.queue[0], self.cover_a, "t_a", "s_a", "w_a", self.pick_a), (self.queue[1], self.cover_b, "t_b", "s_b", "w_b", self.pick_b)):
                cover.fave = f
                self.dom_nodes[t].textContent = f.get("title") or "Untitled"
                self.dom_nodes[s].textContent = "%s · saved %s" % (f.get("domain") or f.get("address") or fb.cat_label(f.get("cat")), state.ago(f.get("created")))
                self.dom_nodes[w].textContent = f.get("reason") or (f.get("desc") or "")[:140]
                state.set_attr(btn, "aria-label", "Keep " + (f.get("title") or "this one"))
            self.neither_button.enabled = n >= TEN + 2
            self.undo_button.enabled = bool(self.history)
        elif done:
            dropped = self._dropped()
            self.done_title.text = "Your ten from %s" % self.name if n == TEN else "%s left in %s" % (state.plural(n, "thing"), self.name)
            self.done_text.text = "%s archived. Nothing was deleted: they are under Archived whenever you want them." % state.plural(len(dropped), "other")
            self.list_box.text = "Top ten: " + self.name
            self.ten.items = [dict(f) for f in self.queue]
        else:
            piles = self.d["piles"]
            items = [{"key": "list:" + x["id"], "label": "%s %s" % (x["emoji"] or "⭐", x["name"]), "n": x["n"]} for x in piles["lists"]]
            items += [{"key": "cat:" + k, "label": fb.cat_label(k), "n": v} for k, v in piles["cats"]]
            items += [{"key": "tag:" + k, "label": "#" + k, "n": v} for k, v in piles["tags"]]
            if not self.source and TEN < self.d["total"] <= 300:
                items.append({"key": "all:faves", "label": "Everything", "n": self.d["total"]})
            self.piles.items = items
            few = "There are only %s in %s: nothing to decide there. " % (state.plural(n, "thing"), self.name) if self.source else ""
            self.start_text.text = few + ("Which pile?" if items else "This is for piles of more than ten things. None of yours is that big yet.")

    def _dropped(self):
        was = {}
        for _, w in self.history:
            was.update(w)
        return was

    def _turn(self, queue, drop):
        if self.busy or len(self.queue) <= TEN:
            return
        self.busy = True
        try:
            was = {}
            if drop:
                r = state.call("decide_drop", [f["id"] for f in drop])
                if r is None:
                    return
                was = r["was"]
            self.history.append((self.queue, was))
            self.queue = queue
            self._draw()
            if len(self.queue) <= TEN:
                window.FB.confetti()
        finally:
            self.busy = False

    def pick_click(self, event):
        self._pick(int(event.currentTarget.getAttribute("data-side")))

    def _pick(self, side):
        a, b, rest = self.queue[0], self.queue[1], self.queue[2:]
        keep, drop = (a, b) if side == 0 else (b, a)
        self._turn(rest + [keep], [drop])

    @handle("both_button", "click")
    def both_button_click(self, **event_args):
        self._turn(self.queue[2:] + self.queue[:2], [])

    @handle("neither_button", "click")
    def neither_button_click(self, **event_args):
        if len(self.queue) >= TEN + 2:
            self._turn(self.queue[2:], self.queue[:2])

    @handle("undo_button", "click")
    def undo_button_click(self, **event_args):
        if self.busy or not self.history:
            return
        queue, was = self.history[-1]
        if was and state.call("decide_undo", was) is None:
            return
        self.history.pop()
        self.queue = queue
        self._draw()

    @handle("back_button", "click")
    def back_button_click(self, **event_args):
        r = state.call("decide_undo", self._dropped())
        if r is not None:
            state.toast("%s back where they were" % state.plural(r["back"], "thing"), "ok")
            router.go("home")

    @handle("list_button", "click")
    def list_button_click(self, **event_args):
        r = state.call("save_list", None, {"name": self.list_box.text or "Top ten", "faves": [f["id"] for f in self.queue]})
        if r:
            state.toast("List made", "ok")
            router.go("list", r["list"]["id"])

    def _key(self, key, ctrl):
        if not self.deck_part.visible:
            return False
        if key in ("arrowleft", "arrowright"):
            self._pick(0 if key == "arrowleft" else 1)
        elif key == "b":
            self.both_button_click()
        elif key == "n":
            self.neither_button_click()
        elif key == "z":
            self.undo_button_click()
        else:
            return False
        return True
