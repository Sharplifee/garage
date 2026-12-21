// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "MaraudersMap",
    platforms: [.iOS(.v15), .macOS(.v12), .watchOS(.v8)],
    products: [.library(name: "MaraudersMap", targets: ["MaraudersMap"])],
    targets: [.target(name: "MaraudersMap", path: "marauders-map/ios/Sources/MaraudersMap")]
)
