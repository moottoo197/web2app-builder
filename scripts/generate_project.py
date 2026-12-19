import json
import shutil
import subprocess
import sys
import time
import xml.sax.saxutils as saxutils
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("Usage: python3 generate_project.py <build_id>")

build_id = sys.argv[1]
src_dir = Path("builds") / build_id
cfg_path = src_dir / "config.json"
logo_path = src_dir / "ic_launcher.png"

if not cfg_path.exists():
    sys.exit(f"Config not found: {cfg_path}")

cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

app_name = cfg.get("app_name", "MyWebApp")
app_name_xml = saxutils.escape(app_name, {'"': "&quot;", "'": "&apos;"})
safe_slug = cfg.get("safe_slug", "MyWebApp")
website_url = cfg.get("website_url", "https://example.com").replace('"', '\\"')
package_id = cfg.get("package_id", "com.web2app.myapp")
theme_color = cfg.get("theme_color", "#0f172a")
offline_msg = saxutils.escape(cfg.get("offline_msg", "No internet connection."))

pkg_path = package_id.replace(".", "/")
out = Path("android_build")
if out.exists():
    shutil.rmtree(out)

(out / "app/src/main/java" / pkg_path).mkdir(parents=True, exist_ok=True)
(out / "app/src/main/res/layout").mkdir(parents=True, exist_ok=True)
(out / "app/src/main/res/drawable").mkdir(parents=True, exist_ok=True)
(out / "app/src/main/res/mipmap-mdpi").mkdir(parents=True, exist_ok=True)
(out / "app/src/main/res/mipmap-xhdpi").mkdir(parents=True, exist_ok=True)
(out / "app/src/main/res/mipmap-xxxhdpi").mkdir(parents=True, exist_ok=True)
(out / "app/src/main/assets").mkdir(parents=True, exist_ok=True)

def save_resized_png(src: Path, dst: Path, size: int):
    if shutil.which("convert"):
        res = subprocess.run(
            ["convert", str(src), "-resize", f"{size}x{size}!", f"PNG32:{dst}"],
            check=False,
        )
        if res.returncode == 0 and dst.exists():
            return
    shutil.copy2(src, dst)

if logo_path.exists():
    save_resized_png(logo_path, out / "app/src/main/res/drawable/ic_launcher.png", 256)
    save_resized_png(logo_path, out / "app/src/main/res/mipmap-mdpi/ic_launcher.png", 48)
    save_resized_png(logo_path, out / "app/src/main/res/mipmap-xhdpi/ic_launcher.png", 96)
    save_resized_png(logo_path, out / "app/src/main/res/mipmap-xxxhdpi/ic_launcher.png", 192)

