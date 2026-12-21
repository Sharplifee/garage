# Pulse

Connor's own usage tracking for every website and Apple app. Everything lands in one place
(Supabase project `lbvaosyfikkpvcwksiph`, table `pulse_events`; views `pulse_sessions` and `pulse_daily`).

## Website: one line
```html
<script src="https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/pulse/web/pulse.js" data-app="my-site" defer></script>
```
Records opens, page, device, time on page, scroll depth, sections seen (`data-sec="name"`), taps on links and buttons
(`data-track="name"` to name one), and a closing beat. Extra: `pulse.event("signed_up")`.

## Apple apps (iPhone, iPad, Mac, Watch)
Add the package `https://github.com/Sharplifee/garage` in Xcode (or in `project.yml` for XcodeGen), then:
```swift
import Pulse
Pulse.start(app: "radix-ios")          // once, at launch
SomeView().pulseScreen("Pipeline")     // when a screen shows
Pulse.event("queued_lead", ["lead": id])
```
Records each open and return, how long the app stays open, screens seen, version and build, device and system.

Never recorded anywhere: anything a person types. No key lives on the device; the intake (`pulse` function) is write-only.
