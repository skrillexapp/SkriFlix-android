#!/usr/bin/env python3
import os
import re
import shutil
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(".").resolve()
SKRI_DIR = ROOT / "skriflix"
LOGO_PATH = SKRI_DIR / "logo.png"
REV_PATH = SKRI_DIR / "revision.txt"

APP_ID = "net.skriflix.app"
APP_NAME = "SkriFlix"
APP_INFO_NAME = "SkriFlix Android"
SERVER_URL = "http://10.25.60.16:8096"
BG_COLOR = (9, 13, 22, 255)  # #090d16


def get_skriflix_rev() -> int:
    if REV_PATH.is_file():
        raw = REV_PATH.read_text(encoding="utf-8").strip()
        if raw.isdigit():
            return int(raw)
    return 1


def patch_build_gradle():
    rev = get_skriflix_rev()
    gradle_path = ROOT / "app" / "build.gradle.kts"
    txt = gradle_path.read_text(encoding="utf-8")

    if f'applicationId = "{APP_ID}"' not in txt:
        txt, n = re.subn(
            r'(defaultConfig\s*\{\s*\n)',
            rf'\1        applicationId = "{APP_ID}"\n',
            txt,
            count=1,
        )
        assert n == 1, "Failed to inject applicationId into defaultConfig"

    gate_token = os.environ.get("SKRIFLIX_GATE_TOKEN", "").strip()
    assert re.fullmatch(r"[0-9a-f]{64}", gate_token), "SKRIFLIX_GATE_TOKEN missing or invalid (expected 64 hex chars)"
    if "SKRIFLIX_GATE_TOKEN" not in txt:
        txt, n_gt = re.subn(
            r'(defaultConfig\s*\{\s*\n)',
            lambda m: m.group(1) + '        buildConfigField("String", "SKRIFLIX_GATE_TOKEN", "\\"' + gate_token + '\\"")\n',
            txt,
            count=1,
        )
        assert n_gt == 1, "Failed to inject SKRIFLIX_GATE_TOKEN buildConfigField"

    txt, n_vn = re.subn(
        r'versionName\s*=\s*project\.getVersionName\(\)',
        f'versionName = "${{project.getVersionName()}}.{rev}"',
        txt,
        count=1,
    )
    assert n_vn == 1, "Failed to patch versionName in app/build.gradle.kts"

    txt, n_vc = re.subn(
        r'versionCode\s*=\s*getVersionCode\(versionName!!\)',
        f'versionCode = getVersionCode(project.getVersionName()) * 100 + {rev}',
        txt,
        count=1,
    )
    assert n_vc == 1, "Failed to patch versionCode in app/build.gradle.kts"

    txt, _ = re.subn(
        r'base\.archivesName\.set\("[^"]*"\)',
        f'base.archivesName.set("SkriFlix-v${{project.getVersionName()}}.{rev}")',
        txt,
    )
    gradle_path.write_text(txt, encoding="utf-8")
    print(f"[ok] app/build.gradle.kts patched (rev={rev})")


def patch_constants():
    p = ROOT / "app/src/main/java/org/jellyfin/mobile/utils/Constants.kt"
    txt = p.read_text(encoding="utf-8")
    txt, n = re.subn(
        r'const val APP_INFO_NAME\s*=\s*"[^"]*"',
        f'const val APP_INFO_NAME = "{APP_INFO_NAME}"',
        txt,
        count=1,
    )
    assert n == 1, "Failed to patch APP_INFO_NAME in Constants.kt"

    txt, n_to = re.subn(
        r'const val INITIAL_CONNECTION_TIMEOUT\s*=\s*[0-9]+L.*',
        'const val INITIAL_CONNECTION_TIMEOUT = 8000L // 8 seconds',
        txt,
        count=1,
    )
    assert n_to == 1, "Failed to patch INITIAL_CONNECTION_TIMEOUT in Constants.kt"
    p.write_text(txt, encoding="utf-8")
    print("[ok] Constants.kt patched")


def patch_strings_and_colors():
    dnt = ROOT / "app/src/main/res/values/strings_donottranslate.xml"
    dnt.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        f'    <string name="app_name" translatable="false">{APP_NAME}</string>\n'
        f'    <string name="app_name_short" translatable="false">{APP_NAME}</string>\n'
        '</resources>\n',
        encoding="utf-8",
    )

    for xml_path in (ROOT / "app/src/main/res").glob("values*/strings.xml"):
        s = xml_path.read_text(encoding="utf-8")
        orig = s
        s = s.replace("Ajustes de Jellyfin", "Ajustes de SkriFlix")
        s = s.replace("Jellyfin Settings", "SkriFlix Settings")
        s = s.replace("Jellyfin Music Player", "SkriFlix Music Player")
        if s != orig:
            xml_path.write_text(s, encoding="utf-8")

    colors = ROOT / "app/src/main/res/values/colors.xml"
    c_txt = colors.read_text(encoding="utf-8")
    c_txt = re.sub(r'(<color name="ic_launcher_background">)[^<]+(</color>)', r'\1#090d16\2', c_txt)
    c_txt = re.sub(r'(<color name="theme_background">)[^<]+(</color>)', r'\1#090d16\2', c_txt)
    c_txt = re.sub(r'(<color name="jellyfin_primary_dark">)[^<]+(</color>)', r'\1#090d16\2', c_txt)
    c_txt = re.sub(r'(<color name="jellyfin_accent">)[^<]+(</color>)', r'\1#0ea5e9\2', c_txt)
    colors.write_text(c_txt, encoding="utf-8")
    print("[ok] strings & colors patched")


def install_skriflix_ui():
    dst_logo_view = ROOT / "app/src/main/java/org/jellyfin/mobile/ui/SkriFlixLogoView.kt"
    dst_logo_view.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SKRI_DIR / "SkriFlixLogoView.kt", dst_logo_view)

    drawable_dir = ROOT / "app/src/main/res/drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)

    (drawable_dir / "skriflix_badge_bg.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
        '    <solid android:color="#13263D" />\n'
        '    <stroke android:width="1dp" android:color="#6638BDF8" />\n'
        '    <corners android:radius="999dp" />\n'
        '</shape>\n',
        encoding="utf-8",
    )

    (drawable_dir / "skriflix_btn_primary_bg.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
        '    <solid android:color="#0EA5E9" />\n'
        '    <corners android:radius="12dp" />\n'
        '</shape>\n',
        encoding="utf-8",
    )

    (drawable_dir / "skriflix_btn_secondary_bg.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
        '    <solid android:color="#111B2E" />\n'
        '    <stroke android:width="1dp" android:color="#263B59" />\n'
        '    <corners android:radius="12dp" />\n'
        '</shape>\n',
        encoding="utf-8",
    )
    print("[ok] SkriFlixLogoView & drawables installed")


