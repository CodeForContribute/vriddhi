import Foundation
import UserNotifications
import UIKit

@MainActor
class PushNotificationService: NSObject, ObservableObject {
    static let shared = PushNotificationService()

    @Published var isAuthorized = false
    @Published var deviceToken: String?

    private let apiClient = APIClient.shared

    private override init() {
        super.init()
    }

    // MARK: - Authorization

    func requestAuthorization() async -> Bool {
        let center = UNUserNotificationCenter.current()

        do {
            let granted = try await center.requestAuthorization(options: [.alert, .badge, .sound])
            isAuthorized = granted

            if granted {
                await MainActor.run {
                    UIApplication.shared.registerForRemoteNotifications()
                }
            }

            return granted
        } catch {
            print("Failed to request notification authorization: \(error)")
            return false
        }
    }

    func checkAuthorizationStatus() async {
        let center = UNUserNotificationCenter.current()
        let settings = await center.notificationSettings()

        isAuthorized = settings.authorizationStatus == .authorized
    }

    // MARK: - Device Token Management

    func handleDeviceToken(_ tokenData: Data) {
        let token = tokenData.map { String(format: "%02.2hhx", $0) }.joined()
        deviceToken = token

        Task {
            await registerDevice(token: token)
        }
    }

    func handleRegistrationError(_ error: Error) {
        print("Failed to register for push notifications: \(error)")
    }

    private func registerDevice(token: String) async {
        guard let userId = UserDefaults.standard.string(forKey: Constants.UserDefaults.userId) else {
            return
        }

        let deviceId = await UIDevice.current.identifierForVendor?.uuidString ?? UUID().uuidString
        let appVersion = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"

        do {
            let endpoint = MobileEndpoints.registerDevice(
                deviceToken: token,
                platform: "ios",
                deviceId: deviceId,
                appVersion: appVersion
            )
            let _ = try await apiClient.request(endpoint: endpoint, responseType: DeviceRegistrationResponse.self)
            print("Device registered for push notifications")
        } catch {
            print("Failed to register device: \(error)")
        }
    }

    func unregisterDevice() async {
        guard let token = deviceToken else { return }

        do {
            let endpoint = MobileEndpoints.unregisterDevice(deviceToken: token)
            let _ = try await apiClient.request(endpoint: endpoint, responseType: EmptyResponse.self)
            deviceToken = nil
            print("Device unregistered from push notifications")
        } catch {
            print("Failed to unregister device: \(error)")
        }
    }

    // MARK: - Notification Handling

    func handleNotification(userInfo: [AnyHashable: Any], completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        // Parse notification type and handle accordingly
        if let type = userInfo["type"] as? String {
            switch type {
            case "trade_executed":
                handleTradeNotification(userInfo)
            case "optimization_complete":
                handleOptimizationNotification(userInfo)
            case "price_alert":
                handlePriceAlertNotification(userInfo)
            case "tax_deadline":
                handleTaxDeadlineNotification(userInfo)
            default:
                break
            }
        }

        // Show notification even when app is in foreground
        completionHandler([.banner, .sound, .badge])
    }

    func handleNotificationResponse(_ response: UNNotificationResponse) {
        let userInfo = response.notification.request.content.userInfo

        // Handle notification tap - navigate to appropriate screen
        if let type = userInfo["type"] as? String {
            NotificationCenter.default.post(
                name: .notificationTapped,
                object: nil,
                userInfo: ["type": type, "data": userInfo]
            )
        }
    }

    private func handleTradeNotification(_ userInfo: [AnyHashable: Any]) {
        // Handle trade executed notification
        if let orderId = userInfo["order_id"] as? String {
            print("Trade executed: \(orderId)")
        }
    }

    private func handleOptimizationNotification(_ userInfo: [AnyHashable: Any]) {
        // Handle optimization complete notification
        if let jobId = userInfo["job_id"] as? String {
            print("Optimization complete: \(jobId)")
        }
    }

    private func handlePriceAlertNotification(_ userInfo: [AnyHashable: Any]) {
        // Handle price alert notification
        if let symbol = userInfo["symbol"] as? String,
           let price = userInfo["price"] as? Double {
            print("Price alert: \(symbol) at \(price)")
        }
    }

    private func handleTaxDeadlineNotification(_ userInfo: [AnyHashable: Any]) {
        // Handle tax deadline notification
        if let deadline = userInfo["deadline"] as? String {
            print("Tax deadline reminder: \(deadline)")
        }
    }

    // MARK: - Badge Management

    func clearBadge() {
        UIApplication.shared.applicationIconBadgeNumber = 0
    }

    func setBadge(count: Int) {
        UIApplication.shared.applicationIconBadgeNumber = count
    }
}

// MARK: - UNUserNotificationCenterDelegate

extension PushNotificationService: UNUserNotificationCenterDelegate {
    nonisolated func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        Task { @MainActor in
            handleNotification(userInfo: notification.request.content.userInfo, completionHandler: completionHandler)
        }
    }

    nonisolated func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        Task { @MainActor in
            handleNotificationResponse(response)
            completionHandler()
        }
    }
}

// MARK: - Notification Names

extension Notification.Name {
    static let notificationTapped = Notification.Name("notificationTapped")
}

// MARK: - Response Types

struct DeviceRegistrationResponse: Codable {
    let success: Bool
    let message: String?
}

struct EmptyResponse: Codable {}

// MARK: - MobileEndpoints Extension

extension MobileEndpoints {
    static func registerDevice(
        deviceToken: String,
        platform: String,
        deviceId: String,
        appVersion: String
    ) -> Endpoint {
        return Endpoint(
            path: "/auth/device/register",
            method: .post,
            body: [
                "device_token": deviceToken,
                "platform": platform,
                "device_id": deviceId,
                "app_version": appVersion
            ]
        )
    }

    static func unregisterDevice(deviceToken: String) -> Endpoint {
        return Endpoint(
            path: "/auth/device/\(deviceToken)",
            method: .delete
        )
    }
}
