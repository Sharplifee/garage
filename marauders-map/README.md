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
