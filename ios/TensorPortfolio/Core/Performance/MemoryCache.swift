import Foundation

/// Generic in-memory cache with TTL support.
/// Used for caching API responses, computed values, and other expensive operations.
actor MemoryCache<Key: Hashable, Value> {
    private var cache: [Key: CacheEntry<Value>] = [:]
    private let maxSize: Int
    private let defaultTTL: TimeInterval

    struct CacheEntry<V> {
        let value: V
        let expiresAt: Date

        var isExpired: Bool {
            Date() > expiresAt
        }
    }

    init(maxSize: Int = 100, defaultTTL: TimeInterval = TTL.medium) {
        self.maxSize = maxSize
        self.defaultTTL = defaultTTL
    }

    func get(_ key: Key) -> Value? {
        guard let entry = cache[key] else { return nil }
        if entry.isExpired {
            cache.removeValue(forKey: key)
            return nil
        }
        return entry.value
    }

    func set(_ key: Key, value: Value, ttl: TimeInterval? = nil) {
        // Evict if at capacity
        if cache.count >= maxSize {
            evictExpiredEntries()
            if cache.count >= maxSize {
                evictOldestEntry()
            }
        }

        let expiresAt = Date().addingTimeInterval(ttl ?? defaultTTL)
        cache[key] = CacheEntry(value: value, expiresAt: expiresAt)
    }

    func remove(_ key: Key) {
        cache.removeValue(forKey: key)
    }

    func clear() {
        cache.removeAll()
    }

    func getOrSet(_ key: Key, ttl: TimeInterval? = nil, defaultValue: () async throws -> Value) async rethrows -> Value {
        if let existing = get(key) {
            return existing
        }
        let value = try await defaultValue()
        set(key, value: value, ttl: ttl)
        return value
    }

    private func evictExpiredEntries() {
        cache = cache.filter { !$0.value.isExpired }
    }

    private func evictOldestEntry() {
        guard let oldest = cache.min(by: { $0.value.expiresAt < $1.value.expiresAt }) else { return }
        cache.removeValue(forKey: oldest.key)
    }

    // MARK: - TTL Constants

    enum TTL {
        /// 1 minute - for rapidly changing data
        static let short: TimeInterval = 60

        /// 5 minutes - for moderately changing data
        static let medium: TimeInterval = 300

        /// 15 minutes - for slowly changing data
        static let long: TimeInterval = 900

        /// 1 hour - for rarely changing data
        static let veryLong: TimeInterval = 3600
    }
}

// MARK: - App-wide Cache Instances

/// Singleton caches for common use cases
enum AppCaches {
    /// Portfolio data cache (refreshes frequently during market hours)
    static let portfolio = MemoryCache<String, Any>(maxSize: 50, defaultTTL: MemoryCache<String, Any>.TTL.short)

    /// Market data cache (prices, indices)
    static let marketData = MemoryCache<String, Any>(maxSize: 200, defaultTTL: MemoryCache<String, Any>.TTL.short)

    /// User preferences cache
    static let preferences = MemoryCache<String, Any>(maxSize: 50, defaultTTL: MemoryCache<String, Any>.TTL.veryLong)

    /// Static data cache (broker info, tax rates)
    static let staticData = MemoryCache<String, Any>(maxSize: 100, defaultTTL: MemoryCache<String, Any>.TTL.veryLong)

    /// Analytics cache (risk metrics, factor exposures)
    static let analytics = MemoryCache<String, Any>(maxSize: 50, defaultTTL: MemoryCache<String, Any>.TTL.medium)

    /// Clear all caches (useful on logout)
    static func clearAll() async {
        await portfolio.clear()
        await marketData.clear()
        await preferences.clear()
        await staticData.clear()
        await analytics.clear()
    }

    /// Clear user-specific caches (portfolio, analytics)
    static func clearUserData() async {
        await portfolio.clear()
        await analytics.clear()
    }
}

// MARK: - Cache Key Builders

enum CacheKeys {
    // Portfolio
    static func portfolioList(userId: String) -> String { "portfolio_list_\(userId)" }
    static func portfolioDetail(portfolioId: String) -> String { "portfolio_detail_\(portfolioId)" }
    static func portfolioSummary(portfolioId: String) -> String { "portfolio_summary_\(portfolioId)" }
    static func holdings(portfolioId: String) -> String { "holdings_\(portfolioId)" }
    static func holdingDetail(holdingId: String) -> String { "holding_\(holdingId)" }

    // Market
    static func stockPrice(symbol: String) -> String { "price_\(symbol)" }
    static func marketRegime() -> String { "market_regime" }
    static func indices() -> String { "market_indices" }

    // Analytics
    static func riskMetrics(portfolioId: String) -> String { "risk_\(portfolioId)" }
    static func factorExposures(portfolioId: String) -> String { "factors_\(portfolioId)" }
    static func taxSummary(portfolioId: String) -> String { "tax_\(portfolioId)" }

    // User
    static func userProfile(userId: String) -> String { "user_\(userId)" }
    static func kycStatus(userId: String) -> String { "kyc_\(userId)" }
    static func connectedBrokers(userId: String) -> String { "brokers_\(userId)" }
}
