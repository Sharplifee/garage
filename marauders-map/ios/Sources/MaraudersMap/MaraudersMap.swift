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
    static let lock = NSLock()
    static var timer: Timer?
    static let storeKey = "maraudersmap.pending"

    public static func start(app: String) {
        guard Self.app.isEmpty else { return }
        Self.app = app
        if let saved = UserDefaults.standard.array(forKey: storeKey) as? [[String: Any]] { queue = saved }
        beginSession()
        observeLifecycle()
        timer = Timer.scheduledTimer(withTimeInterval: 20, repeats: true) { _ in beat(); flush() }
    }

    public static func screen(_ name: String) { add("screen", name) }
    public static func event(_ name: String, _ data: [String: Any] = [:]) { add("event", name, data) }

    // MARK: internals

    static var visitor: String {
        if let v = UserDefaults.standard.string(forKey: "maraudersmap.visitor") { return v }
        let v = UUID().uuidString; UserDefaults.standard.set(v, forKey: "maraudersmap.visitor"); return v
    }

    static func beginSession() {
        session = UUID().uuidString; sessionStart = Date()
        add("open", nil, ["build": Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? ""])
        flush()
    }

    static func endSession() {
        add("close", nil, ["active_s": Int(Date().timeIntervalSince(sessionStart))])
        flush()
    }

    static func beat() { add("beat", nil, ["active_s": Int(Date().timeIntervalSince(sessionStart))]) }

    static func add(_ kind: String, _ name: String?, _ data: [String: Any] = [:]) {
        guard !app.isEmpty else { return }
        var e: [String: Any] = ["k": kind, "t": Int(Date().timeIntervalSince(sessionStart) * 1000)]
        if let name { e["n"] = name }
        if !data.isEmpty { e["d"] = data }
        e["s"] = session
        lock.lock(); queue.append(e); if queue.count > 500 { queue.removeFirst(queue.count - 500) }
        UserDefaults.standard.set(queue, forKey: storeKey); lock.unlock()
        if queue.count >= 20 { flush() }
    }

    static func flush() {
        lock.lock(); let batch = queue; lock.unlock()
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
                lock.lock()
                let sent = Set(events.compactMap { "\($0["k"] ?? "")|\($0["t"] ?? "")" })
                queue.removeAll { ($0["s"] as? String ?? session) == s && sent.contains("\($0["k"] ?? "")|\($0["t"] ?? "")") }
                UserDefaults.standard.set(queue, forKey: storeKey)
                lock.unlock()
            }.resume()
        }
    }

    static var version: String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
        let b = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? ""
        return b.isEmpty ? v : "\(v) (\(b))"
    }

    static var platform: String {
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
        #elseif os(macOS)
        nc.addObserver(forName: NSNotification.Name("NSApplicationDidResignActiveNotification"), object: nil, queue: .main) { _ in endSession() }
        nc.addObserver(forName: NSNotification.Name("NSApplicationDidBecomeActiveNotification"), object: nil, queue: .main) { _ in beginSession() }
        #elseif os(watchOS)
        nc.addObserver(forName: WKApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in endSession() }
        nc.addObserver(forName: WKApplication.willEnterForegroundNotification, object: nil, queue: .main) { _ in beginSession() }
        #endif
    }
}

#if canImport(SwiftUI)
public extension View {
    /// Records that this screen was shown.
    func mapScreen(_ name: String) -> some View { onAppear { MaraudersMap.screen(name) } }
}
#endif
