"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "Faves Buddy"
FREE = [
    "Everything you use today: saving, sorting, search in pictures, lists, the map and the extension",
    "Closing all your tabs and bringing them back, dead link rescue, merging duplicates",
    "Full export with your pictures, always",
    "Research packs of up to 10 sources",
    "One trip link open to friends at a time",
]
PAID = [
    "Research packs of any size, up to 300 sources: APA, MLA, plain, Word, BibTeX and RIS",
    "As many trip links open to friends as you like",
]
PRICE = 19
CAPS = {}
FREE_CAPS = {}
