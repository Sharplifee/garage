// Marauder's Map for Apple apps (Connor's usage tracking, Dec 2026). Works on iPhone, iPad, Mac and Apple Watch.
//
// Add it once, at launch:        MaraudersMap.start(app: "radix-ios")
// Name a screen when it shows:   .mapScreen("Pipeline")        (SwiftUI)   or   MaraudersMap.screen("Pipeline")
// Count anything else:           MaraudersMap.event("queued_lead", ["lead": id])
//
// It records: each time the app is opened or brought back, how long it stays open, which screens are seen,
// the app version and build, the device type and system version. Nothing typed by the user is ever recorded.
// Events are kept on the device and sent in small batches, so it works offline and never slows the app.

import Foundation
#if canImport(UIKit)
import UIKit
#endif
#if canImport(SwiftUI)
import SwiftUI
#endif
#if canImport(WatchKit)
import WatchKit
#endif

public enum MaraudersMap {
    static let endpoint = URL(string: "https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/marauders-map")!
    static var app = ""
    static var session = UUID().uuidString
    static var sessionStart = Date()
    static var queue: [[String: Any]] = []
    /// Every read and write of `queue` and of the saved copy happens on this
    /// serial queue, never on the caller's thread. Dec 22, 2026: the old NSLock
    /// deadlocked Scribbly build 290 on launch (watchdog 0x8BADF00D). add()
    /// saved to UserDefaults while holding the lock; that save posts a change
    /// notification synchronously, SwiftUI re-rendered a view with
    /// .mapScreen, which called add() again on the same thread and waited
    /// forever for a lock it already held.
    static let work = DispatchQueue(label: "maraudersmap.events", qos: .utility)
    static var timer: Timer?
    static let storeKey = "maraudersmap.pending"
    /// True only while the app is on someone's screen. Dec 23, 2026: background wake-ups used to be recorded as
    /// openings, some launches were recorded twice, and beats kept going after the app was closed.
    static var isOpen = false
    static var used = false
    static var waitingScreen: String?

    public static func start(app: String) {
        guard Self.app.isEmpty else { return }
        Self.app = app
        platform = computePlatform()
        work.sync {
            if let saved = UserDefaults.standard.array(forKey: storeKey) as? [[String: Any]] { queue = saved }
        }
        observeLifecycle()
        if launchedInFront { beginSession() }   // otherwise it opens when the app comes to the front
        timer = Timer.scheduledTimer(withTimeInterval: 20, repeats: true) { _ in beat(); flush() }
        #if os(iOS)
        Replay.start()
        #endif
    }

    public static func screen(_ name: String) {
        guard isOpen else { waitingScreen = name; return }
        add("screen", name)
        #if os(iOS)
        Replay.currentScreen = name
        Replay.capture(after: 0.5, reason: name)
        #endif
    }
    public static func event(_ name: String, _ data: [String: Any] = [:]) { add(isOpen ? "event" : "bgevent", name, data) }

    // MARK: internals

    static var visitor: String {
        if let v = UserDefaults.standard.string(forKey: "maraudersmap.visitor") { return v }
        let v = UUID().uuidString; UserDefaults.standard.set(v, forKey: "maraudersmap.visitor"); return v
    }

    static func beginSession() {
        guard !isOpen else { return }
        isOpen = true
        if used { session = UUID().uuidString }
        used = true; sessionStart = Date()
        add("open", nil, ["build": Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "", "ts": Date().timeIntervalSince1970])
        if let s = waitingScreen { waitingScreen = nil; add("screen", s) }
        flush()
        #if os(iOS)
        Replay.capture(after: 1.0, reason: "open")
        #endif
    }

    /// Sends one event right away without keeping it on the device (used for screenshots, which are large).
    static func sendNow(_ kind: String, _ name: String?, _ data: [String: Any]) {
        guard !app.isEmpty else { return }
        var e: [String: Any] = ["k": kind, "t": Int(Date().timeIntervalSince(sessionStart) * 1000), "d": data]
        if let name { e["n"] = name }
        let body: [String: Any] = ["app": app, "platform": platform, "version": version, "visitor": visitor, "session": session,
                                   "device": device, "os": osVersion, "events": [e]]
        guard let json = try? JSONSerialization.data(withJSONObject: body) else { return }
        var req = URLRequest(url: endpoint); req.httpMethod = "POST"; req.httpBody = json
        req.setValue("text/plain", forHTTPHeaderField: "content-type")
        URLSession.shared.dataTask(with: req).resume()
    }

