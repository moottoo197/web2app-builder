import json
import shutil
import subprocess
import sys
import xml.sax.saxutils as saxutils
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("Usage: python3 generate_ios_project.py <build_id>")

build_id = sys.argv[1]
src_dir = Path("builds") / build_id
cfg_path = src_dir / "config.json"
logo_path = src_dir / "ic_launcher.png"

if not cfg_path.exists():
    sys.exit(f"Config not found: {cfg_path}")

cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

def esc_swift(s: str) -> str:
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
    )

app_name = cfg.get("app_name", "MyWebApp")
app_name_xml = saxutils.escape(app_name)
safe_slug = cfg.get("safe_slug", "MyWebApp")
website_url = cfg.get("website_url", "https://example.com")
package_id = cfg.get("package_id", "com.web2app.myapp").replace("_", "-")
theme_color = cfg.get("theme_color", "#0f172a")
offline_msg = cfg.get("offline_msg", "No internet connection. Please check your Wi-Fi or mobile data.")

out = Path("ios_build")
if out.exists():
    shutil.rmtree(out)

sources_dir = out / "Sources"
assets_dir = out / "Resources/Assets.xcassets"
appicon_dir = assets_dir / "AppIcon.appiconset"
splashlogo_dir = assets_dir / "SplashLogo.imageset"

sources_dir.mkdir(parents=True, exist_ok=True)
appicon_dir.mkdir(parents=True, exist_ok=True)
splashlogo_dir.mkdir(parents=True, exist_ok=True)

# 1. Prepare 1024x1024 PNG AppIcon & SplashLogo using macOS built-in `sips`
if logo_path.exists():
    appicon_png = appicon_dir / "AppIcon.png"
    splash_png = splashlogo_dir / "SplashLogo.png"
    shutil.copy2(logo_path, appicon_png)
    shutil.copy2(logo_path, splash_png)
    if shutil.which("sips"):
        subprocess.run(["sips", "-s", "format", "png", "-z", "1024", "1024", str(appicon_png)], check=False)
        subprocess.run(["sips", "-s", "format", "png", "-z", "512", "512", str(splash_png)], check=False)

(assets_dir / "Contents.json").write_text(
    json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n",
    encoding="utf-8",
)

(appicon_dir / "Contents.json").write_text(
    json.dumps({
        "images": [
            {
                "filename": "AppIcon.png",
                "idiom": "universal",
                "platform": "ios",
                "size": "1024x1024",
            }
        ],
        "info": {"author": "xcode", "version": 1},
    }, indent=2) + "\n",
    encoding="utf-8",
)

(splashlogo_dir / "Contents.json").write_text(
    json.dumps({
        "images": [
            {"filename": "SplashLogo.png", "idiom": "universal", "scale": "1x"},
            {"idiom": "universal", "scale": "2x"},
            {"idiom": "universal", "scale": "3x"},
        ],
        "info": {"author": "xcode", "version": 1},
    }, indent=2) + "\n",
    encoding="utf-8",
)

