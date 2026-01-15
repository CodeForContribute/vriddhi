import SwiftUI

// MARK: - Notification Model

struct AppNotification: Identifiable {
    let id: String
    let type: NotificationType
    let title: String
    let message: String
    let timestamp: Date
    var isRead: Bool
    let actionData: [String: String]?

    enum NotificationType: String, CaseIterable {
        case trade = "trade"
        case alert = "alert"
        case tax = "tax"
        case system = "system"
        case broker = "broker"

        var icon: String {
            switch self {
            case .trade: return "arrow.left.arrow.right"
            case .alert: return "exclamationmark.triangle"
            case .tax: return "doc.text"
            case .system: return "bell"
            case .broker: return "link"
            }
        }

        var color: Color {
            switch self {
            case .trade: return .blue
            case .alert: return .orange
            case .tax: return .purple
            case .system: return .gray
            case .broker: return .green
            }
        }

        var displayName: String {
            switch self {
            case .trade: return "Trades"
            case .alert: return "Alerts"
            case .tax: return "Tax"
            case .system: return "System"
            case .broker: return "Broker"
            }
        }
    }
}

// MARK: - ViewModel

@MainActor
class NotificationCenterViewModel: ObservableObject {
    @Published var notifications: [AppNotification] = []
    @Published var isLoading = false
    @Published var selectedFilter: AppNotification.NotificationType? = nil
    @Published var errorMessage: String?

    var filteredNotifications: [AppNotification] {
        guard let filter = selectedFilter else {
            return notifications
        }
        return notifications.filter { $0.type == filter }
    }

    var unreadCount: Int {
        notifications.filter { !$0.isRead }.count
    }

    var groupedNotifications: [Date: [AppNotification]] {
        Dictionary(grouping: filteredNotifications) { notification in
            Calendar.current.startOfDay(for: notification.timestamp)
        }
    }

    var sortedDates: [Date] {
        groupedNotifications.keys.sorted(by: >)
    }

    init() {
        loadNotifications()
    }

    func loadNotifications() {
        isLoading = true

        // Simulated notifications for demo
        Task {
            try? await Task.sleep(nanoseconds: 500_000_000)

            notifications = [
                AppNotification(
                    id: "1",
                    type: .trade,
                    title: "Trade Executed",
                    message: "Successfully bought 10 shares of RELIANCE at ₹2,450",
                    timestamp: Date(),
                    isRead: false,
                    actionData: ["symbol": "RELIANCE", "side": "buy"]
                ),
                AppNotification(
                    id: "2",
                    type: .alert,
                    title: "Price Alert",
                    message: "INFY crossed your target price of ₹1,500",
                    timestamp: Date().addingTimeInterval(-3600),
                    isRead: false,
                    actionData: ["symbol": "INFY"]
                ),
                AppNotification(
                    id: "3",
                    type: .tax,
                    title: "Tax-Loss Harvesting",
                    message: "₹25,000 in tax savings available. 3 stocks identified for harvesting.",
                    timestamp: Date().addingTimeInterval(-7200),
                    isRead: true,
                    actionData: nil
                ),
                AppNotification(
                    id: "4",
                    type: .broker,
                    title: "Broker Sync Complete",
                    message: "Zerodha holdings synced. 15 holdings updated.",
                    timestamp: Date().addingTimeInterval(-86400),
                    isRead: true,
                    actionData: ["broker": "zerodha"]
                ),
                AppNotification(
                    id: "5",
                    type: .system,
                    title: "App Update Available",
                    message: "Version 2.0 is available with new features.",
                    timestamp: Date().addingTimeInterval(-172800),
                    isRead: true,
                    actionData: nil
                ),
                AppNotification(
                    id: "6",
                    type: .tax,
                    title: "Advance Tax Reminder",
                    message: "Q4 advance tax deadline is March 15. Estimated liability: ₹45,000",
                    timestamp: Date().addingTimeInterval(-259200),
                    isRead: false,
                    actionData: nil
                )
            ]

            isLoading = false
        }
    }

    func markAsRead(_ notification: AppNotification) {
        if let index = notifications.firstIndex(where: { $0.id == notification.id }) {
            notifications[index].isRead = true
        }
    }

    func markAllAsRead() {
        for index in notifications.indices {
            notifications[index].isRead = true
        }
    }

    func deleteNotification(_ notification: AppNotification) {
        notifications.removeAll { $0.id == notification.id }
    }

    func clearAll() {
        notifications.removeAll()
    }
}

// MARK: - Main View

struct NotificationCenterView: View {
    @StateObject private var viewModel = NotificationCenterViewModel()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Filter Chips
                filterSection

                Divider()