version_code = max(1, int(time.time()) // 10)

(out / "gradle.properties").write_text(
    "android.useAndroidX=true\n"
    "android.enableJetifier=true\n"
    "org.gradle.jvmargs=-Xmx2048m\n",
    encoding="utf-8",
)

(out / "settings.gradle").write_text(
    f'pluginManagement {{\n'
    f'    repositories {{\n'
    f'        google()\n'
    f'        mavenCentral()\n'
    f'        gradlePluginPortal()\n'
    f'    }}\n'
    f'}}\n'
    f'dependencyResolutionManagement {{\n'
    f'    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)\n'
    f'    repositories {{\n'
    f'        google()\n'
    f'        mavenCentral()\n'
    f'    }}\n'
    f'}}\n'
    f'rootProject.name = "{safe_slug}"\n'
    f"include ':app'\n",
    encoding="utf-8",
)

(out / "build.gradle").write_text(
    "plugins {\n"
    "    id 'com.android.application' version '8.5.0' apply false\n"
    "}\n",
    encoding="utf-8",
)

(out / "app/build.gradle").write_text(
    f"plugins {{\n"
    f"    id 'com.android.application'\n"
    f"}}\n\n"
    f"android {{\n"
    f"    namespace '{package_id}'\n"
    f"    compileSdk 34\n\n"
    f"    defaultConfig {{\n"
    f'        applicationId "{package_id}"\n'
    f"        minSdk 23\n"
    f"        targetSdk 34\n"
    f"        versionCode {version_code}\n"
    f'        versionName "1.0"\n'
    f"    }}\n\n"
    f"    signingConfigs {{\n"
    f"        release {{\n"
    f"            storeFile file('release.jks')\n"
    f"            storePassword 'web2app123'\n"
    f"            keyAlias 'web2app'\n"
    f"            keyPassword 'web2app123'\n"
    f"            enableV1Signing true\n"
    f"            enableV2Signing true\n"
    f"            enableV3Signing true\n"
    f"        }}\n"
    f"    }}\n\n"
    f"    buildTypes {{\n"
    f"        release {{\n"
    f"            signingConfig signingConfigs.release\n"
    f"            debuggable false\n"
    f"            minifyEnabled false\n"
    f"            shrinkResources false\n"
    f"        }}\n"
    f"    }}\n\n"
    f"    compileOptions {{\n"
    f"        sourceCompatibility JavaVersion.VERSION_17\n"
    f"        targetCompatibility JavaVersion.VERSION_17\n"
    f"    }}\n"
    f"}}\n\n"
    f"dependencies {{\n"
    f"    implementation 'androidx.appcompat:appcompat:1.6.1'\n"
    f"}}\n",
    encoding="utf-8",
)

(out / "app/src/main/AndroidManifest.xml").write_text(
    f'<?xml version="1.0" encoding="utf-8"?>\n'
    f'<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
    f'    <uses-permission android:name="android.permission.INTERNET" />\n'
    f'    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />\n\n'
    f'    <application\n'
    f'        android:allowBackup="true"\n'
    f'        android:icon="@mipmap/ic_launcher"\n'
    f'        android:roundIcon="@mipmap/ic_launcher"\n'
    f'        android:label="{app_name_xml}"\n'
    f'        android:usesCleartextTraffic="true"\n'
    f'        android:theme="@style/Theme.AppCompat.Light.NoActionBar">\n\n'
    f'        <activity android:name=".SplashActivity" android:exported="true">\n'
    f'            <intent-filter>\n'
    f'                <action android:name="android.intent.action.MAIN" />\n'
    f'                <category android:name="android.intent.category.LAUNCHER" />\n'
    f'            </intent-filter>\n'
    f'        </activity>\n\n'
    f'        <activity android:name=".MainActivity" android:exported="false"\n'
    f'            android:configChanges="orientation|screenSize|keyboardHidden" />\n'
    f'    </application>\n'
    f'</manifest>\n',
    encoding="utf-8",
)

(out / "app/src/main/res/layout/activity_splash.xml").write_text(
    f'<?xml version="1.0" encoding="utf-8"?>\n'
    f'<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"\n'
    f'    android:layout_width="match_parent"\n'
    f'    android:layout_height="match_parent"\n'
    f'    android:background="{theme_color}"\n'
    f'    android:gravity="center"\n'
    f'    android:orientation="vertical">\n\n'
    f'    <ImageView\n'
    f'        android:layout_width="110dp"\n'
    f'        android:layout_height="110dp"\n'
    f'        android:src="@drawable/ic_launcher"\n'
    f'        android:contentDescription="App Logo" />\n\n'
    f'    <TextView\n'
    f'        android:layout_width="wrap_content"\n'
    f'        android:layout_height="wrap_content"\n'
    f'        android:layout_marginTop="16dp"\n'
    f'        android:text="{app_name_xml}"\n'
    f'        android:textColor="#FFFFFF"\n'
    f'        android:textSize="22sp"\n'
    f'        android:textStyle="bold" />\n'
    f'</LinearLayout>\n',
    encoding="utf-8",
)

(out / f"app/src/main/java/{pkg_path}/SplashActivity.java").write_text(
    f"package {package_id};\n\n"
    f"import android.content.Intent;\n"
    f"import android.os.Bundle;\n"
    f"import android.os.Handler;\n"
    f"import android.os.Looper;\n"
    f"import androidx.appcompat.app.AppCompatActivity;\n\n"
    f"public class SplashActivity extends AppCompatActivity {{\n"
    f"    @Override\n"
    f"    protected void onCreate(Bundle savedInstanceState) {{\n"
    f"        super.onCreate(savedInstanceState);\n"
    f"        setContentView(R.layout.activity_splash);\n\n"
    f"        new Handler(Looper.getMainLooper()).postDelayed(() -> {{\n"
    f"            startActivity(new Intent(SplashActivity.this, MainActivity.class));\n"
    f"            finish();\n"
    f"        }}, 2000);\n"
    f"    }}\n"
    f"}}\n",
    encoding="utf-8",
)

(out / f"app/src/main/java/{pkg_path}/MainActivity.java").write_text(
    f"package {package_id};\n\n"
    f"import android.content.Context;\n"
    f"import android.net.ConnectivityManager;\n"
    f"import android.net.NetworkInfo;\n"
    f"import android.os.Bundle;\n"
    f"import android.webkit.WebResourceError;\n"
    f"import android.webkit.WebResourceRequest;\n"
    f"import android.webkit.WebSettings;\n"
    f"import android.webkit.WebView;\n"
    f"import android.webkit.WebViewClient;\n"
    f"import androidx.appcompat.app.AppCompatActivity;\n\n"
    f"public class MainActivity extends AppCompatActivity {{\n"
    f"    private WebView webView;\n"
    f'    private static final String TARGET_URL = "{website_url}";\n\n'
    f"    @Override\n"
    f"    protected void onCreate(Bundle savedInstanceState) {{\n"
    f"        super.onCreate(savedInstanceState);\n"
    f"        webView = new WebView(this);\n"
    f"        setContentView(webView);\n\n"
    f"        WebSettings settings = webView.getSettings();\n"
    f"        settings.setJavaScriptEnabled(true);\n"
    f"        settings.setDomStorageEnabled(true);\n"
    f"        settings.setDatabaseEnabled(true);\n"
    f"        settings.setCacheMode(WebSettings.LOAD_DEFAULT);\n\n"
    f"        webView.setWebViewClient(new WebViewClient() {{\n"
    f"            @Override\n"
    f"            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {{\n"
    f"                if (request.isForMainFrame()) {{\n"
    f'                    view.loadUrl("file:///android_asset/offline.html");\n'
    f"                }}\n"
    f"            }}\n"
    f"        }});\n\n"
    f"        if (isOnline()) {{\n"
    f"            webView.loadUrl(TARGET_URL);\n"
    f"        }} else {{\n"
    f'            webView.loadUrl("file:///android_asset/offline.html");\n'
    f"        }}\n"
    f"    }}\n\n"
    f"    private boolean isOnline() {{\n"
    f"        ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);\n"
    f"        NetworkInfo net = cm != null ? cm.getActiveNetworkInfo() : null;\n"
    f"        return net != null && net.isConnected();\n"
    f"    }}\n\n"
    f"    @Override\n"
    f"    public void onBackPressed() {{\n"
    f"        if (webView.canGoBack()) {{\n"
    f"            webView.goBack();\n"
    f"        }} else {{\n"
    f"            super.onBackPressed();\n"
    f"        }}\n"
    f"    }}\n"
    f"}}\n",
    encoding="utf-8",
)

(out / "app/src/main/assets/offline.html").write_text(
    f'<!DOCTYPE html>\n'
    f'<html lang="en">\n'
    f'<head>\n'
    f'  <meta charset="UTF-8">\n'
    f'  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
    f'  <title>Offline</title>\n'
    f'  <style>\n'
    f'    body {{ margin:0; height:100vh; display:flex; align-items:center; justify-content:center;\n'
    f'           background:{theme_color}; color:#fff; font-family:sans-serif; text-align:center; padding:24px; }}\n'
    f'    .card {{ background:rgba(255,255,255,0.1); backdrop-filter:blur(14px); padding:32px;\n'
    f'            border-radius:20px; border:1px solid rgba(255,255,255,0.18); max-width:320px; }}\n'
    f'    button {{ margin-top:18px; padding:12px 28px; border:none; border-radius:999px;\n'
    f'             background:#38bdf8; color:#050814; font-weight:700; font-size:15px; }}\n'
    f'  </style>\n'
    f'</head>\n'
    f'<body>\n'
    f'  <div class="card">\n'
    f'    <div style="font-size:46px;">📡</div>\n'
    f'    <h2>No Internet</h2>\n'
    f'    <p>{offline_msg}</p>\n'
    f'    <button onclick="window.location.href=\'{website_url}\'">Try Again</button>\n'
    f'  </div>\n'
    f'</body>\n'
    f'</html>\n',
    encoding="utf-8",
)

print(f"Generated Android project for {app_name} ({package_id}) successfully.")
