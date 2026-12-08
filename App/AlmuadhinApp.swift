import SwiftUI

@main
struct AlmuadhinApp: App {
    @StateObject private var model = AppModel()
    @Environment(\.scenePhase) private var scenePhase
    /// Only set when launched with `-screen <name>` (App Store screenshots); nil for real users.
    private let screen = UserDefaults.standard.string(forKey: "screen")

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                switch screen {
                case "adhkar": AdhkarView()
                case "tasbih": TasbihView()
                case "week": WeekView()
                case "widget": WidgetGalleryView()
                case "zakat": ZakatView()
                default: HomeView()
                }
            }
            .environmentObject(model)
            .environment(\.layoutDirection, .rightToLeft)
            .environment(\.locale, Locale(identifier: "ar"))
            .tint(Theme.navy)
            .onAppear { if screen == nil { model.requestNotificationPermission() } }
        }
        .onChange(of: scenePhase) { _, phase in
            // Top up the notification queue each time the app opens.
            if phase == .active { model.scheduleNotifications() }
        }
    }
}