def patch_webapp_assets():
    inj_path = ROOT / "app/src/main/assets/native/injectionScript.js"
    inj_txt = inj_path.read_text(encoding="utf-8")
    style_snippet = (
        "(() => {\n"
        "    try {\n"
        "        if (!document.getElementById('skriflix-brand-css')) {\n"
        "            const st = document.createElement('style');\n"
        "            st.id = 'skriflix-brand-css';\n"
        "            st.textContent = '.splashLogo{display:none!important;opacity:0!important;background-image:none!important;}html,body{background-color:#090d16!important;}.btnChangeServer,.lnkChangeServer,.btnSelectServer,a[href*=\"selectserver\"],button[data-action=\"selectserver\"]{display:none!important;}';\n"
        "            (document.head || document.documentElement).appendChild(st);\n"
        "        }\n"
        "    } catch (_) {}\n"
    )
    assert inj_txt.startswith("(() => {\n"), "injectionScript.js header mismatch"
    if "skriflix-brand-css" not in inj_txt:
        inj_txt = style_snippet + inj_txt[len("(() => {\n"):]
        inj_path.write_text(inj_txt, encoding="utf-8")

    ns_path = ROOT / "app/src/main/assets/native/nativeshell.js"
    ns_txt = ns_path.read_text(encoding="utf-8")
    ns_txt = ns_txt.replace('    "multiserver",\n', "")
    ns_txt, n_sel = re.subn(
        r'selectServer\(\)\s*\{\s*window\.NativeInterface\.openServerSelection\(\);\s*\},',
        'selectServer() {},',
        ns_txt,
        count=1,
    )
    assert n_sel == 1, "nativeshell.js selectServer() block not found"

    if "notifySkriFlixReady" not in ns_txt:
        ns_txt += (
            "\n\n(function notifySkriFlixReady() {\n"
            "    var sent = false;\n"
            "    var attempts = 0;\n"
            "    function signalReady() {\n"
            "        if (sent) return;\n"
            "        sent = true;\n"
            "        try {\n"
            "            if (window.NativeInterface && typeof window.NativeInterface.onWebappReady === 'function') {\n"
            "                window.NativeInterface.onWebappReady();\n"
            "            }\n"
            "        } catch (_) {}\n"
            "    }\n"
            "    var timer = setInterval(function () {\n"
            "        attempts += 1;\n"
            "        var splash = document.querySelector('.splashLogo');\n"
            "        var root = document.getElementById('reactRoot');\n"
            "        if ((!splash && root && root.childElementCount > 0) || attempts >= 24) {\n"
            "            clearInterval(timer);\n"
            "            signalReady();\n"
            "        }\n"
            "    }, 120);\n"
            "})();\n"
        )
    ns_path.write_text(ns_txt, encoding="utf-8")
    print("[ok] WebView native JS assets patched")


