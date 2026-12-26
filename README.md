# Faves Buddy

A personal collection for everything you mean to come back to: open browser tabs (one or a whole window), Google Maps
pins, screenshots and photos, notes and ideas. Each thing is sorted into a category **without AI** (rules + a small
learner that picks up how you file things), places go on a map with "open now", Discover finds more of what you love in
open data, Top faves shows what people save most around you, and lists or single faves can be shared with a link or with
people. A Chrome extension saves straight into it. Built on [Anvil](https://anvil.works) as native Anvil Forms (Python
Forms with HTML templates; the map, picture reading and AI stay as JavaScript engines in `theme/assets`).

- **App repo:** github.com/arkulinskis/faves-buddy (branch `master`). Anvil pulls `master`.
- **Live:** https://favesbuddy.arkvital.com

## What it does

**For visitors:** a landing page (promise, how it works, features, FAQ) that links to two public demo lists
("Peek at a shared list"); any shared list or shared fave opens without an account (`#s/<token>`, `#f/<token>`); a shared
fave can be saved after a quick sign-up (it is saved for them when they come back); **Get the app** (`#app`): how to install
it on Android, iPhone/iPad and a computer (it installs from the browser, no store needed); sign-up with email and password
or Google; Submit feedback (Prepsto); Privacy & Terms.

**For members:**
- **Faves (library, `#home`):** one field that searches as you type (titles, notes, reasons, tags, the words inside pictures;
  the matching words are marked on the picture) and that saves a pasted link with one line on why; plain text can be kept
  as a note ("idea:" = idea). Under it ONE card with the next thing to do (inbox, a Sunday read, an event coming up, an old
  fave; "Something else" shows the next). Then every kept fave with category chips and a Filter (kind, status, sort, tags),
  "What's near me?" (position used on the device, after a tap) and, when it applies, "read older pictures" in small batches.
