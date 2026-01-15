import SwiftUI
import Combine

// MARK: - Pagination State

/// Generic pagination state for managing paginated API calls
struct PaginationState<T> {
    var items: [T] = []
    var isLoading = false
    var isLoadingMore = false
    var hasMorePages = true
    var currentPage = 1
    var error: String?

    var isEmpty: Bool { items.isEmpty && !isLoading }
    var canLoadMore: Bool { hasMorePages && !isLoading && !isLoadingMore }

    mutating func reset() {
        items = []
        isLoading = false
        isLoadingMore = false
        hasMorePages = true
        currentPage = 1
        error = nil
    }

    mutating func startLoading() {
        if items.isEmpty {
            isLoading = true
        } else {
            isLoadingMore = true
        }
        error = nil
    }

    mutating func finishLoading(newItems: [T], hasMore: Bool) {
        if isLoading {
            items = newItems
        } else {
            items.append(contentsOf: newItems)
        }
        isLoading = false
        isLoadingMore = false
        hasMorePages = hasMore
        currentPage += 1
    }

    mutating func failLoading(error: String) {
        self.error = error
        isLoading = false
        isLoadingMore = false
    }
}

// MARK: - Page Sizes

enum PageSizes {
    static let holdings = 20
    static let notifications = 25
    static let transactions = 30
    static let tradeHistory = 50
}

// MARK: - Infinite Scroll View Modifier

/// Detects when scroll nears the bottom to trigger loading more items
struct InfiniteScrollModifier: ViewModifier {
    let isLoadingMore: Bool
    let hasMorePages: Bool
    let onLoadMore: () -> Void

    func body(content: Content) -> some View {
        content
            .overlay(alignment: .bottom) {
                if hasMorePages {
                    GeometryReader { geometry in
                        Color.clear
                            .preference(
                                key: ScrollOffsetPreferenceKey.self,
                                value: geometry.frame(in: .global).maxY
                            )
                    }
                    .frame(height: 1)
                }
            }
            .onPreferenceChange(ScrollOffsetPreferenceKey.self) { maxY in
                guard let maxY = maxY,
                      hasMorePages,
                      !isLoadingMore else { return }

                let screenHeight = UIScreen.main.bounds.height
                if maxY < screenHeight + 200 {
                    onLoadMore()
                }
            }
    }
}

private struct ScrollOffsetPreferenceKey: PreferenceKey {
    static var defaultValue: CGFloat? = nil
    static func reduce(value: inout CGFloat?, nextValue: () -> CGFloat?) {
        value = nextValue() ?? value
    }
}

extension View {
    func onScrollNearBottom(
        isLoadingMore: Bool,
        hasMorePages: Bool,
        onLoadMore: @escaping () -> Void
    ) -> some View {
        modifier(InfiniteScrollModifier(
            isLoadingMore: isLoadingMore,
            hasMorePages: hasMorePages,
            onLoadMore: onLoadMore
        ))
    }
}

// MARK: - Load More Indicator

struct LoadMoreIndicator: View {
    var body: some View {
        HStack(spacing: 8) {
            ProgressView()
                .progressViewStyle(CircularProgressViewStyle())
            Text("Loading more...")
                .font(.subheadline)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity)
        .padding()
    }
}

// MARK: - Debounce

/// Property wrapper for debouncing values (useful for search)
@propertyWrapper
struct Debounced<Value> {
    private var value: Value
    private var publisher = PassthroughSubject<Value, Never>()
    private var cancellable: AnyCancellable?

    var wrappedValue: Value {
        get { value }
        set {
            value = newValue
            publisher.send(newValue)
        }
    }

    var projectedValue: AnyPublisher<Value, Never> {
        publisher
            .debounce(for: .milliseconds(300), scheduler: RunLoop.main)
            .eraseToAnyPublisher()
    }

    init(wrappedValue: Value) {
        self.value = wrappedValue
    }
}

/// Debounced state for SwiftUI
@MainActor
class DebouncedState<Value>: ObservableObject {
    @Published var value: Value
    @Published var debouncedValue: Value

    private var cancellable: AnyCancellable?
    private let delay: TimeInterval

    init(_ initialValue: Value, delay: TimeInterval = 0.3) {
        self.value = initialValue
        self.debouncedValue = initialValue
        self.delay = delay

        cancellable = $value
            .debounce(for: .seconds(delay), scheduler: RunLoop.main)
            .sink { [weak self] newValue in
                self?.debouncedValue = newValue
            }
    }
}

// MARK: - Lazy Loading Task Modifier

extension View {
    /// Performs a task when the view appears, but only once
    func lazyTask(id: String = UUID().uuidString, priority: TaskPriority = .userInitiated, _ action: @escaping () async -> Void) -> some View {
        self.task(id: id, priority: priority) {
            await action()
        }
    }
}

// MARK: - Prefetch Manager

/// Manages prefetching of data for smoother scrolling
actor PrefetchManager {
    private var prefetchedItems: Set<String> = []
    private var pendingPrefetches: Set<String> = []

    func shouldPrefetch(id: String) -> Bool {
        guard !prefetchedItems.contains(id),
              !pendingPrefetches.contains(id) else {
            return false
        }
        pendingPrefetches.insert(id)
        return true
    }

    func markPrefetched(id: String) {
        pendingPrefetches.remove(id)
        prefetchedItems.insert(id)
    }

    func cancelPrefetch(id: String) {
        pendingPrefetches.remove(id)
    }

    func reset() {
        prefetchedItems.removeAll()
        pendingPrefetches.removeAll()
    }
}
