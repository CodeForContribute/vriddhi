import SwiftUI

struct BrokerConnectionView: View {
    @StateObject private var viewModel = BrokerConnectionViewModel()
    @State private var showConnectSheet = false
    @State private var selectedBroker: BrokerType?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    // Connected Brokers
                    if !viewModel.connectedBrokers.isEmpty {
                        ConnectedBrokersSection(
                            brokers: viewModel.connectedBrokers,
                            onSync: { broker in
                                Task { await viewModel.syncBroker(broker) }
                            },
                            onDisconnect: { broker in
                                Task { await viewModel.disconnectBroker(broker) }
                            }
                        )
                    }

                    // Available Brokers to Connect
                    AvailableBrokersSection(
                        brokers: viewModel.availableBrokers,
                        onSelect: { broker in
                            selectedBroker = broker
                            showConnectSheet = true
                        }
                    )

                    // Import Options
                    ImportOptionsSection()
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 20)
            }
            .navigationTitle("Brokers")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { await viewModel.refreshConnections() }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                }
            }
            .refreshable {
                await viewModel.refreshConnections()
            }
            .sheet(isPresented: $showConnectSheet) {
                if let broker = selectedBroker {
                    BrokerConnectSheet(
                        broker: broker,
                        onConnect: { authUrl in
                            Task { await viewModel.initiateConnection(broker: broker) }
                        }
                    )
                }
            }
            .alert("Sync Complete", isPresented: $viewModel.showSyncComplete) {
                Button("OK", role: .cancel) {}
            } message: {
                Text(viewModel.syncMessage)
            }
        }
        .task {
            await viewModel.loadConnections()
        }
    }
}

// MARK: - Connected Brokers Section

struct ConnectedBrokersSection: View {
    let brokers: [ConnectedBroker]
    let onSync: (ConnectedBroker) -> Void
    let onDisconnect: (ConnectedBroker) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Connected Brokers")
                .font(.headline)

            ForEach(brokers) { broker in
                ConnectedBrokerCard(
                    broker: broker,
                    onSync: { onSync(broker) },
                    onDisconnect: { onDisconnect(broker) }
                )
            }
        }
    }
}

struct ConnectedBrokerCard: View {
    let broker: ConnectedBroker
    let onSync: () -> Void
    let onDisconnect: () -> Void

    @State private var showDisconnectAlert = false
    @State private var isSyncing = false

    var body: some View {
        VStack(spacing: 12) {
            HStack {
                BrokerIcon(type: broker.type)

                VStack(alignment: .leading, spacing: 4) {
                    Text(broker.type.displayName)
                        .font(.headline)

                    Text(broker.clientId ?? "Connected")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

                Spacer()

                StatusBadge(status: broker.status)
            }

            Divider()

            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Last Sync")
                        .font(.caption2)
                        .foregroundColor(.secondary)

                    if let lastSync = broker.lastSyncAt {
                        Text(lastSync.relativeTime())
                            .font(.caption)
                    } else {
                        Text("Never")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                Spacer()

                HStack(spacing: 12) {
                    Button {
                        isSyncing = true
                        onSync()
                        DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
                            isSyncing = false
                        }
                    } label: {
                        if isSyncing {
                            ProgressView()
                                .scaleEffect(0.8)
                        } else {
                            Label("Sync", systemImage: "arrow.triangle.2.circlepath")
                        }
                    }
                    .buttonStyle(.bordered)
                    .disabled(isSyncing)

                    Button(role: .destructive) {
                        showDisconnectAlert = true
                    } label: {
                        Image(systemName: "xmark.circle")
                    }
                }
            }
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
        )
        .alert("Disconnect Broker", isPresented: $showDisconnectAlert) {
            Button("Cancel", role: .cancel) {}
            Button("Disconnect", role: .destructive) {
                onDisconnect()
            }
        } message: {
            Text("Are you sure you want to disconnect \(broker.type.displayName)? Your holdings will remain but won't sync automatically.")
        }
    }
}