def patch_single_server_lock():
    # 1. NativeInterface.kt: lock openServerSelection() + expose onWebappReady()
    ni_path = ROOT / "app/src/main/java/org/jellyfin/mobile/bridge/NativeInterface.kt"
    ni_txt = ni_path.read_text(encoding="utf-8")
    ni_txt, n_ctor = re.subn(
        r'class NativeInterface\(private val context: Context\) : KoinComponent \{',
        'class NativeInterface(\n    private val context: Context,\n    private val onWebappReadyCallback: (() -> Unit)? = null,\n) : KoinComponent {',
        ni_txt,
        count=1,
    )
    assert n_ctor == 1, "NativeInterface class header not found"

    old_sel = (
        "    @JavascriptInterface\n"
        "    fun openServerSelection() {\n"
        "        emitEvent(ActivityEvent.SelectServer)\n"
        "    }"
    )
    new_sel = (
        "    @JavascriptInterface\n"
        "    fun openServerSelection() {\n"
        "        // Locked exclusively to the local SkriFlix server\n"
        "    }\n\n"
        "    @JavascriptInterface\n"
        "    fun onWebappReady() {\n"
        "        onWebappReadyCallback?.invoke()\n"
        "    }"
    )
    assert old_sel in ni_txt, "NativeInterface.openServerSelection() not found"
    ni_path.write_text(ni_txt.replace(old_sel, new_sel, 1), encoding="utf-8")

    # 2. ActivityEventHandler.kt: ignore SelectServer
    aeh_path = ROOT / "app/src/main/java/org/jellyfin/mobile/events/ActivityEventHandler.kt"
    aeh_txt = aeh_path.read_text(encoding="utf-8")
    old_evt = (
        "            ActivityEvent.SelectServer -> {\n"
        "                mainViewModel.resetServer()\n"
        "            }"
    )
    assert old_evt in aeh_txt, "ActivityEventHandler.SelectServer branch not found"
    aeh_path.write_text(aeh_txt.replace(old_evt, "            ActivityEvent.SelectServer -> Unit", 1), encoding="utf-8")

    # 3. MainViewModel.kt: lock strictly to SERVER_URL
    mvm = ROOT / "app/src/main/java/org/jellyfin/mobile/MainViewModel.kt"
    txt = mvm.read_text(encoding="utf-8")

    old_switch = (
        "    suspend fun switchServer(hostname: String) {\n"
        "        apiClientController.setupServer(hostname)\n"
        "        refreshServer()\n"
        "        refreshUser()\n"
        "    }"
    )
    new_switch = (
        "    suspend fun switchServer(@Suppress(\"UNUSED_PARAMETER\") hostname: String) {\n"
        f'        apiClientController.setupServer("{SERVER_URL}")\n'
        "        refreshServer()\n"
        "        refreshUser()\n"
        "    }"
    )
    assert old_switch in txt, "MainViewModel.switchServer not found"
    txt = txt.replace(old_switch, new_switch, 1)

    old_refresh = (
        "    private suspend fun refreshServer() {\n"
        "        val serverEntity = apiClientController.loadSavedServer()\n"
        "        _serverState.value = serverEntity?.let { entity -> ServerState.Available(entity) } ?: ServerState.Unset\n"
        "    }"
    )
    new_refresh = (
        "    private suspend fun refreshServer() {\n"
        "        var serverEntity = apiClientController.loadSavedServer()\n"
        f'        if (serverEntity == null || serverEntity.hostname.trimEnd(\'/\') != "{SERVER_URL}") {{\n'
        f'            apiClientController.setupServer("{SERVER_URL}")\n'
        "            serverEntity = apiClientController.loadSavedServer()\n"
        "        }\n"
        "        _serverState.value = serverEntity?.let { entity -> ServerState.Available(entity) } ?: ServerState.Unset\n"
        "    }"
    )
    assert old_refresh in txt, "MainViewModel.refreshServer not found"
    txt = txt.replace(old_refresh, new_refresh, 1)

    old_reset = (
        "    fun resetServer() {\n"
        "        _serverState.value = ServerState.Unset\n"
        "        _userState.value = UserState.Unset\n"
        "    }"
    )
    new_reset = (
        "    fun resetServer() {\n"
        "        viewModelScope.launch {\n"
        "            refreshServer()\n"
        "        }\n"
        "    }"
    )
    assert old_reset in txt, "MainViewModel.resetServer not found"
    mvm.write_text(txt.replace(old_reset, new_reset, 1), encoding="utf-8")

    # 4. ConnectScreen.kt: defense-in-depth replacement removing all server input/list
    cs_path = ROOT / "app/src/main/java/org/jellyfin/mobile/ui/screens/connect/ConnectScreen.kt"
    cs_path.write_text(
        'package org.jellyfin.mobile.ui.screens.connect\n\n'
        'import android.content.Intent\n'
        'import android.provider.Settings\n'
        'import androidx.compose.foundation.layout.Arrangement\n'
        'import androidx.compose.foundation.layout.Column\n'
        'import androidx.compose.foundation.layout.Spacer\n'
        'import androidx.compose.foundation.layout.fillMaxSize\n'
        'import androidx.compose.foundation.layout.fillMaxWidth\n'
        'import androidx.compose.foundation.layout.height\n'
        'import androidx.compose.foundation.layout.padding\n'
        'import androidx.compose.foundation.layout.size\n'
        'import androidx.compose.foundation.layout.systemBarsPadding\n'
        'import androidx.compose.material.Button\n'
        'import androidx.compose.material.ButtonDefaults\n'
        'import androidx.compose.material.OutlinedButton\n'
        'import androidx.compose.material.Surface\n'
        'import androidx.compose.material.Text\n'
        'import androidx.compose.material.TextButton\n'
        'import androidx.compose.runtime.Composable\n'
        'import androidx.compose.runtime.rememberCoroutineScope\n'
        'import androidx.compose.ui.Alignment\n'
        'import androidx.compose.ui.Modifier\n'
        'import androidx.compose.ui.graphics.Color\n'
        'import androidx.compose.ui.platform.LocalContext\n'
        'import androidx.compose.ui.text.font.FontWeight\n'
        'import androidx.compose.ui.text.style.TextAlign\n'
        'import androidx.compose.ui.unit.dp\n'
        'import androidx.compose.ui.unit.sp\n'
        'import androidx.compose.ui.viewinterop.AndroidView\n'
        'import kotlinx.coroutines.launch\n'
        'import org.jellyfin.mobile.MainViewModel\n'
        'import org.jellyfin.mobile.events.ActivityEvent\n'
        'import org.jellyfin.mobile.events.ActivityEventHandler\n'
        'import org.jellyfin.mobile.ui.SkriFlixLogoView\n'
        'import org.koin.compose.koinInject\n\n'
        '@Composable\n'
        'fun ConnectScreen(\n'
        '    mainViewModel: MainViewModel,\n'
        '    @Suppress("UNUSED_PARAMETER") showExternalConnectionError: Boolean,\n'
        '    activityEventHandler: ActivityEventHandler = koinInject(),\n'
        ') {\n'
        '    val context = LocalContext.current\n'
        '    val scope = rememberCoroutineScope()\n\n'
        '    Surface(color = Color(0xFF090D16)) {\n'
        '        Column(\n'
        '            modifier = Modifier\n'
        '                .fillMaxSize()\n'
        '                .systemBarsPadding()\n'
        '                .padding(horizontal = 28.dp),\n'
        '            verticalArrangement = Arrangement.Center,\n'
        '            horizontalAlignment = Alignment.CenterHorizontally,\n'
        '        ) {\n'
        '            AndroidView(\n'
        '                factory = { ctx -> SkriFlixLogoView(ctx) },\n'
        '                modifier = Modifier.size(116.dp),\n'
        '            )\n'
        '            Spacer(modifier = Modifier.height(20.dp))\n'
        '            Text(\n'
        '                text = "Servidor no disponible",\n'
        '                color = Color(0xFFF8FAFC),\n'
        '                fontSize = 23.sp,\n'
        '                fontWeight = FontWeight.Bold,\n'
        '                textAlign = TextAlign.Center,\n'
        '            )\n'
        '            Spacer(modifier = Modifier.height(12.dp))\n'
        '            Text(\n'
        '                text = "Conéctate a la red Wi-Fi de SkriFlix y verifica que tu sesión esté activa para disfrutar del contenido local.",\n'
        '                color = Color(0xFFCBD5E1),\n'
        '                fontSize = 15.sp,\n'
        '                textAlign = TextAlign.Center,\n'
        '            )\n'
        '            Spacer(modifier = Modifier.height(28.dp))\n'
        '            Button(\n'
        '                onClick = {\n'
        f'                    scope.launch {{ mainViewModel.switchServer("{SERVER_URL}") }}\n'
        '                },\n'
        '                modifier = Modifier\n'
        '                    .fillMaxWidth()\n'
        '                    .height(48.dp),\n'
        '                colors = ButtonDefaults.buttonColors(backgroundColor = Color(0xFF0EA5E9), contentColor = Color.White),\n'
        '            ) {\n'
        '                Text("Reintentar", fontWeight = FontWeight.Bold)\n'
        '            }\n'
        '            Spacer(modifier = Modifier.height(12.dp))\n'
        '            OutlinedButton(\n'
        '                onClick = {\n'
        '                    runCatching { context.startActivity(Intent(Settings.ACTION_WIFI_SETTINGS)) }\n'
        '                },\n'
        '                modifier = Modifier\n'
        '                    .fillMaxWidth()\n'
        '                    .height(46.dp),\n'
        '            ) {\n'
        '                Text("Abrir ajustes de Wi-Fi", color = Color(0xFFE2E8F0))\n'
        '            }\n'
        '            Spacer(modifier = Modifier.height(8.dp))\n'
        '            TextButton(\n'
        '                onClick = { activityEventHandler.emit(ActivityEvent.OpenDownloads) },\n'
        '            ) {\n'
        '                Text("Ver descargas sin conexión", color = Color(0xFF38BDF8))\n'
        '            }\n'
        '        }\n'
        '    }\n'
        '}\n\n'
        '@androidx.compose.runtime.Stable\n'
        '@Composable\n'
        'fun StyledTextButton(\n'
        '    text: String,\n'
        '    enabled: Boolean = true,\n'
        '    onClick: () -> Unit,\n'
        ') {\n'
        '    TextButton(\n'
        '        onClick = onClick,\n'
        '        modifier = Modifier\n'
        '            .fillMaxWidth()\n'
        '            .padding(vertical = 4.dp),\n'
        '        enabled = enabled,\n'
        '        colors = ButtonDefaults.buttonColors(),\n'
        '    ) {\n'
        '        Text(text = text)\n'
        '    }\n'
        '}\n',
        encoding="utf-8",
    )
    print("[ok] Single server lock applied (no switch/config server UI)")