                // Notifications List
                if viewModel.isLoading {
                    ProgressView()
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if viewModel.filteredNotifications.isEmpty {
                    emptyState
                } else {
                    notificationsList
                }
            }
            .navigationTitle("Notifications")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarLeading) {
                    Button("Close") {
                        dismiss()
                    }
                }

                ToolbarItem(placement: .navigationBarTrailing) {
                    Menu {
                        Button(action: { viewModel.markAllAsRead() }) {
                            Label("Mark All as Read", systemImage: "checkmark.circle")
                        }

                        Button(role: .destructive, action: { viewModel.clearAll() }) {
                            Label("Clear All", systemImage: "trash")
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                }
            }
        }
    }

    // MARK: - Filter Section

    private var filterSection: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                FilterChip(
                    title: "All",
                    count: viewModel.notifications.count,
                    isSelected: viewModel.selectedFilter == nil
                ) {
                    viewModel.selectedFilter = nil
                }

                ForEach(AppNotification.NotificationType.allCases, id: \.rawValue) { type in
                    let count = viewModel.notifications.filter { $0.type == type }.count
                    if count > 0 {
                        FilterChip(
                            title: type.displayName,
                            count: count,
                            isSelected: viewModel.selectedFilter == type,
                            color: type.color
                        ) {
                            viewModel.selectedFilter = type
                        }
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
        }
        .background(Color(.systemBackground))
    }

    // MARK: - Notifications List

    private var notificationsList: some View {
        List {
            ForEach(viewModel.sortedDates, id: \.self) { date in
                Section {
                    ForEach(viewModel.groupedNotifications[date] ?? []) { notification in
                        NotificationRow(notification: notification)
                            .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                                Button(role: .destructive) {
                                    viewModel.deleteNotification(notification)
                                } label: {
                                    Label("Delete", systemImage: "trash")
                                }
                            }
                            .swipeActions(edge: .leading, allowsFullSwipe: true) {
                                Button {
                                    viewModel.markAsRead(notification)
                                } label: {
                                    Label("Read", systemImage: "checkmark")
                                }
                                .tint(.blue)
                            }
                            .onTapGesture {
                                viewModel.markAsRead(notification)
                            }
                    }
                } header: {
                    Text(formatDateHeader(date))
                        .font(.subheadline)
                        .fontWeight(.semibold)
                        .foregroundColor(.secondary)
                }
            }
        }
        .listStyle(.insetGrouped)
        .refreshable {
            viewModel.loadNotifications()
        }
    }

    // MARK: - Empty State

    private var emptyState: some View {
        VStack(spacing: 16) {
            Image(systemName: "bell.slash")
                .font(.system(size: 48))
                .foregroundColor(.secondary)

            Text("No Notifications")
                .font(.headline)

            Text(viewModel.selectedFilter != nil
                 ? "No \(viewModel.selectedFilter!.displayName.lowercased()) notifications"
                 : "You're all caught up!")
                .font(.subheadline)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    // MARK: - Helpers

    private func formatDateHeader(_ date: Date) -> String {
        if Calendar.current.isDateInToday(date) {
            return "Today"
        } else if Calendar.current.isDateInYesterday(date) {
            return "Yesterday"
        } else {
            let formatter = DateFormatter()
            formatter.dateFormat = "EEEE, d MMMM"
            return formatter.string(from: date)
        }
    }
}

// MARK: - Filter Chip

struct FilterChip: View {
    let title: String
    let count: Int
    let isSelected: Bool
    var color: Color = .accentColor
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                Text(title)
                    .font(.subheadline)
                    .fontWeight(isSelected ? .semibold : .regular)

                Text("\(count)")
                    .font(.caption)
                    .fontWeight(.medium)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(
                        isSelected
                        ? color.opacity(0.2)
                        : Color(.systemGray5)
                    )
                    .cornerRadius(8)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .background(
                isSelected
                ? color.opacity(0.1)
                : Color(.systemGray6)
            )
            .foregroundColor(isSelected ? color : .primary)
            .cornerRadius(20)
            .overlay(
                RoundedRectangle(cornerRadius: 20)
                    .stroke(isSelected ? color : Color.clear, lineWidth: 1)
            )
        }
    }
}

// MARK: - Notification Row

struct NotificationRow: View {
    let notification: AppNotification

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            // Icon
            ZStack {
                Circle()
                    .fill(notification.type.color.opacity(0.15))
                    .frame(width: 40, height: 40)

                Image(systemName: notification.type.icon)
                    .font(.system(size: 16))
                    .foregroundColor(notification.type.color)
            }

            // Content
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(notification.title)
                        .font(.subheadline)
                        .fontWeight(.semibold)
                        .foregroundColor(notification.isRead ? .secondary : .primary)

                    Spacer()

                    if !notification.isRead {
                        Circle()
                            .fill(Color.blue)
                            .frame(width: 8, height: 8)
                    }
                }

                Text(notification.message)
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .lineLimit(2)

                Text(formatTimestamp(notification.timestamp))
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
        .padding(.vertical, 4)
        .opacity(notification.isRead ? 0.7 : 1.0)
    }

    private func formatTimestamp(_ date: Date) -> String {
        let now = Date()
        let components = Calendar.current.dateComponents([.minute, .hour, .day], from: date, to: now)

        if let minutes = components.minute, minutes < 60, components.hour == 0, components.day == 0 {
            return "\(minutes)m ago"
        } else if let hours = components.hour, hours < 24, components.day == 0 {
            return "\(hours)h ago"
        } else if let days = components.day, days < 7 {
            return "\(days)d ago"
        } else {
            let formatter = DateFormatter()
            formatter.dateFormat = "dd MMM"
            return formatter.string(from: date)
        }
    }
}

// MARK: - Preview

#Preview {
    NotificationCenterView()
}