struct StatusBadge: View {
    let status: BrokerConnectionStatus

    var color: Color {
        switch status {
        case .active: return .green
        case .expired: return .orange
        case .error: return .red
        case .pending: return .yellow
        }
    }

    var body: some View {
        HStack(spacing: 4) {
            Circle()
                .fill(color)
                .frame(width: 8, height: 8)

            Text(status.rawValue.capitalized)
                .font(.caption)
                .foregroundColor(color)
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
        .background(color.opacity(0.1))
        .cornerRadius(12)
    }
}

// MARK: - Available Brokers Section

struct AvailableBrokersSection: View {
    let brokers: [BrokerType]
    let onSelect: (BrokerType) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Connect a Broker")
                .font(.headline)

            ForEach(brokers, id: \.self) { broker in
                AvailableBrokerCard(broker: broker) {
                    onSelect(broker)
                }
            }
        }
    }
}

struct AvailableBrokerCard: View {
    let broker: BrokerType
    let onConnect: () -> Void

    var body: some View {
        HStack {
            BrokerIcon(type: broker)

            VStack(alignment: .leading, spacing: 4) {
                Text(broker.displayName)
                    .font(.headline)

                Text(broker.description)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            Button("Connect") {
                onConnect()
            }
            .buttonStyle(.borderedProminent)
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.03), radius: 4, x: 0, y: 2)
        )
    }
}

struct BrokerIcon: View {
    let type: BrokerType

    var color: Color {
        switch type {
        case .zerodha: return .orange
        case .upstox: return .purple
        case .groww: return .green
        }
    }

    var iconLetter: String {
        String(type.displayName.prefix(1))
    }

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 10)
                .fill(color)
                .frame(width: 44, height: 44)

            Text(iconLetter)
                .font(.title2)
                .fontWeight(.bold)
                .foregroundColor(.white)
        }
    }
}

// MARK: - Import Options Section

struct ImportOptionsSection: View {
    @State private var showCSVPicker = false
    @State private var showManualEntry = false

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Other Options")
                .font(.headline)

            HStack(spacing: 12) {
                ImportOptionCard(
                    icon: "doc.text",
                    title: "Import CSV",
                    description: "Upload holdings from CSV file"
                ) {
                    showCSVPicker = true
                }

                ImportOptionCard(
                    icon: "square.and.pencil",
                    title: "Manual Entry",
                    description: "Add holdings manually"
                ) {
                    showManualEntry = true
                }
            }
        }
        .sheet(isPresented: $showCSVPicker) {
            CSVImportView()
        }
        .sheet(isPresented: $showManualEntry) {
            ManualHoldingEntryView()
        }
    }
}

struct ImportOptionCard: View {
    let icon: String
    let title: String
    let description: String
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 8) {
                Image(systemName: icon)
                    .font(.title2)
                    .foregroundColor(.accentColor)

                Text(title)
                    .font(.subheadline)
                    .fontWeight(.medium)

                Text(description)
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
            }
            .frame(maxWidth: .infinity)
            .padding(16)
            .background(
                RoundedRectangle(cornerRadius: 12)
                    .fill(Color(.systemGray6))
            )
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Broker Connect Sheet

struct BrokerConnectSheet: View {
    let broker: BrokerType
    let onConnect: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var isLoading = false
    @State private var authUrl: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                BrokerIcon(type: broker)
                    .scaleEffect(1.5)