def patch_webview_splash_and_offline():
    # 1. fragment_webview.xml
    layout_path = ROOT / "app/src/main/res/layout/fragment_webview.xml"
    layout_path.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<androidx.coordinatorlayout.widget.CoordinatorLayout xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    xmlns:tools="http://schemas.android.com/tools"\n'
        '    android:layout_width="match_parent"\n'
        '    android:layout_height="match_parent"\n'
        '    android:background="#090D16">\n\n'
        '    <WebView\n'
        '        android:id="@+id/web_view"\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="match_parent"\n'
        '        android:background="#090D16"\n'
        '        android:visibility="invisible" />\n\n'
        '    <LinearLayout\n'
        '        android:id="@+id/loading_container"\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="match_parent"\n'
        '        android:background="#090D16"\n'
        '        android:clickable="true"\n'
        '        android:focusable="true"\n'
        '        android:gravity="center"\n'
        '        android:orientation="vertical"\n'
        '        android:padding="28dp"\n'
        '        android:visibility="visible">\n\n'
        '        <org.jellyfin.mobile.ui.SkriFlixLogoView\n'
        '            android:id="@+id/splash_logo_view"\n'
        '            android:layout_width="156dp"\n'
        '            android:layout_height="156dp" />\n\n'
        '        <TextView\n'
        '            android:layout_width="wrap_content"\n'
        '            android:layout_height="wrap_content"\n'
        '            android:layout_marginTop="20dp"\n'
        '            android:letterSpacing="0.22"\n'
        '            android:text="SKRIFLIX"\n'
        '            android:textColor="#F8FAFC"\n'
        '            android:textSize="26sp"\n'
        '            android:textStyle="bold" />\n\n'
        '        <TextView\n'
        '            android:id="@+id/loading_status_text"\n'
        '            android:layout_width="wrap_content"\n'
        '            android:layout_height="wrap_content"\n'
        '            android:layout_marginTop="8dp"\n'
        '            android:text="Conectando con SkriFlix..."\n'
        '            android:textColor="#94A3B8"\n'
        '            android:textSize="14sp" />\n'
        '    </LinearLayout>\n\n'
        '    <ScrollView\n'
        '        android:id="@+id/offline_container"\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="match_parent"\n'
        '        android:background="#090D16"\n'
        '        android:clickable="true"\n'
        '        android:fillViewport="true"\n'
        '        android:focusable="true"\n'
        '        android:visibility="gone"\n'
        '        tools:visibility="visible">\n\n'
        '        <LinearLayout\n'
        '            android:layout_width="match_parent"\n'
        '            android:layout_height="wrap_content"\n'
        '            android:gravity="center"\n'
        '            android:orientation="vertical"\n'
        '            android:padding="28dp">\n\n'
        '            <org.jellyfin.mobile.ui.SkriFlixLogoView\n'
        '                android:id="@+id/offline_logo_view"\n'
        '                android:layout_width="112dp"\n'
        '                android:layout_height="112dp" />\n\n'
        '            <TextView\n'
        '                android:layout_width="wrap_content"\n'
        '                android:layout_height="wrap_content"\n'
        '                android:layout_marginTop="16dp"\n'
        '                android:background="@drawable/skriflix_badge_bg"\n'
        '                android:paddingLeft="12dp"\n'
        '                android:paddingTop="5dp"\n'
        '                android:paddingRight="12dp"\n'
        '                android:paddingBottom="5dp"\n'
        '                android:text="RED WI-FI SKRIFLIX"\n'
        '                android:textColor="#38BDF8"\n'
        '                android:textSize="11sp"\n'
        '                android:textStyle="bold" />\n\n'
        '            <TextView\n'
        '                android:layout_width="wrap_content"\n'
        '                android:layout_height="wrap_content"\n'
        '                android:layout_marginTop="14dp"\n'
        '                android:gravity="center"\n'
        '                android:text="Servidor no disponible"\n'
        '                android:textColor="#F8FAFC"\n'
        '                android:textSize="24sp"\n'
        '                android:textStyle="bold" />\n\n'
        '            <TextView\n'
        '                android:layout_width="match_parent"\n'
        '                android:layout_height="wrap_content"\n'
        '                android:layout_marginTop="12dp"\n'
        '                android:gravity="center"\n'
        '                android:lineSpacingExtra="4dp"\n'
        '                android:text="No pudimos conectarnos con el servidor de SkriFlix.\\n\\nConéctate a la red Wi-Fi de SkriFlix y verifica que tu sesión esté activa para disfrutar de películas, series y todo el contenido local."\n'
        '                android:textColor="#CBD5E1"\n'
        '                android:textSize="15sp" />\n\n'
        '            <Button\n'
        '                android:id="@+id/retry_connection_button"\n'
        '                android:layout_width="match_parent"\n'
        '                android:layout_height="48dp"\n'
        '                android:layout_marginTop="28dp"\n'
        '                android:background="@drawable/skriflix_btn_primary_bg"\n'
        '                android:stateListAnimator="@null"\n'
        '                android:text="Reintentar"\n'
        '                android:textAllCaps="false"\n'
        '                android:textColor="#FFFFFF"\n'
        '                android:textSize="15sp"\n'
        '                android:textStyle="bold" />\n\n'
        '            <Button\n'
        '                android:id="@+id/open_wifi_settings_button"\n'
        '                android:layout_width="match_parent"\n'
        '                android:layout_height="46dp"\n'
        '                android:layout_marginTop="12dp"\n'
        '                android:background="@drawable/skriflix_btn_secondary_bg"\n'
        '                android:stateListAnimator="@null"\n'
        '                android:text="Abrir ajustes de Wi-Fi"\n'
        '                android:textAllCaps="false"\n'
        '                android:textColor="#E2E8F0"\n'
        '                android:textSize="14sp" />\n\n'
        '            <Button\n'
        '                android:id="@+id/offline_downloads_button"\n'
        '                style="@style/Widget.AppCompat.Button.Borderless"\n'
        '                android:layout_width="wrap_content"\n'
        '                android:layout_height="wrap_content"\n'
        '                android:layout_marginTop="10dp"\n'
        '                android:text="Ver descargas sin conexión"\n'
        '                android:textAllCaps="false"\n'
        '                android:textColor="#38BDF8"\n'
        '                android:textSize="14sp" />\n'
        '        </LinearLayout>\n'
        '    </ScrollView>\n'
        '</androidx.coordinatorlayout.widget.CoordinatorLayout>\n',
        encoding="utf-8",
    )

    # 2. WebViewFragment.kt
    wvf_path = ROOT / "app/src/main/java/org/jellyfin/mobile/webapp/WebViewFragment.kt"
    wvf_path.write_text(
        'package org.jellyfin.mobile.webapp\n\n'
        'import android.content.Intent\n'
        'import android.graphics.Rect\n'
        'import android.net.Uri\n'
        'import android.os.Bundle\n'
        'import android.os.SystemClock\n'
        'import android.provider.Settings\n'
        'import android.view.LayoutInflater\n'
        'import android.view.View\n'
        'import android.view.ViewGroup\n'
        'import android.webkit.CookieManager\n'
        'import android.webkit.ValueCallback\n'
        'import android.webkit.WebChromeClient.FileChooserParams\n'
        'import android.webkit.WebView\n'
        'import android.widget.Toast\n'
        'import androidx.activity.result.ActivityResultLauncher\n'
        'import androidx.activity.result.contract.ActivityResultContracts\n'
        'import androidx.appcompat.app.AlertDialog\n'
        'import androidx.appcompat.app.AppCompatActivity\n'
        'import androidx.core.view.doOnNextLayout\n'
        'import androidx.core.view.isVisible\n'
        'import androidx.fragment.app.Fragment\n'
        'import androidx.lifecycle.lifecycleScope\n'
        'import androidx.webkit.WebViewAssetLoader.AssetsPathHandler\n'
        'import androidx.webkit.WebViewCompat\n'
        'import kotlinx.coroutines.launch\n'
        'import org.jellyfin.mobile.MainViewModel\n'
        'import org.jellyfin.mobile.BuildConfig\n'
        'import org.jellyfin.mobile.R\n'
        'import org.jellyfin.mobile.app.AppPreferences\n'
        'import org.jellyfin.mobile.bridge.ExternalPlayer\n'
        'import org.jellyfin.mobile.bridge.MediaSegments\n'
        'import org.jellyfin.mobile.bridge.NativeInterface\n'
        'import org.jellyfin.mobile.bridge.NativePlayer\n'
        'import org.jellyfin.mobile.data.entity.ServerEntity\n'
        'import org.jellyfin.mobile.databinding.FragmentWebviewBinding\n'
        'import org.jellyfin.mobile.events.ActivityEvent\n'
        'import org.jellyfin.mobile.events.ActivityEventHandler\n'
        'import org.jellyfin.mobile.utils.AndroidVersion\n'
        'import org.jellyfin.mobile.utils.BackPressInterceptor\n'
        'import org.jellyfin.mobile.utils.Constants\n'
        'import org.jellyfin.mobile.utils.Constants.FRAGMENT_WEB_VIEW_EXTRA_SERVER\n'
        'import org.jellyfin.mobile.utils.SkriFlixUpdater\n'
        'import org.jellyfin.mobile.utils.applyDefault\n'
        'import org.jellyfin.mobile.utils.applyWindowInsetsAsMargins\n'
        'import org.jellyfin.mobile.utils.dip\n'
        'import org.jellyfin.mobile.utils.extensions.getParcelableCompat\n'
        'import org.jellyfin.mobile.utils.fadeIn\n'
        'import org.jellyfin.mobile.utils.isOutdated\n'
        'import org.jellyfin.mobile.utils.requestNoBatteryOptimizations\n'
        'import org.jellyfin.mobile.utils.runOnUiThread\n'
        'import org.koin.android.ext.android.inject\n'
        'import org.koin.androidx.viewmodel.ext.android.activityViewModel\n\n'
        'class WebViewFragment : Fragment(), BackPressInterceptor, JellyfinWebChromeClient.FileChooserListener {\n'
        '    val appPreferences: AppPreferences by inject()\n'
        '    private val mainViewModel: MainViewModel by activityViewModel()\n'
        '    private val webappFunctionChannel: WebappFunctionChannel by inject()\n'
        '    private val activityEventHandler: ActivityEventHandler by inject()\n'
        '    private lateinit var assetsPathHandler: AssetsPathHandler\n'
        '    private lateinit var jellyfinWebViewClient: JellyfinWebViewClient\n'
        '    private val nativePlayer: NativePlayer by inject()\n'
        '    private lateinit var externalPlayer: ExternalPlayer\n'
        '    private val mediaSegments: MediaSegments by inject()\n\n'
        '    lateinit var server: ServerEntity\n'
        '        private set\n'
        '    private var connected = false\n'
        '    private var connectedToServer = false\n'
        '    private var webappReadySignaled = false\n'
        '    private var isOfflineVisible = false\n'
        '    private var splashStartedAtMs = 0L\n\n'
        '    private val minSplashDurationMs = 2150L\n'
        '    private val maxPostConnectWaitMs = 4500L\n\n'
        '    private val timeoutRunnable = Runnable {\n'
        '        handleError()\n'
        '    }\n'
        '    private val revealRunnable = Runnable {\n'
        '        revealWebViewNow()\n'
        '    }\n'
        '    private val forceRevealRunnable = Runnable {\n'
        '        webappReadySignaled = true\n'
        '        revealWebViewNow()\n'
        '    }\n\n'
        '    private var webViewBinding: FragmentWebviewBinding? = null\n\n'
        '    private var fileChooserActivityLauncher: ActivityResultLauncher<Intent> = registerForActivityResult(\n'
        '        ActivityResultContracts.StartActivityForResult(),\n'
        '    ) { result ->\n'
        '        fileChooserCallback?.onReceiveValue(FileChooserParams.parseResult(result.resultCode, result.data))\n'
        '    }\n'
        '    private var fileChooserCallback: ValueCallback<Array<Uri>>? = null\n\n'
        '    override fun onCreate(savedInstanceState: Bundle?) {\n'
        '        super.onCreate(savedInstanceState)\n'
        '        server = requireNotNull(requireArguments().getParcelableCompat(FRAGMENT_WEB_VIEW_EXTRA_SERVER)) {\n'
        '            "Server entity has not been supplied!"\n'
        '        }\n\n'
        '        assetsPathHandler = AssetsPathHandler(requireContext())\n'
        '        jellyfinWebViewClient = object : JellyfinWebViewClient(\n'
        '            lifecycleScope,\n'
        '            server,\n'
        '            assetsPathHandler,\n'
        '            mainViewModel,\n'
        '        ) {\n'
        '            override fun onConnectedToWebapp() {\n'
        '                val binding = webViewBinding ?: return\n'
        '                val webView = binding.webView\n'
        '                webView.removeCallbacks(timeoutRunnable)\n'
        '                connected = true\n'
        '                connectedToServer = true\n'
        '                runOnUiThread {\n'
        '                    val b = webViewBinding ?: return@runOnUiThread\n'
        '                    if (isOfflineVisible) return@runOnUiThread\n'
        '                    b.loadingStatusText.text = "Cargando catálogo..."\n'
        '                    scheduleRevealIfReady()\n'
        '                    val delayLeft = (minSplashDurationMs - (SystemClock.uptimeMillis() - splashStartedAtMs)).coerceAtLeast(0L)\n'
        '                    b.webView.removeCallbacks(forceRevealRunnable)\n'
        '                    b.webView.postDelayed(forceRevealRunnable, delayLeft + maxPostConnectWaitMs)\n'
        '                }\n'
        '                requestNoBatteryOptimizations(binding.root)\n'
        '            }\n\n'
        '            override fun onErrorReceived() {\n'
        '                handleError()\n'
        '            }\n'
        '        }\n'
        '        externalPlayer = ExternalPlayer(requireContext(), this, requireActivity().activityResultRegistry)\n'
        '    }\n\n'
        '    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {\n'
        '        return FragmentWebviewBinding.inflate(inflater, container, false).also { binding ->\n'
        '            webViewBinding = binding\n'
        '        }.root\n'
        '    }\n\n'
        '    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {\n'
        '        super.onViewCreated(view, savedInstanceState)\n'
        '        val binding = webViewBinding!!\n'
        '        val webView = binding.webView\n\n'
        '        webView.applyWindowInsetsAsMargins()\n'
        '        binding.offlineContainer.applyWindowInsetsAsMargins()\n\n'
        '        if (AndroidVersion.isAtLeastQ) {\n'
        '            @Suppress("MagicNumber")\n'
        '            webView.doOnNextLayout {\n'
        '                val verticalCenter = webView.measuredHeight / 2\n'
        '                val offset = webView.resources.dip(100)\n'
        '                val exclusionWidth = webView.resources.dip(96)\n'
        '                webView.systemGestureExclusionRects = listOf(\n'
        '                    Rect(0, verticalCenter - offset, exclusionWidth, verticalCenter + offset),\n'
        '                )\n'
        '            }\n'
        '        }\n\n'
        '        binding.retryConnectionButton.setOnClickListener {\n'
        '            loadServerUrl()\n'
        '            (activity as? AppCompatActivity)?.let { act ->\n'
        '                SkriFlixUpdater.checkForUpdates(act, force = true)\n'
        '            }\n'
        '        }\n\n'
        '        binding.openWifiSettingsButton.setOnClickListener {\n'
        '            try {\n'
        '                startActivity(Intent(Settings.ACTION_WIFI_SETTINGS))\n'
        '            } catch (_: Exception) {\n'
        '                Toast.makeText(requireContext(), "Abre los ajustes de Wi-Fi en tu dispositivo", Toast.LENGTH_SHORT).show()\n'
        '            }\n'
        '        }\n\n'
        '        binding.offlineDownloadsButton.setOnClickListener {\n'
        '            activityEventHandler.emit(ActivityEvent.OpenDownloads)\n'
        '        }\n\n'
        '        webView.initialize()\n\n'
        '        lifecycleScope.launch {\n'
        '            for (function in webappFunctionChannel) {\n'
        '                webView.evaluateJavascript(function, null)\n'
        '            }\n'
        '        }\n'
        '    }\n\n'
        '    override fun onInterceptBackPressed(): Boolean {\n'
        '        return connected && !isOfflineVisible && webappFunctionChannel.goBack()\n'
        '    }\n\n'
        '    override fun onDestroyView() {\n'
        '        webViewBinding?.let { b ->\n'
        '            b.webView.removeCallbacks(timeoutRunnable)\n'
        '            b.webView.removeCallbacks(revealRunnable)\n'
        '            b.webView.removeCallbacks(forceRevealRunnable)\n'
        '            b.loadingContainer.animate().cancel()\n'
        '        }\n'
        '        super.onDestroyView()\n'
        '        webViewBinding = null\n'
        '    }\n\n'
        '    private fun WebView.initialize() {\n'
        '        if (!appPreferences.ignoreWebViewChecks && isOutdated()) {\n'
        '            showOutdatedWebViewDialog(this)\n'
        '            return\n'
        '        }\n'
        '        webViewClient = jellyfinWebViewClient\n'
        '        webChromeClient = JellyfinWebChromeClient(this@WebViewFragment)\n'
        '        settings.applyDefault()\n'
        '        CookieManager.getInstance().setAcceptCookie(true)\n'
        '        CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)\n'
        '        addJavascriptInterface(NativeInterface(requireContext()) { onWebappUiReady() }, "NativeInterface")\n'
        '        addJavascriptInterface(nativePlayer, "NativePlayer")\n'
        '        addJavascriptInterface(externalPlayer, "ExternalPlayer")\n'
        '        addJavascriptInterface(mediaSegments, "MediaSegments")\n\n'
        '        loadServerUrl()\n'
        '    }\n\n'
        '    private fun loadServerUrl() {\n'
        '        val binding = webViewBinding ?: return\n'
        '        val webView = binding.webView\n'
        '        webView.removeCallbacks(timeoutRunnable)\n'
        '        webView.removeCallbacks(revealRunnable)\n'
        '        webView.removeCallbacks(forceRevealRunnable)\n'
        '        connected = false\n'
        '        connectedToServer = false\n'
        '        webappReadySignaled = false\n'
        '        isOfflineVisible = false\n'
        '        splashStartedAtMs = SystemClock.uptimeMillis()\n\n'
        '        binding.offlineContainer.isVisible = false\n'
        '        binding.loadingContainer.animate().cancel()\n'
        '        binding.loadingContainer.alpha = 1f\n'
        '        binding.loadingContainer.isVisible = true\n'
        '        binding.loadingStatusText.text = "Conectando con SkriFlix..."\n'
        '        binding.splashLogoView.restartAnimation()\n\n'
        '        webView.visibility = View.INVISIBLE\n'
        '        webView.stopLoading()\n'
        '        val gateToken = BuildConfig.SKRIFLIX_GATE_TOKEN\n'
        '        val gateHeaders = if (gateToken.isNotEmpty()) mapOf("X-SkriFlix-Client" to gateToken) else emptyMap()\n'
        '        webView.loadUrl("${server.hostname.trimEnd(\'/\')}/", gateHeaders)\n'
        '        webView.postDelayed(timeoutRunnable, Constants.INITIAL_CONNECTION_TIMEOUT)\n'
        '    }\n\n'
        '    private fun onWebappUiReady() {\n'
        '        webappReadySignaled = true\n'
        '        runOnUiThread {\n'
        '            scheduleRevealIfReady()\n'
        '        }\n'
        '    }\n\n'
        '    private fun scheduleRevealIfReady() {\n'
        '        val binding = webViewBinding ?: return\n'
        '        if (!connectedToServer || !webappReadySignaled || isOfflineVisible) return\n'
        '        binding.webView.removeCallbacks(revealRunnable)\n'
        '        val elapsed = SystemClock.uptimeMillis() - splashStartedAtMs\n'
        '        val remaining = (minSplashDurationMs - elapsed).coerceAtLeast(0L)\n'
        '        if (remaining == 0L) {\n'
        '            revealWebViewNow()\n'
        '        } else {\n'
        '            binding.webView.postDelayed(revealRunnable, remaining)\n'
        '        }\n'
        '    }\n\n'
        '    private fun revealWebViewNow() {\n'
        '        val binding = webViewBinding ?: return\n'
        '        if (isOfflineVisible) return\n'
        '        binding.webView.removeCallbacks(revealRunnable)\n'
        '        binding.webView.removeCallbacks(forceRevealRunnable)\n'
        '        binding.loadingContainer.animate().cancel()\n'
        '        binding.loadingContainer.animate()\n'
        '            .alpha(0f)\n'
        '            .setDuration(300L)\n'
        '            .withEndAction {\n'
        '                webViewBinding?.loadingContainer?.apply {\n'
        '                    isVisible = false\n'
        '                    alpha = 1f\n'
        '                }\n'
        '            }\n'
        '            .start()\n'
        '        binding.webView.fadeIn()\n'
        '    }\n\n'
        '    private fun showOutdatedWebViewDialog(webView: WebView) {\n'
        '        AlertDialog.Builder(requireContext()).apply {\n'
        '            setTitle(R.string.dialog_web_view_outdated)\n'
        '            setMessage(R.string.dialog_web_view_outdated_message)\n'
        '            setCancelable(false)\n\n'
        '            val webViewPackage = WebViewCompat.getCurrentWebViewPackage(context)\n'
        '            if (webViewPackage != null) {\n'
        '                val marketUri = Uri.Builder().apply {\n'
        '                    scheme("market")\n'
        '                    authority("details")\n'
        '                    appendQueryParameter("id", webViewPackage.packageName)\n'
        '                }.build()\n'
        '                val referrerUri = Uri.Builder().apply {\n'
        '                    scheme("android-app")\n'
        '                    authority(context.packageName)\n'
        '                }.build()\n\n'
        '                val marketIntent = Intent(Intent.ACTION_VIEW).apply {\n'
        '                    data = marketUri\n'
        '                    putExtra(Intent.EXTRA_REFERRER, referrerUri)\n'
        '                }\n'
        '                if (marketIntent.resolveActivity(context.packageManager) != null) {\n'
        '                    setNegativeButton(R.string.dialog_button_check_for_updates) { _, _ ->\n'
        '                        startActivity(marketIntent)\n'
        '                        requireActivity().finishAfterTransition()\n'
        '                    }\n'
        '                }\n'
        '            }\n'
        '            if (AndroidVersion.isAtLeastN) {\n'
        '                setPositiveButton(R.string.dialog_button_open_settings) { _, _ ->\n'
        '                    startActivity(Intent(Settings.ACTION_WEBVIEW_SETTINGS))\n'
        '                    Toast.makeText(context, R.string.toast_reopen_after_change, Toast.LENGTH_LONG).show()\n'
        '                    requireActivity().finishAfterTransition()\n'
        '                }\n'
        '            }\n'
        '            setNeutralButton(R.string.dialog_button_ignore) { _, _ ->\n'
        '                appPreferences.ignoreWebViewChecks = true\n'
        '                webView.initialize()\n'
        '            }\n'
        '        }.show()\n'
        '    }\n\n'
        '    private fun handleError() {\n'
        '        connected = false\n'
        '        connectedToServer = false\n'
        '        runOnUiThread {\n'
        '            val binding = webViewBinding ?: return@runOnUiThread\n'
        '            isOfflineVisible = true\n'
        '            binding.webView.removeCallbacks(timeoutRunnable)\n'
        '            binding.webView.removeCallbacks(revealRunnable)\n'
        '            binding.webView.removeCallbacks(forceRevealRunnable)\n'
        '            binding.webView.stopLoading()\n'
        '            binding.webView.visibility = View.INVISIBLE\n'
        '            binding.loadingContainer.animate().cancel()\n'
        '            binding.loadingContainer.isVisible = false\n'
        '            binding.loadingContainer.alpha = 1f\n'
        '            binding.offlineContainer.isVisible = true\n'
        '            binding.offlineLogoView.restartAnimation()\n'
        '        }\n'
        '    }\n\n'
        '    override fun onShowFileChooser(intent: Intent, filePathCallback: ValueCallback<Array<Uri>>) {\n'
        '        fileChooserCallback = filePathCallback\n'
        '        fileChooserActivityLauncher.launch(intent)\n'
        '    }\n'
        '}\n',
        encoding="utf-8",
    )

    # 3. JellyfinWebViewClient.kt: avoid spurious HTTP 401/403 redirect errors killing login page; catch 404/5xx
    jwc_path = ROOT / "app/src/main/java/org/jellyfin/mobile/webapp/JellyfinWebViewClient.kt"
    jwc_txt = jwc_path.read_text(encoding="utf-8")
    old_http_err = "        if (request.isForMainFrame) onErrorReceived()"
    new_http_err = "        if (request.isForMainFrame && (errorResponse.statusCode >= 500 || errorResponse.statusCode == 404)) onErrorReceived()"
    assert old_http_err in jwc_txt, "JellyfinWebViewClient.onReceivedHttpError anchor not found"
    jwc_path.write_text(jwc_txt.replace(old_http_err, new_http_err, 1), encoding="utf-8")
    print("[ok] WebView animated splash & offline UI patched")