    static func endSession() {
        guard isOpen else { return }
        add("close", nil, ["active_s": Int(Date().timeIntervalSince(sessionStart))])
        isOpen = false
        flush()
    }

    static var launchedInFront: Bool {
        #if os(iOS) || os(tvOS)
        return UIApplication.shared.applicationState != .background
        #elseif os(watchOS)
        return WKApplication.shared().applicationState != .background
        #else
        return true
        #endif
    }

    static func beat() { guard isOpen else { return }; add("beat", nil, ["active_s": Int(Date().timeIntervalSince(sessionStart))]) }

    static func add(_ kind: String, _ name: String?, _ data: [String: Any] = [:]) {
        guard !app.isEmpty else { return }
        var e: [String: Any] = ["k": kind, "t": Int(Date().timeIntervalSince(sessionStart) * 1000)]
        if let name { e["n"] = name }
        if !data.isEmpty { e["d"] = data }
        e["s"] = session
        work.async {
            queue.append(e)
            if queue.count > 500 { queue.removeFirst(queue.count - 500) }
            UserDefaults.standard.set(queue, forKey: storeKey)
            if queue.count >= 20 { sendBatch(queue) }
        }
    }

    static func flush() {
        work.async { sendBatch(queue) }
    }

    /// Runs on `work`.
    private static func sendBatch(_ batch: [[String: Any]]) {
        guard !batch.isEmpty else { return }
        // events are grouped by the session they belong to
        var bySession: [String: [[String: Any]]] = [:]
        for var e in batch { let s = e.removeValue(forKey: "s") as? String ?? session; bySession[s, default: []].append(e) }
        for (s, events) in bySession {
            let body: [String: Any] = ["app": app, "platform": platform, "version": version, "visitor": visitor, "session": s,
                                       "device": device, "os": osVersion, "events": events]
            guard let data = try? JSONSerialization.data(withJSONObject: body) else { continue }
            var req = URLRequest(url: endpoint); req.httpMethod = "POST"; req.httpBody = data
            req.setValue("text/plain", forHTTPHeaderField: "content-type")
            URLSession.shared.dataTask(with: req) { _, resp, err in
                guard err == nil, (resp as? HTTPURLResponse)?.statusCode == 200 else { return }
                let sent = Set(events.compactMap { "\($0["k"] ?? "")|\($0["t"] ?? "")" })
                work.async {
                    queue.removeAll { ($0["s"] as? String ?? s) == s && sent.contains("\($0["k"] ?? "")|\($0["t"] ?? "")") }
                    UserDefaults.standard.set(queue, forKey: storeKey)
                }
            }.resume()
        }
    }

    static var version: String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
        let b = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? ""
        return b.isEmpty ? v : "\(v) (\(b))"
    }

    /// Worked out once in start() on the caller's (main) thread, because the
    /// iPad check reads UIDevice, and batches are sent from a background queue.
    static var platform = ""
    static func computePlatform() -> String {
        #if os(watchOS)
        return "watchos"
        #elseif os(macOS)
        return "macos"
        #elseif os(iOS)
        return UIDevice.current.userInterfaceIdiom == .pad ? "ipados" : "ios"
        #else
        return "apple"
        #endif
    }

    static var device: String {
        var sys = utsname(); uname(&sys)
        return withUnsafePointer(to: &sys.machine) { $0.withMemoryRebound(to: CChar.self, capacity: 1) { String(cString: $0) } }
    }

    static var osVersion: String { ProcessInfo.processInfo.operatingSystemVersionString }

    static func observeLifecycle() {
        let nc = NotificationCenter.default
        #if os(iOS) || os(tvOS)
        nc.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in endSession() }
        nc.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: .main) { _ in beginSession() }
        nc.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in beginSession() }
        #elseif os(macOS)
        nc.addObserver(forName: NSNotification.Name("NSApplicationDidResignActiveNotification"), object: nil, queue: .main) { _ in endSession() }
        nc.addObserver(forName: NSNotification.Name("NSApplicationDidBecomeActiveNotification"), object: nil, queue: .main) { _ in beginSession() }
        #elseif os(watchOS)
        nc.addObserver(forName: WKApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in endSession() }
        nc.addObserver(forName: WKApplication.willEnterForegroundNotification, object: nil, queue: .main) { _ in beginSession() }
        nc.addObserver(forName: WKApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in beginSession() }
        #endif
    }
}