                VStack(spacing: 8) {
                    Text("Connect \(broker.displayName)")
                        .font(.title2)
                        .fontWeight(.bold)

                    Text(broker.connectionDescription)
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 20)
                }

                VStack(alignment: .leading, spacing: 12) {
                    ConnectionStep(number: 1, text: "Click \"Connect\" to open \(broker.displayName)")
                    ConnectionStep(number: 2, text: "Login with your \(broker.displayName) credentials")
                    ConnectionStep(number: 3, text: "Authorize TensorPortfolio access")
                    ConnectionStep(number: 4, text: "You'll be redirected back automatically")
                }
                .padding(20)
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemGray6))
                )

                Spacer()

                VStack(spacing: 12) {
                    Button {
                        initiateConnection()
                    } label: {
                        if isLoading {
                            ProgressView()
                                .progressViewStyle(.circular)
                        } else {
                            Text("Connect to \(broker.displayName)")
                                .frame(maxWidth: .infinity)
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(isLoading)

                    Text("Your credentials are never stored. We use secure OAuth.")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
            }
            .padding(20)
            .navigationTitle("Connect Broker")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
        }
    }

    private func initiateConnection() {
        isLoading = true

        Task {
            // Call API to get auth URL
            try? await Task.sleep(nanoseconds: 1_000_000_000)

            // In real implementation, open the auth URL in Safari/WebView
            // and handle the callback
            onConnect("https://broker-auth-url.com")

            isLoading = false
            dismiss()
        }
    }
}

struct ConnectionStep: View {
    let number: Int
    let text: String

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Text("\(number)")
                .font(.caption)
                .fontWeight(.bold)
                .foregroundColor(.white)
                .frame(width: 24, height: 24)
                .background(Circle().fill(Color.accentColor))

            Text(text)
                .font(.subheadline)
                .foregroundColor(.primary)
        }
    }
}

// MARK: - CSV Import View

struct CSVImportView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var selectedFile: URL?
    @State private var isUploading = false
    @State private var errorMessage: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                Image(systemName: "doc.text")
                    .font(.system(size: 60))
                    .foregroundColor(.accentColor)

                VStack(spacing: 8) {
                    Text("Import from CSV")
                        .font(.title2)
                        .fontWeight(.bold)

                    Text("Upload a CSV file with your holdings. Supported formats: Groww, Zerodha, generic")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 20)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Expected columns:")
                        .font(.caption)
                        .fontWeight(.medium)

                    Text("Symbol, Quantity, Average Price, Purchase Date")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
                .padding(16)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(
                    RoundedRectangle(cornerRadius: 8)
                        .fill(Color(.systemGray6))
                )

                Spacer()

                if let error = errorMessage {
                    Text(error)
                        .font(.caption)
                        .foregroundColor(.red)
                }

                Button {
                    // Open file picker
                } label: {
                    Label("Select CSV File", systemImage: "folder")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
            }
            .padding(20)
            .navigationTitle("Import CSV")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
        }
    }
}

// MARK: - Manual Holding Entry View

struct ManualHoldingEntryView: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            AddHoldingView(portfolioId: "")
        }
    }
}

// MARK: - View Model

@MainActor
class BrokerConnectionViewModel: ObservableObject {
    @Published var connectedBrokers: [ConnectedBroker] = []
    @Published var availableBrokers: [BrokerType] = []
    @Published var isLoading = false
    @Published var showSyncComplete = false
    @Published var syncMessage = ""

    private let apiClient = APIClient.shared

    func loadConnections() async {
        isLoading = true

        do {
            let endpoint = BrokerEndpoints.list()
            connectedBrokers = try await apiClient.request(endpoint: endpoint, responseType: [ConnectedBroker].self)
        } catch {
            print("Failed to load broker connections: \(error)")
        }

        // Set available brokers (those not connected)
        let connectedTypes = Set(connectedBrokers.map(\.type))
        availableBrokers = BrokerType.allCases.filter { !connectedTypes.contains($0) }

        isLoading = false
    }

    func refreshConnections() async {
        await loadConnections()
    }

    func initiateConnection(broker: BrokerType) async {
        do {
            let endpoint = BrokerEndpoints.connect(type: broker)
            let response = try await apiClient.request(endpoint: endpoint, responseType: BrokerConnectResponse.self)

            // Open auth URL in browser
            if let url = URL(string: response.authUrl) {
                await MainActor.run {
                    UIApplication.shared.open(url)
                }
            }
        } catch {
            print("Failed to initiate broker connection: \(error)")
        }
    }