- **Inbox (`#inbox`):** every new fave, already sorted: suggested category, confidence bar, the reasons ("schema.org:
  Recipe", "site: youtube.com", "OpenStreetMap: amenity=cafe", "you filed X under Y before"), tags. Keep (one tap),
  Change (pick a category: teaches the sorter), More (lists, snooze incl. "On a Sunday" and "When I'm near it", archive, delete, open).
  "Keep the N sure ones" in bulk. Keyboard: J/K, Enter, A, S, Delete. Tabs saved in bulk are read a few at a time in
  the background (progress bar). Inbox zero = confetti.
- **Map (`#map`, `#map/find/<text>`, `#map/list/<id>`):** MapLibre + OpenFreeMap (light/dark follow the theme). Every
  fave with a location, nearest first, with distance and open/closed (from OSM opening_hours). Near me, radius chips,
  category and list filters, Open now. Search a place by name (Photon) and save it from its popup. "Suggest nearby"
  runs your top Discover search around the map centre (dashed pins, save in one tap).
- **Top faves around you (home row, `#discover/top`, the map's "Top faves" button):** places saved by at least two
  different people near you (`Social.top_faves`), most saved first, counted anonymously (never who, never notes or
  pictures; samples don't count; anyone can opt out in Tools → Home spot & privacy). Save one in a tap.
- **Discover (`#discover/places|top|events|ideas`):** on-demand searches built from your taste (server `taste()`), around
  one of your areas ("near Café Lumière"), your home spot or you, within 1–15 km. Each card shows its exact filter:
  - *Places like yours:* OpenStreetMap via Overpass (`amenity=cafe + cuisine=… + outdoor_seating=yes`; both public servers
    asked at once) and the map tiles' own points of interest in parallel (a hidden map kept for the visit): the first
    answer shows in about a second, OpenStreetMap's richer list replaces it when it arrives, and a search is cached for 15 minutes
    (`FB.data.findPlaces` in fb-map.js). Already-saved places are hidden; results rank by your preferred
    tags, completeness (hours, website, Wikipedia) and distance.
  - *Events:* Wikidata festivals near you (no key); Ticketmaster Discovery events with your own free key.
  - *Ideas & reads:* Wikipedia "more like this" for your favourite reads/videos; Wikipedia articles around a spot.
- **A fave (`#fave/<id>`):** **Share** (a link to just this fave: copy, phone share sheet, email, text, turn off), picture, inline-editable title, open link / directions / OpenStreetMap, place facts (hours,
  open now, website, phone, cuisine, accessibility), event date, recipe time, reading time; status (worded per kind:
  Want to go / Been there, or To read / Done…) + 1–5 stars; category picker with reasons ("Let Faves Buddy sort it
  again"); tags; lists; note (saves on blur); mini map (click to move the pin) + "More like this nearby"; "Where is it?"
  search for place-like faves without a pin; for pictures: *read the text* (on-device OCR), what was found in it
  (links, dates, times, phones, addresses → map search, handles, prices), *Describe with AI* (own key); archive,
  remind me later, delete. Members of a shared list can open its faves and "Save to my faves".
- **Save something (`#add/link|place|photo|note`, `#add/link/<url>`):** link preview (server reads the page: title,
  picture, schema.org, Maps link → place + OSM match) with the suggested category + reasons, lists, note → Save (kept)
  or "Save to inbox for later"; place search near you or "Pin where I am"; pictures: many at once, shrunk on the device,
  EXIF GPS → place, OCR (toggle) and AI (toggle, own key), each lands sorted in the inbox; note or idea. A bookmarklet
  for non-Chrome browsers.
- **Lists (`#lists`, `#list/<id>`):** tiles with picture mosaics; create/edit (name, emoji, colour, description); add
  faves; remove; mini map of the list's places; Share: public link on/off (copy), invite by email as *can view* or
  *can add*, change roles, remove; invites to emails without an account wait for that sign-up; members can leave.
- **Trip lists (`#trip/<token>`, switched on in a list's Share window):** friends without an account add places and links with
  a first name; the owner approves or removes; limits per guest and list; the link can be ended. An example to try:
  `#trip/demo-trip-quebec-weekend`. Read-only links (`#s/`) are separate and unchanged.
- **Choose ten (`#decide`):** two at a time until ten remain; the others are archived, never deleted; undo.
- **Source list (`#pack/cat|list|tag/<id>`):** a topic as APA 7, MLA 9 or plain, with missing authors and dates marked, never
  guessed; copy, Word, print, BibTeX, RIS. Up to 10 sources free, longer ones with lifetime access.
- **Revisit (`#revisit`, home nudge, Tidy hub):** "Still want this?" for the faves you kept but never opened (3+ days old,
  not reviewed in 60 days): a meter (opened X of Y), *On this day* (saved N months/years ago today), filters (time you have:
  reads that fit 5/15/30 min; category; oldest/newest), then one card at a time: Still want it, Let go (archive), Remind me
  (snooze), Open it now; swipe, arrow keys, Undo; a tally at the end. A gone link shows on its fave page as a banner
  (Saved copy / It works), a moved one offers Use new address; Home's status filter gets "Broken links (n)".
- **Moving from Pocket, Raindrop or Instapaper (`#moving`, public):** where each service keeps its export, what comes along,
  and why Faves Buddy is more than another pile; linked from the landing FAQ and Tools → Import.
- **Tab sets (`#tabs`):** windows of tabs saved together (and imports): the ten you used last, rename, bring them back, copy links, keep all, delete
  the set (keep or delete its faves).
- **Tools (`#tools/…`):** *Browser extension* (download zip, install steps, connection code, new code); *Import*
  (drop a file: Chrome/Firefox/Safari bookmarks HTML with folders → tags, OneTab text, Pocket / Raindrop.io / Instapaper CSV
  (saved dates, folders → tags, excerpts, highlights, favourites → Loved, archived items stay archived), Google Takeout
  Saved Places GeoJSON and saved-list CSV, a Faves Buddy JSON export, any text with links; chunks of 300; becomes a tab
  set); *Export* (one zip with everything and your pictures, or JSON, Markdown, CSV, GeoJSON, bookmarks HTML; free for good);
  *Dead and double links* (`#tools/links`: the same page under several addresses merged, with undo; "Check my links" in
  batches of 8 checked in parallel on the server; working / moved / gone / couldn't tell; gone links get the Internet Archive's
  copy when its availability API has one, "It works", "Archive"; moved links get "Use new address"; rechecked after 30 days;
  sites that block robots are never called gone); *AI (your key)* (Anthropic key + model, test);
  *Events key* (Ticketmaster); *Home spot* (here, or search); *What it learned* (websites and words → category,
  accuracy "first guesses you kept", forget one / all); *Sample faves* (add / remove).

**Chrome extension (`extension/`, MV3, v1.2.0):** popup: save this tab (reason, note, list, optional category), save & close,
**save and close all my tabs** (saves in pieces, asks the server which ones it holds, only then closes; pinned tabs, tabs playing
sound and browser pages stay; tabs with half-filled forms stay if you give the optional permission; up to 1,500 per set), only save
them, bring a set back (all, or the ten used last; a copy of the last set also stays in the browser). Right-click: save page /
link / picture / selected text. Shortcuts Alt+Shift+S (tab), Alt+Shift+W (window). Connects with a code from Tools
(`FAVES1.<base64 {api origin, token}>`). Older versions keep working.

**Lifetime access ($19 once, `server_code/lifetime_config.py`):** longer source lists and several open trip links. Everything
else is free. Without a Stripe key everything is unlocked and no price is shown.

**For admins** (`#admin`; your admin email (App Secret `admin_emails`) becomes an admin on first sign-in):
- **Overview:** people, faves (this week), saved from the extension, people using the extension, lists (public).
- **Feedback inbox:** New / Read / Done, private notes.
- **Users:** search, make admin, disable an account.
- **Sorting:** how often first guesses were kept, per category, the most common corrections, and a sorter tester
  (paste a link, optionally read live, or any text; see every score and reason).
- **Demo data:** Maya, Theo and Ines (fictional) with faves and two public lists; remove or reload.

## Tidy up on your phone

- **Sort my open tabs** (`#tidy/tabs`): on Android, install the app, then in Chrome's tab switcher choose *Select tabs → ⋮ → Share tabs → Faves Buddy*. On iPhone, use Safari's *Copy N Links* and paste. On a computer, the extension's *Tabs on your other devices* lists your phone's synced Chrome tabs. They arrive already sorted (no AI) as a swipe deck: keep (in the suggested or another category), later (inbox) or skip; undo; a list view; "keep the sure ones"; save them all as a tab set. Progress is kept on the device.
- **Sweep my screenshots** (`#tidy/shots`): pick a batch (or, on a computer, a folder that's remembered). Each is read on the device (Tesseract.js), titled, sorted and shown with what was found in it (links, dates, addresses). Keep / later / skip; ones you looked at before are hidden next time. On Android you can also share screenshots from Photos straight to Faves Buddy.
- **AI second opinion (in progress):** built and switched off. When the app owner adds the `anthropic_api_key` App Secret and turns it on in Admin → AI sorting, people who opt in (Tools → AI) see Claude's suggestion on inbox items the rules aren't sure about. It never files anything by itself.

## How sorting works (no AI)

`server_code/Taxonomy.py` has 20 categories, each with signals; `Classify.py` scores them. Strongest first:
OpenStreetMap tags of a place (6), specific schema.org types in the page's JSON-LD (6; generic Article/BlogPosting 3),
known websites (5, ~350 domains), an event date (3.5), og:type (3; "article" 1.5), URL paths (2), keywords in English
and French (title 1.4, text 0.6, "strong" words ×2.2, capped at 6), and a date + time in the text, like a poster
(2.5). The per-person learner (in `prefs.model`) adds up to 7 for a website the person filed before and up to 6 for
title words. Confidence = top / (top + second + 2). Research on 2026-10-31: 35/35 real pages read live, 34/35 from URL
+ title alone, 28/28 held-out notes, screenshot text and places (`tools/research/`).

## Setting it up in Anvil (once)

1. In the Anvil editor: **Create app → Clone from GitHub**, and paste `https://github.com/arkulinskis/faves-buddy`.
   (The native-Forms version: Anvil follows the branch you publish; after a pull that adds columns, accept the Schema
   Mismatch alert as in step 3.)
2. **Users** service: email + password and "Continue with Google", sign-up allowed (already set in `anvil.yaml`; check it).
3. Open the app in the editor. If it shows a **Schema Mismatch** alert, choose **"The schema of the source code is correct"** so Anvil creates the tables.
4. **Run** it and sign up with **your admin email** (App Secret `admin_emails`) straight away (that account becomes the admin).
5. **Publish** (Publish → public URL, or your own domain).

<!-- libraries:start -->
## Libraries and outside services

What this project uses besides its own code. Generated by `APP_MAKER/tools/libraries.py`; to change it, edit `APP_MAKER/libraries/catalog.py` and re-run the script.

| Name | How it gets in | Used here for |
|---|---|---|
| [MapLibre GL JS](https://maplibre.org) 4.7.1 | Loaded from a CDN | A smooth, vector-based map (drawn with WebGL) that can be styled to match a design. |
| [OpenFreeMap](https://openfreemap.org) | Outside web service | Free vector map tiles: the shapes of streets, buildings, parks and water. |
| [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) | Outside web service | Asks OpenStreetMap questions like "every café within 500 m of here". |
| [Photon](https://photon.komoot.io) | Outside web service | A fast address search built on OpenStreetMap, good for "search as you type". |
| [Tesseract.js](https://tesseract.projectnaptha.com) 5.1.1 | Loaded from a CDN | Reads the text in a picture (OCR), inside the browser, on the visitor's own device. |
| [Claude API](https://docs.anthropic.com) | Outside web service | Anthropic's API for Claude models. |
| [YouTube embeds](https://developers.google.com/youtube/player_parameters) | Outside web service | Plays a YouTube video inside the page (the privacy-friendlier youtube-nocookie address). |
| [Google Fonts](https://fonts.google.com) | Loaded from a CDN | Inter, Nunito |

**Built into the browser:** Canvas 2D, WebGL, Geolocation, Web Share, Web Share Target, localStorage, Clipboard, File downloads (Blob), IndexedDB, Install prompt (Add to Home Screen), File System Access, Chrome extension APIs (Manifest V3).

**Anvil platform:** Anvil, Anvil Data Tables, Anvil JS bridge (anvil.js), Anvil Secrets, Anvil Users, Anvil Email, Anvil Google service, Anvil HTTP, Anvil timezones (anvil.tz).

**Build and test tools (not shipped):** axe-core, Node.js, Headless Chrome (DevTools Protocol), PyYAML.

<!-- libraries:end -->

## Working on it

See `.claude/skills/favesbuddy/SKILL.md`. In short:

```
python tools/check.py                            # Anvil's validator, JS syntax, asset hashes, server tests -> ALL CHECKS PASSED
python -I tools/ui_test.py                       # the app in the Anvil App Server (Docker) + headless Chrome: journeys, phone width,
                                                 #   admin, accessibility (WCAG 2.2 AA) -> ALL UI TESTS PASSED (--shots DIR for screenshots)
python tools/assets.py                           # after changing theme/assets: cache-busting hashes in anvil.yaml + icons.css
python -I tools/build_extension.py               # after changing extension/: icons + theme/assets/faves-buddy-extension.zip
python -I tools/research/heldout.py              # sorter check (offline); classify_research.py reads live pages
git push origin master                           # deploy: Anvil pulls master
```

## Project layout

```
client_code/    startup.py, router.py (pages + sign-in rules), state.py, auth.py, fb.py (categories, location, the engines),
                Layouts/Shell (header, menu, footer, phone tab bar), Pages/ (one Form per page), Items/ (RepeatingPanel rows and
                cards), Dialogs/ (lists, snooze, share), Components/ (Cover, MapView, CatPicker, Found, AiNudge), legal.py
theme/assets/   app.css (tokens, the neumorphic look, every page, the Forms layer), app-kit.js, icons.css (generated),
                fb-engine.js (covers, hours, distances, location, import/export, Tidy helpers), fb-map.js (MapLibre + open data),
                fb-media.js (shrink, EXIF, on-device OCR, BYOK AI), fb-nd.js (marked words, zip, Markdown, source list files), fb-nd3d.js (the landing desk), legal-kit.js, icons, demo-poster.jpg, the extension zip
server_code/    Taxonomy.py + Classify.py (sorting), Fetch.py (reading links, Maps URLs, OSM matching), Store.py (shared fave logic),
                Faves.py, Lists.py, Trips.py, Dupes.py, Shots.py, Resurface.py, Cite.py, LinkHealth.py, Revisit.py, Lifetime.py, Social.py (shared fave links, Top faves), Clip.py (extension endpoint), Tidy.py (phone piles,
                share target, manifest), Discover.py, AISort.py, DemoData.py, Admin.py, Accounts.py, Feedback.py, common.py
extension/      the Chrome extension (manifest, background.js, popup); zipped into theme/assets by tools/build_extension.py
tools/          check.py, ui_test.py + ui/ (flow, phone, admin, a11y, seed), assets.py, build_icons.py, build_extension.py,
                live/drive.mjs, testing/ (server tests on a strict Anvil mock), research/ (sorter checks)
```