# 2. Info.plist (allows both HTTPS and HTTP sites cleanly + launch screen)
(out / "Info.plist").write_text(
    f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>$(DEVELOPMENT_LANGUAGE)</string>
    <key>CFBundleDisplayName</key>
    <string>{app_name_xml}</string>
    <key>CFBundleExecutable</key>
    <string>$(EXECUTABLE_NAME)</string>
    <key>CFBundleIdentifier</key>
    <string>$(PRODUCT_BUNDLE_IDENTIFIER)</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>$(PRODUCT_NAME)</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSRequiresIPhoneOS</key>
    <true/>
    <key>NSAppTransportSecurity</key>
    <dict>
        <key>NSAllowsArbitraryLoads</key>
        <true/>
    </dict>
    <key>UILaunchScreen</key>
    <dict/>
    <key>UIRequiredDeviceCapabilities</key>
    <array>
        <string>arm64</string>
    </array>
    <key>UISupportedInterfaceOrientations</key>
    <array>
        <string>UIInterfaceOrientationPortrait</string>
        <string>UIInterfaceOrientationLandscapeLeft</string>
        <string>UIInterfaceOrientationLandscapeRight</string>
    </array>
</dict>
</plist>
""",
    encoding="utf-8",
)

# 3. XcodeGen project.yml
(out / "project.yml").write_text(
    f"""name: WebApp
options:
  deploymentTarget:
    iOS: "15.0"
targets:
  WebApp:
    type: application
    platform: iOS
    sources:
      - path: Sources
      - path: Resources
    info:
      path: Info.plist
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: "{package_id}"
        PRODUCT_NAME: "{safe_slug}"
        ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon
        SWIFT_VERSION: "5.0"
        TARGETED_DEVICE_FAMILY: "1,2"
        CODE_SIGNING_ALLOWED: NO
        CODE_SIGNING_REQUIRED: NO
        CODE_SIGN_IDENTITY: ""
""",
    encoding="utf-8",
)

# 4. Native SwiftUI + WKWebView + Splash Screen + No-Internet Fallback App
swift_code = f"""import SwiftUI
import WebKit
import Network

enum AppConfig {{
    static let appName = "{esc_swift(app_name)}"
    static let websiteURL = "{esc_swift(website_url)}"
    static let themeHex = "{esc_swift(theme_color)}"
    static let offlineMessage = "{esc_swift(offline_msg)}"
}}

extension Color {{
    init(hex: String) {{
        let cleaned = hex.trimmingCharacters(in: CharacterSet.alphanumerics.inverted)
        var int: UInt64 = 0
        Scanner(string: cleaned).scanHexInt64(&int)
        let r, g, b: UInt64
        if cleaned.count == 6 {{
            (r, g, b) = ((int >> 16) & 0xFF, (int >> 8) & 0xFF, int & 0xFF)
        }} else {{
            (r, g, b) = (15, 23, 42)
        }}
        self.init(
            .sRGB,
            red: Double(r) / 255.0,
            green: Double(g) / 255.0,
            blue: Double(b) / 255.0,
            opacity: 1.0
        )
    }}
}}

final class NetworkMonitor: ObservableObject {{
    @Published var isConnected: Bool = true
    private let monitor = NWPathMonitor()
    private let queue = DispatchQueue(label: "Web2App.NetworkMonitor")

    init() {{
        monitor.pathUpdateHandler = {{ [weak self] path in
            DispatchQueue.main.async {{
                self?.isConnected = (path.status == .satisfied)
            }}
        }}
        monitor.start(queue: queue)
    }}

    deinit {{
        monitor.cancel()
    }}
}}

struct WebViewContainer: UIViewRepresentable {{
    let urlString: String
    @Binding var isOffline: Bool
    @Binding var reloadTrigger: Int

    func makeCoordinator() -> Coordinator {{
        Coordinator(self)
    }}

    func makeUIView(context: Context) -> WKWebView {{
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = context.coordinator
        webView.uiDelegate = context.coordinator
        webView.allowsBackForwardNavigationGestures = true
        webView.scrollView.bounces = true

        if let url = URL(string: urlString) {{
            webView.load(URLRequest(url: url))
        }}
        return webView
    }}

    func updateUIView(_ webView: WKWebView, context: Context) {{
        if context.coordinator.lastReloadTrigger != reloadTrigger {{
            context.coordinator.lastReloadTrigger = reloadTrigger
            if let url = URL(string: urlString) {{
                webView.load(URLRequest(url: url))
            }}
        }}
    }}

    final class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate {{
        var parent: WebViewContainer
        var lastReloadTrigger: Int = 0

        init(_ parent: WebViewContainer) {{
            self.parent = parent
        }}

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {{
            DispatchQueue.main.async {{
                self.parent.isOffline = false
            }}
        }}

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {{
            let nsErr = error as NSError
            if nsErr.code == NSURLErrorCancelled {{ return }}
            DispatchQueue.main.async {{
                self.parent.isOffline = true
            }}
        }}

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {{
            let nsErr = error as NSError
            if nsErr.code == NSURLErrorCancelled {{ return }}
            DispatchQueue.main.async {{
                self.parent.isOffline = true
            }}
        }}

        // Automatically reload if iOS terminates the WebContent process (prevents white screen)
        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {{
            DispatchQueue.main.async {{
                webView.reload()
            }}
        }}

        // Handle target="_blank" links in the same WebView
        func webView(
            _ webView: WKWebView,
            createWebViewWith configuration: WKWebViewConfiguration,
            for navigationAction: WKNavigationAction,
            windowFeatures: WKWindowFeatures
        ) -> WKWebView? {{
            if navigationAction.targetFrame == nil, let url = navigationAction.request.url {{
                webView.load(URLRequest(url: url))
            }}
            return nil
        }}
    }}
}}

struct ContentView: View {{
    @StateObject private var network = NetworkMonitor()
    @State private var showSplash = true
    @State private var isOffline = false
    @State private var reloadTrigger = 0

    var body: some View {{
        ZStack {{
            Color(hex: AppConfig.themeHex).ignoresSafeArea()

            WebViewContainer(
                urlString: AppConfig.websiteURL,
                isOffline: $isOffline,
                reloadTrigger: $reloadTrigger
            )
            .ignoresSafeArea(edges: .bottom)

            if isOffline || !network.isConnected {{
                VStack(spacing: 16) {{
                    Text("📡")
                        .font(.system(size: 56))
                    Text("No Internet")
                        .font(.title2.bold())
                        .foregroundColor(.white)
                    Text(AppConfig.offlineMessage)
                        .font(.subheadline)
                        .foregroundColor(.white.opacity(0.85))
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 12)
                    Button(action: {{
                        isOffline = false
                        reloadTrigger += 1
                    }}) {{
                        Text("Try Again")
                            .font(.headline)
                            .foregroundColor(Color(hex: "#050814"))
                            .padding(.horizontal, 32)
                            .padding(.vertical, 12)
                            .background(Color(hex: "#38bdf8"))
                            .clipShape(Capsule())
                    }}
                    .padding(.top, 6)
                }}
                .padding(28)
                .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 24, style: .continuous))
                .padding(24)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color(hex: AppConfig.themeHex).ignoresSafeArea())
                .transition(.opacity)
            }}

            if showSplash {{
                VStack(spacing: 18) {{
                    if UIImage(named: "SplashLogo") != nil {{
                        Image("SplashLogo")
                            .resizable()
                            .scaledToFill()
                            .frame(width: 112, height: 112)
                            .clipShape(RoundedRectangle(cornerRadius: 26, style: .continuous))
                            .shadow(color: .black.opacity(0.35), radius: 18, x: 0, y: 10)
                    }}
                    Text(AppConfig.appName)
                        .font(.title2.bold())
                        .foregroundColor(.white)
                    ProgressView()
                        .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        .scaleEffect(1.1)
                        .padding(.top, 8)
                }}
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color(hex: AppConfig.themeHex).ignoresSafeArea())
                .transition(.opacity)
            }}
        }}
        .onAppear {{
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.8) {{
                withAnimation(.easeOut(duration: 0.35)) {{
                    showSplash = false
                }}
            }}
        }}
    }}
}}

@main
struct Web2IPAMainApp: App {{
    var body: some Scene {{
        WindowGroup {{
            ContentView()
        }}
    }}
}}
"""

(sources_dir / "WebApp.swift").write_text(swift_code.strip() + "\n", encoding="utf-8")
print(f"Generated iOS SwiftUI project for {app_name} ({package_id}) successfully.")