    func syncBroker(_ broker: ConnectedBroker) async {
        do {
            guard let portfolioId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId) else {
                return
            }

            let endpoint = BrokerEndpoints.sync(type: broker.type, portfolioId: portfolioId)
            let response = try await apiClient.request(endpoint: endpoint, responseType: BrokerSyncResponse.self)

            syncMessage = "Synced \(response.holdingsAdded) new holdings"
            showSyncComplete = true

            await loadConnections()
        } catch {
            print("Failed to sync broker: \(error)")
            syncMessage = "Sync failed. Please try again."
            showSyncComplete = true
        }
    }

    func disconnectBroker(_ broker: ConnectedBroker) async {
        do {
            let endpoint = BrokerEndpoints.disconnect(type: broker.type)
            _ = try await apiClient.request(endpoint: endpoint, responseType: EmptyResponse.self)
            await loadConnections()
        } catch {
            print("Failed to disconnect broker: \(error)")
        }
    }
}

// MARK: - Supporting Types

enum BrokerType: String, CaseIterable, Codable {
    case zerodha
    case upstox
    case groww

    var displayName: String {
        switch self {
        case .zerodha: return "Zerodha"
        case .upstox: return "Upstox"
        case .groww: return "Groww"
        }
    }

    var description: String {
        switch self {
        case .zerodha: return "India's largest retail stockbroker"
        case .upstox: return "Fast growing discount broker"
        case .groww: return "Popular investment platform"
        }
    }

    var connectionDescription: String {
        switch self {
        case .zerodha:
            return "Connect your Zerodha account using Kite Connect to automatically sync your holdings and execute trades."
        case .upstox:
            return "Connect your Upstox account to automatically sync your holdings and execute trades."
        case .groww:
            return "Groww doesn't support direct API connection. Please export your holdings as CSV and import them."
        }
    }
}

enum BrokerConnectionStatus: String, Codable {
    case active
    case expired
    case error
    case pending
}

struct ConnectedBroker: Identifiable, Codable {
    let id: String
    let type: BrokerType
    let status: BrokerConnectionStatus
    let clientId: String?
    let lastSyncAt: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case type = "broker_type"
        case status
        case clientId = "client_id"
        case lastSyncAt = "last_sync_at"
    }
}

struct BrokerConnectResponse: Codable {
    let authUrl: String
    let state: String

    enum CodingKeys: String, CodingKey {
        case authUrl = "auth_url"
        case state
    }
}

struct BrokerSyncResponse: Codable {
    let success: Bool
    let holdingsAdded: Int
    let holdingsUpdated: Int
    let message: String

    enum CodingKeys: String, CodingKey {
        case success
        case holdingsAdded = "holdings_added"
        case holdingsUpdated = "holdings_updated"
        case message
    }
}

struct EmptyResponse: Codable {}

// MARK: - Broker Endpoints

enum BrokerEndpoints {
    case list
    case connect(type: BrokerType)
    case disconnect(type: BrokerType)
    case sync(type: BrokerType, portfolioId: String)
    case callback(code: String, state: String)
}

extension BrokerEndpoints: Endpoint {
    var path: String {
        switch self {
        case .list:
            return "/brokers"
        case .connect(let type):
            return "/brokers/\(type.rawValue)/connect"
        case .disconnect(let type):
            return "/brokers/\(type.rawValue)/disconnect"
        case .sync(let type, let portfolioId):
            return "/brokers/\(type.rawValue)/sync/\(portfolioId)"
        case .callback:
            return "/brokers/callback"
        }
    }

    var method: HTTPMethod {
        switch self {
        case .list:
            return .get
        case .connect, .disconnect, .sync, .callback:
            return .post
        }
    }

    var body: Data? {
        switch self {
        case .callback(let code, let state):
            let data = ["code": code, "state": state]
            return try? JSONEncoder().encode(data)
        default:
            return nil
        }
    }

    var headers: [String: String] {
        return ["Content-Type": "application/json"]
    }
}

#Preview {
    BrokerConnectionView()
}