def install_updater():
    dst_kt = ROOT / "app/src/main/java/org/jellyfin/mobile/utils/SkriFlixUpdater.kt"
    shutil.copy2(SKRI_DIR / "SkriFlixUpdater.kt", dst_kt)

    paths_xml = ROOT / "app/src/main/res/xml/skriflix_file_paths.xml"
    paths_xml.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<paths>\n'
        '    <cache-path name="updates" path="updates/" />\n'
        '</paths>\n',
        encoding="utf-8",
    )

    manifest_path = ROOT / "app/src/main/AndroidManifest.xml"
    mtxt = manifest_path.read_text(encoding="utf-8")
    if "REQUEST_INSTALL_PACKAGES" not in mtxt:
        mtxt = mtxt.replace(
            '<uses-permission android:name="android.permission.INTERNET" />',
            '<uses-permission android:name="android.permission.INTERNET" />\n'
            '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />',
            1,
        )
    if "apk-updater" not in mtxt:
        provider_xml = (
            '        <provider\n'
            '            android:name="androidx.core.content.FileProvider"\n'
            '            android:authorities="${applicationId}.apk-updater"\n'
            '            android:exported="false"\n'
            '            android:grantUriPermissions="true">\n'
            '            <meta-data\n'
            '                android:name="android.support.FILE_PROVIDER_PATHS"\n'
            '                android:resource="@xml/skriflix_file_paths" />\n'
            '        </provider>\n'
        )
        mtxt = mtxt.replace("    </application>", provider_xml + "    </application>", 1)
    manifest_path.write_text(mtxt, encoding="utf-8")

    ma = ROOT / "app/src/main/java/org/jellyfin/mobile/MainActivity.kt"
    matxt = ma.read_text(encoding="utf-8")
    if "SkriFlixUpdater.checkForUpdates" not in matxt:
        target = "        chromecast.initializePlugin(this)"
        assert target in matxt, "MainActivity anchor not found"
        matxt = matxt.replace(
            target,
            target + "\n\n        // Check local LAN server for SkriFlix APK updates\n        org.jellyfin.mobile.utils.SkriFlixUpdater.checkForUpdates(this)",
            1,
        )
        ma.write_text(matxt, encoding="utf-8")
    print("[ok] In-app local updater installed")


