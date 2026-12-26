from anvil import *
from anvil.js import window

from ._anvil_designer import LandingTemplate
from ... import fb, lifetime, state

# The short pitch and the step-by-step how-to (APP_MAKER/youtube/watch_both.py), the two frames in the Watch section.
YT_VIDEO = "lldKctiGgiI"
YT_HOWTO = "7xqD6UWpZHo"


class Landing(LandingTemplate):
    """What visitors see first (also #landing = "About" for members): the promise beside a messy desk in 3D (FB.desk) that tidies itself, the video,
    how it works, features, a peek at the public demo lists (featured_lists) and the FAQ."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me()
        self.cta_guest.visible, self.cta_member.visible = not me, bool(me)
        self.band_guest.visible, self.band_member.visible = not me, bool(me)
        window.FB.desk(self.dom_nodes["desk"])
        d = state.call_quiet("featured_lists") or {}
        fb.set_cats(d.get("cats"))
        lists = d.get("lists") or []
        self.peek.visible = bool(lists)
        self.peek_panel.items = lists
        s = lifetime.status()
        self.price.visible = bool(s.get("gate"))   # said only where it can really be bought
        self.dom_nodes["price_text"].textContent = "$%s" % (s.get("price") or 19)

    def play_click(self, event):
        """Swap the pitch video's cover for YouTube's privacy-enhanced player only when it's pressed."""
        self._play("yt_frame", YT_VIDEO, "Faves Buddy video")

    def play_howto_click(self, event):
        """Swap the how-to video's cover for YouTube's privacy-enhanced player only when it's pressed."""
        self._play("yt_frame_howto", YT_HOWTO, "Faves Buddy how-to video")

    def _play(self, node, vid, title):
        frame = self.dom_nodes[node]
        f = window.document.createElement("iframe")
        for k, v in (("src", "https://www.youtube-nocookie.com/embed/" + vid + "?autoplay=1&rel=0&playsinline=1"),
                     ("title", title), ("allow", "autoplay; encrypted-media; picture-in-picture; fullscreen"),
                     ("allowfullscreen", ""), ("referrerpolicy", "strict-origin-when-cross-origin")):
            f.setAttribute(k, v)
        frame.innerHTML = ""
        frame.appendChild(f)