#if os(iOS)
/// Replay for apps: a small screenshot each time the screen changes or someone taps (and every 10 seconds while open),
/// plus where each tap landed. Every text field, text view and search bar is blacked out on the device before the
/// picture is taken, so nothing typed ever leaves the phone. Mark any other private view with `.mapHidden()`.
enum Replay {
    static var installed = false
    static var lastShot = Date.distantPast
    static var pending = false
    static var hiddenTag = 0x4D4D
    static var currentScreen = "open"

    static func start() {
        guard !installed else { return }
        installed = true
        DispatchQueue.main.async { attach() }
        NotificationCenter.default.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in attach() }
        Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { _ in
            if UIApplication.shared.applicationState == .active { capture(after: 0, reason: "every 10s") }
        }
    }

    static var keyWindow: UIWindow? {
        UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap { $0.windows }.first { $0.isKeyWindow } ??
        UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap { $0.windows }.first
    }

    static func attach() {
        guard let w = keyWindow, !(w.gestureRecognizers ?? []).contains(where: { $0 is TapWatcher }) else { return }
        let g = TapWatcher(target: Tap.shared, action: #selector(Tap.tapped(_:)))
        g.cancelsTouchesInView = false; g.delaysTouchesBegan = false; g.delaysTouchesEnded = false
        g.delegate = Tap.shared
        w.addGestureRecognizer(g)
    }

    static func capture(after delay: Double, reason: String) {
        if pending { return }
        pending = true
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) {
            pending = false
            guard MaraudersMap.isOpen, Date().timeIntervalSince(lastShot) > 0.9, let w = keyWindow, w.bounds.width > 0 else { return }
            lastShot = Date()
            let size = w.bounds.size
            let fmt = UIGraphicsImageRendererFormat(); fmt.scale = 1
            let img = UIGraphicsImageRenderer(size: size, format: fmt).image { ctx in
                w.drawHierarchy(in: w.bounds, afterScreenUpdates: false)
                UIColor.black.setFill()
                for r in privateRects(in: w) { ctx.fill(r) }
            }
            guard let jpg = img.jpegData(compressionQuality: 0.35) else { return }
            MaraudersMap.sendNow("frame", currentScreen, ["img": jpg.base64EncodedString(), "w": Int(size.width), "h": Int(size.height), "why": reason])
        }
    }

    static func privateRects(in w: UIWindow) -> [CGRect] {
        var out: [CGRect] = []
        func walk(_ v: UIView) {
            if v.isHidden || v.alpha < 0.01 { return }
            if v is UITextField || v is UITextView || v is UISearchBar || v.tag == hiddenTag || v.accessibilityIdentifier == "mm-hidden" {
                out.append(v.convert(v.bounds, to: w)); return
            }
            v.subviews.forEach(walk)
        }
        walk(w)
        return out
    }
}

final class TapWatcher: UITapGestureRecognizer {}

final class Tap: NSObject, UIGestureRecognizerDelegate {
    static let shared = Tap()
    @objc func tapped(_ g: UITapGestureRecognizer) {
        guard let v = g.view else { return }
        let p = g.location(in: v)
        MaraudersMap.event("tap", ["x": Double(p.x / max(v.bounds.width, 1)), "y": Double(p.y / max(v.bounds.height, 1)), "screen": Replay.currentScreen])
        MaraudersMap.flush()   // right away, so a visit can be watched live
        Replay.capture(after: 0.35, reason: "tap")
    }
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith o: UIGestureRecognizer) -> Bool { true }
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool { true }
}
#endif

#if canImport(SwiftUI)
public extension View {
    /// Keeps this view out of replay screenshots (blacked out on the device).
    func mapHidden() -> some View { accessibilityIdentifier("mm-hidden") }

    /// Records that this screen was shown.
    func mapScreen(_ name: String) -> some View { onAppear { MaraudersMap.screen(name) } }
}
#endif
