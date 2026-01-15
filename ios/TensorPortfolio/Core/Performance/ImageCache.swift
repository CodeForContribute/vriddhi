import SwiftUI
import Nuke
import NukeUI

/// Optimized image caching configuration using Nuke.
/// Provides efficient caching for stock logos, broker icons, and chart images.
enum ImageCacheConfig {
    /// Memory cache size: 100 MB
    static let memoryCacheSize = 100 * 1024 * 1024

    /// Disk cache size: 200 MB
    static let diskCacheSize: UInt = 200 * 1024 * 1024

    /// Configure the default image pipeline with optimized caching
    static func configure() {
        let pipeline = ImagePipeline {
            // Data cache (disk)
            let dataCache = try? DataCache(name: "com.tensorportfolio.images")
            dataCache?.sizeLimit = Int(diskCacheSize)
            $0.dataCache = dataCache

            // Image cache (memory)
            $0.imageCache = ImageCache(countLimit: 200, costLimit: memoryCacheSize)

            // Data loading
            $0.dataLoader = DataLoader(configuration: {
                let config = DataLoader.defaultConfiguration
                config.urlCache = URLCache(
                    memoryCapacity: 50 * 1024 * 1024,
                    diskCapacity: 100 * 1024 * 1024
                )
                return config
            }())

            // Progressive decoding for large images
            $0.isProgressiveDecodingEnabled = true

            // Deduplicate requests
            $0.isTaskCoalescingEnabled = true
        }

        ImagePipeline.shared = pipeline
    }
}

// MARK: - Stock Logo URLs

enum StockLogos {
    private static let baseURL = "https://assets.tensorportfolio.com/logos"

    static func logoURL(symbol: String, exchange: String = "NSE") -> URL? {
        URL(string: "\(baseURL)/\(exchange.lowercased())/\(symbol.lowercased()).png")
    }

    static func fallbackURL() -> URL? {
        URL(string: "\(baseURL)/default_stock.png")
    }
}

// MARK: - Broker Logo URLs

enum BrokerLogos {
    private static let baseURL = "https://assets.tensorportfolio.com/brokers"

    static func logoURL(broker: String) -> URL? {
        URL(string: "\(baseURL)/\(broker.lowercased()).png")
    }

    static func logoURL(for brokerType: String) -> URL? {
        let filename = switch brokerType.lowercased() {
        case "zerodha": "zerodha.png"
        case "upstox": "upstox.png"
        case "groww": "groww.png"
        default: "default_broker.png"
        }
        return URL(string: "\(baseURL)/\(filename)")
    }
}

// MARK: - Image View Extensions

/// Cached async image with fallback support
struct CachedAsyncImage<Content: View, Placeholder: View>: View {
    let url: URL?
    let fallbackURL: URL?
    let content: (Image) -> Content
    let placeholder: () -> Placeholder

    init(
        url: URL?,
        fallbackURL: URL? = nil,
        @ViewBuilder content: @escaping (Image) -> Content,
        @ViewBuilder placeholder: @escaping () -> Placeholder
    ) {
        self.url = url
        self.fallbackURL = fallbackURL
        self.content = content
        self.placeholder = placeholder
    }

    var body: some View {
        LazyImage(url: url) { state in
            if let image = state.image {
                content(image)
            } else if state.error != nil, let fallback = fallbackURL {
                LazyImage(url: fallback) { fallbackState in
                    if let fallbackImage = fallbackState.image {
                        content(fallbackImage)
                    } else {
                        placeholder()
                    }
                }
            } else if state.isLoading {
                placeholder()
            } else {
                placeholder()
            }
        }
        .priority(.high)
    }
}

/// Stock logo image with automatic fallback
struct StockLogoImage: View {
    let symbol: String
    let exchange: String
    let size: CGFloat

    init(symbol: String, exchange: String = "NSE", size: CGFloat = 40) {
        self.symbol = symbol
        self.exchange = exchange
        self.size = size
    }

    var body: some View {
        CachedAsyncImage(
            url: StockLogos.logoURL(symbol: symbol, exchange: exchange),
            fallbackURL: StockLogos.fallbackURL()
        ) { image in
            image
                .resizable()
                .aspectRatio(contentMode: .fit)
                .frame(width: size, height: size)
                .clipShape(RoundedRectangle(cornerRadius: 8))
        } placeholder: {
            RoundedRectangle(cornerRadius: 8)
                .fill(Color.gray.opacity(0.2))
                .frame(width: size, height: size)
                .overlay {
                    Text(String(symbol.prefix(2)).uppercased())
                        .font(.system(size: size * 0.35, weight: .semibold))
                        .foregroundColor(.secondary)
                }
        }
    }
}

/// Broker logo image with automatic fallback
struct BrokerLogoImage: View {
    let brokerType: String
    let size: CGFloat

    init(brokerType: String, size: CGFloat = 32) {
        self.brokerType = brokerType
        self.size = size
    }

    var body: some View {
        CachedAsyncImage(
            url: BrokerLogos.logoURL(for: brokerType),
            fallbackURL: BrokerLogos.logoURL(broker: "default")
        ) { image in
            image
                .resizable()
                .aspectRatio(contentMode: .fit)
                .frame(width: size, height: size)
        } placeholder: {
            Circle()
                .fill(Color.gray.opacity(0.2))
                .frame(width: size, height: size)
        }
    }
}

// MARK: - Image Loading Presets

enum ImagePresets {
    /// Small thumbnail (list items)
    static let thumbnailSize: CGFloat = 48

    /// Medium icon (cards, headers)
    static let iconSize: CGFloat = 64

    /// Large image (detail screens)
    static let largeSize: CGFloat = 128

    /// Chart dimensions
    static let chartSize = CGSize(width: 400, height: 200)
}
