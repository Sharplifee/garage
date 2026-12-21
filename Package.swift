// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "Pulse",
    platforms: [.iOS(.v15), .macOS(.v12), .watchOS(.v8)],
    products: [.library(name: "Pulse", targets: ["Pulse"])],
    targets: [.target(name: "Pulse", path: "pulse/ios/Sources/Pulse")]
)
