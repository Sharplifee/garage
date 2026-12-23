# Marauder's Map

Connor's own usage tracking for every website and Apple app. Every visit from every site and app lands in one place:
Supabase project `lbvaosyfikkpvcwksiph`, table `marauders_map_events`; views `marauders_map_sessions` (one row per visit) and `marauders_map_daily` (per app per day, Mountain time).

## Website: one line before `</body>`
```html
<script src="https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/marauders-map/web/marauders-map.js" data-app="SITE-ID" defer></script>
```
Records opens, page, device, area (state/city), time on page, scroll depth, sections seen (`data-sec="name"`), taps on links and buttons (`data-track="name"` names one), closing beat. Extra: `maraudersMap.event("signed_up")`.

## Apple apps (iPhone, iPad, Mac, Watch)
Swift package `https://github.com/Sharplifee/garage`, product `MaraudersMap`, branch `main`.
```swift
import MaraudersMap
MaraudersMap.start(app: "APP-ID")          // once, at launch
SomeView().mapScreen("Pipeline")           // when a screen shows
MaraudersMap.event("queued_lead", ["lead": id])
```
Records each open and return, how long the app stays open, screens seen, version and build, device and system. Works offline (queues on the device).

Never recorded anywhere: anything a person types. No key lives on the device; the intake (`marauders-map` edge function) is write-only.


## Watching visits (added Dec 21 2026)

**Viewer:** https://marauders-map-nu.vercel.app (asks once per device for the passcode saved in credentials as "Marauder's Map viewer passcode").

- **Visits:** every visit with time, town, phone or computer, length and pages. Tap one to watch it play back as the visitor saw it. A visit happening right now shows **Live** and keeps playing as they move.
- **Heat builds as it plays (Dec 23 2026):** the heat map is drawn over every replay in time with the taps and pointer, and moves with the page. Someone on right now can be followed live (websites about 10 seconds behind; apps one screenshot per tap, screen change or 10 seconds). "Heat map on/off" switches it.
- **Heat map:** pick a page (or app screen), Phone or Computer, and see every tap — or where the pointer went — glowing on top of the real page. "Watch it build" plays all visits' taps in order.
- **Websites** record a full replay with rrweb (vendor/ files, MIT licensed). Everything typed into a field is masked on the device and never sent. Add `class="mm-block"` to blank out any part of a page, or `class="mm-mask"` to keep its layout but star out its words (for screens full of customer names and addresses; taps inside either never send their words), or `data-replay="off"` on the script tag to turn replay off.
- **Apple apps** send a small screenshot when the screen changes, on each tap and every 10 seconds, plus where each tap landed. Text fields, text views and search bars are blacked out on the phone before the picture is taken; add `.mapHidden()` to any other private view.
- Data is read only through the `marauders-map-view` function (server/marauders-map-view.ts), behind the passcode. No database key is ever in a page or app.

## What counts as a visit (Dec 23 2026)

Every number in the viewer comes from one definition, in `server/visits.sql`: it was on someone's screen. "Today" is since midnight Mountain time, and a visit that runs past midnight counts on both days. "Last used", "live" and run time come from the same visit. Not counted: background wake-ups, launch duplicates, and anything an app reports after it was closed. Always read `marauders_map_sessions where counted`, never raw events, when you need a number.