def generate_icons():
    assert LOGO_PATH.is_file(), f"Missing {LOGO_PATH}"
    src = Image.open(LOGO_PATH).convert("RGBA")

    for rel in [
        "app/src/main/res/drawable/ic_launcher_foreground.xml",
        "app/src/main/res/drawable/ic_splash.xml",
        "app/src/main/res/drawable/app_logo.xml",
        "app/src/debug/res/drawable/ic_launcher_foreground.xml",
        "app/src/debug/res/drawable/app_logo.xml",
    ]:
        p = ROOT / rel
        if p.exists():
            p.unlink()

    def make_square(size, scale=0.78):
        canvas = Image.new("RGBA", (size, size), BG_COLOR)
        logo_dim = int(size * scale)
        resized = src.resize((logo_dim, logo_dim), Image.Resampling.LANCZOS)
        off = ((size - logo_dim) // 2, (size - logo_dim) // 2)
        canvas.paste(resized, off, resized)
        return canvas

    def make_round(size):
        sq = make_square(size, scale=0.74)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(sq, (0, 0), mask)
        return out

    densities = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    res_dir = ROOT / "app/src/main/res"
    for folder, px in densities.items():
        d = res_dir / folder
        d.mkdir(parents=True, exist_ok=True)
        make_square(px).save(d / "ic_launcher.png", "PNG")
        make_round(px).save(d / "ic_launcher_round.png", "PNG")

    nodpi = res_dir / "drawable-nodpi"
    nodpi.mkdir(parents=True, exist_ok=True)

    fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    fg_logo = src.resize((256, 256), Image.Resampling.LANCZOS)
    fg.paste(fg_logo, ((432 - 256) // 2, (432 - 256) // 2), fg_logo)
    fg.save(nodpi / "ic_launcher_foreground.png", "PNG")

    splash = Image.new("RGBA", (288, 288), (0, 0, 0, 0))
    sp_logo = src.resize((220, 220), Image.Resampling.LANCZOS)
    splash.paste(sp_logo, ((288 - 220) // 2, (288 - 220) // 2), sp_logo)
    splash.save(nodpi / "ic_splash.png", "PNG")

    header = Image.new("RGBA", (288, 144), (0, 0, 0, 0))
    hd_logo = src.resize((132, 132), Image.Resampling.LANCZOS)
    header.paste(hd_logo, ((288 - 132) // 2, 6), hd_logo)
    header.save(nodpi / "app_logo.png", "PNG")
    print("[ok] Icons and splash generated")


def patch_gate_headers():
    app_module = ROOT / "app/src/main/java/org/jellyfin/mobile/app/AppModule.kt"
    am = app_module.read_text(encoding="utf-8")

    am = am.replace(
        "import okhttp3.OkHttpClient\n",
        "import coil3.network.okhttp.OkHttpNetworkFetcherFactory\nimport okhttp3.OkHttpClient\nimport org.jellyfin.mobile.BuildConfig\n",
        1,
    )
    old_ts = "private const val TS_SEARCH_PACKETS = 1800\n"
    assert old_ts in am, "AppModule TS_SEARCH_PACKETS anchor not found"
    am = am.replace(
        old_ts,
        old_ts + 'private val SKRIFLIX_GATE_HOSTS = setOf("10.25.60.16", "skriflix.net")\n',
        1,
    )

    old_ok = "    single { OkHttpClient() }\n"
    assert old_ok in am, "AppModule OkHttpClient anchor not found"
    am = am.replace(
        old_ok,
        "    single {\n"
        "        OkHttpClient.Builder()\n"
        "            .addInterceptor { chain ->\n"
        "                val request = chain.request()\n"
        "                val token = BuildConfig.SKRIFLIX_GATE_TOKEN\n"
        "                if (token.isNotEmpty() && request.url.host in SKRIFLIX_GATE_HOSTS) {\n"
        '                    chain.proceed(request.newBuilder().header("X-SkriFlix-Client", token).build())\n'
        "                } else {\n"
        "                    chain.proceed(request)\n"
        "                }\n"
        "            }\n"
        "            .build()\n"
        "    }\n",
        1,
    )

    old_img = "    single { ImageLoader(androidApplication()) }\n"
    assert old_img in am, "AppModule ImageLoader anchor not found"
    am = am.replace(
        old_img,
        "    single {\n"
        "        val gateClient: OkHttpClient = get()\n"
        "        ImageLoader.Builder(androidApplication())\n"
        "            .components {\n"
        "                add(OkHttpNetworkFetcherFactory(callFactory = { gateClient }))\n"
        "            }\n"
        "            .build()\n"
        "    }\n",
        1,
    )

    old_ds = '                dataSpec.withRequestHeaders(hashMapOf("Authorization" to authorizationHeaderString))\n'
    assert old_ds in am, "AppModule ExoPlayer header anchor not found"
    old_bdf = '        val baseDataSourceFactory = DefaultHttpDataSource.Factory().apply {\n            setUserAgent(Util.getUserAgent(context, Constants.APP_INFO_NAME))\n        }\n'
    assert old_bdf in am, "AppModule DefaultHttpDataSource anchor not found"
    am = am.replace(
        old_bdf,
        '        val baseDataSourceFactory = DefaultHttpDataSource.Factory().apply {\n'
        '            setUserAgent(Util.getUserAgent(context, Constants.APP_INFO_NAME))\n'
        '            val token = BuildConfig.SKRIFLIX_GATE_TOKEN\n'
        '            if (token.isNotEmpty()) {\n'
        '                setDefaultRequestProperties(mapOf("X-SkriFlix-Client" to token))\n'
        '            }\n'
        '        }\n',
        1,
    )
    am = am.replace(
        old_ds,
        '                val requestHeaders = hashMapOf("Authorization" to authorizationHeaderString)\n'
        "                val gateToken = BuildConfig.SKRIFLIX_GATE_TOKEN\n"
        '                if (gateToken.isNotEmpty()) requestHeaders["X-SkriFlix-Client"] = gateToken\n'
        "                dataSpec.withRequestHeaders(requestHeaders)\n",
        1,
    )
    app_module.write_text(am, encoding="utf-8")

    api_module = ROOT / "app/src/main/java/org/jellyfin/mobile/app/ApiModule.kt"
    apm = api_module.read_text(encoding="utf-8")
    apm = apm.replace(
        "import org.jellyfin.mobile.utils.Constants\n",
        "import okhttp3.OkHttpClient\nimport org.jellyfin.mobile.utils.Constants\nimport org.jellyfin.sdk.api.okhttp.OkHttpFactory\n",
        1,
    )
    old_cj = (
        "    single {\n"
        "        createJellyfin {\n"
        "            context = androidContext()\n"
        "            clientInfo = ClientInfo(name = Constants.APP_INFO_NAME, version = Constants.APP_INFO_VERSION)\n"
        "        }\n"
        "    }\n"
    )
    assert old_cj in apm, "ApiModule createJellyfin anchor not found"
    apm = apm.replace(
        old_cj,
        "    single {\n"
        "        val gateFactory = OkHttpFactory(base = get<OkHttpClient>())\n"
        "        createJellyfin {\n"
        "            context = androidContext()\n"
        "            clientInfo = ClientInfo(name = Constants.APP_INFO_NAME, version = Constants.APP_INFO_VERSION)\n"
        "            apiClientFactory = gateFactory\n"
        "            socketConnectionFactory = gateFactory\n"
        "        }\n"
        "    }\n",
        1,
    )
    api_module.write_text(apm, encoding="utf-8")
    print("[ok] SkriFlix gate header wired into OkHttp, ApiClient, WebSocket, Coil & ExoPlayer")


if __name__ == "__main__":
    patch_build_gradle()
    patch_constants()
    patch_strings_and_colors()
    install_skriflix_ui()
    patch_webapp_assets()
    patch_single_server_lock()
    patch_webview_splash_and_offline()
    install_updater()
    patch_gate_headers()
    generate_icons()
    print("[DONE] SkriFlix branding, animated splash & single-server lock applied cleanly")
