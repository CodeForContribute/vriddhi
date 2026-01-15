// swift-tools-version: 5.9
// The swift-tools-version declares the minimum version of Swift required to build this package.

import PackageDescription

let package = Package(
    name: "TensorPortfolio",
    platforms: [
        .iOS(.v16)
    ],
    products: [
        .library(
            name: "TensorPortfolio",
            targets: ["TensorPortfolio"]
        ),
    ],
    dependencies: [
        // Networking
        .package(url: "https://github.com/Alamofire/Alamofire.git", from: "5.8.0"),

        // Secure Storage
        .package(url: "https://github.com/evgenyneu/keychain-swift.git", from: "20.0.0"),

        // Charts
        .package(url: "https://github.com/danielgindi/Charts.git", from: "5.0.0"),

        // Image Loading
        .package(url: "https://github.com/kean/Nuke.git", from: "12.0.0"),

        // Animations
        .package(url: "https://github.com/airbnb/lottie-spm.git", from: "4.3.0"),

        // Firebase
        .package(url: "https://github.com/firebase/firebase-ios-sdk.git", from: "10.0.0"),
    ],
    targets: [
        .target(
            name: "TensorPortfolio",
            dependencies: [
                "Alamofire",
                .product(name: "KeychainSwift", package: "keychain-swift"),
                .product(name: "DGCharts", package: "Charts"),
                .product(name: "Nuke", package: "Nuke"),
                .product(name: "NukeUI", package: "Nuke"),
                .product(name: "Lottie", package: "lottie-spm"),
                .product(name: "FirebaseMessaging", package: "firebase-ios-sdk"),
                .product(name: "FirebaseCrashlytics", package: "firebase-ios-sdk"),
                .product(name: "FirebaseAnalytics", package: "firebase-ios-sdk"),
            ]
        ),
        .testTarget(
            name: "TensorPortfolioTests",
            dependencies: ["TensorPortfolio"]
        ),
    ]
)
