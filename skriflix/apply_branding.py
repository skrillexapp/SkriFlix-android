#!/usr/bin/env python3
import os
import re
import shutil
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(".").resolve()
SKRI_DIR = ROOT / "skriflix"
LOGO_PATH = SKRI_DIR / "logo.png"

APP_ID = "net.skriflix.app"
APP_NAME = "SkriFlix"
APP_INFO_NAME = "SkriFlix Android"
SERVER_URL = "http://10.25.60.16:8096"
BG_COLOR = (9, 13, 22, 255)  # #090d16

def patch_build_gradle():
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

    txt, _ = re.subn(
        r'base\.archivesName\.set\("[^"]*"\)',
        'base.archivesName.set("SkriFlix-v${project.getVersionName()}")',
        txt,
    )
    gradle_path.write_text(txt, encoding="utf-8")
    print("[ok] app/build.gradle.kts patched")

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

def patch_default_server():
    mvm = ROOT / "app/src/main/java/org/jellyfin/mobile/MainViewModel.kt"
    txt = mvm.read_text(encoding="utf-8")
    old = (
        "    private suspend fun refreshServer() {\n"
        "        val serverEntity = apiClientController.loadSavedServer()\n"
        "        _serverState.value = serverEntity?.let { entity -> ServerState.Available(entity) } ?: ServerState.Unset\n"
        "    }"
    )
    new = (
        "    private suspend fun refreshServer() {\n"
        "        var serverEntity = apiClientController.loadSavedServer()\n"
        "        if (serverEntity == null) {\n"
        f'            apiClientController.setupServer("{SERVER_URL}")\n'
        "            serverEntity = apiClientController.loadSavedServer()\n"
        "        }\n"
        "        _serverState.value = serverEntity?.let { entity -> ServerState.Available(entity) } ?: ServerState.Unset\n"
        "    }"
    )
    assert old in txt, "MainViewModel.refreshServer block not found"
    mvm.write_text(txt.replace(old, new, 1), encoding="utf-8")

    sel = ROOT / "app/src/main/java/org/jellyfin/mobile/ui/screens/connect/ServerSelection.kt"
    stxt = sel.read_text(encoding="utf-8")
    stxt, n = re.subn(
        r'var hostname by remember \{ mutableStateOf\(""\) \}',
        f'var hostname by remember {{ mutableStateOf("{SERVER_URL}") }}',
        stxt,
        count=1,
    )
    assert n == 1, "ServerSelection hostname init not found"
    sel.write_text(stxt, encoding="utf-8")
    print("[ok] Default server preconfigured to", SERVER_URL)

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

    # Remove vector drawables that would shadow or collide with PNG brand assets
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

    # Adaptive icon foreground (432x432 transparent, 66% safe zone)
    fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    fg_logo = src.resize((256, 256), Image.Resampling.LANCZOS)
    fg.paste(fg_logo, ((432 - 256) // 2, (432 - 256) // 2), fg_logo)
    fg.save(nodpi / "ic_launcher_foreground.png", "PNG")

    # Splash icon (288x288)
    splash = Image.new("RGBA", (288, 288), (0, 0, 0, 0))
    sp_logo = src.resize((220, 220), Image.Resampling.LANCZOS)
    splash.paste(sp_logo, ((288 - 220) // 2, (288 - 220) // 2), sp_logo)
    splash.save(nodpi / "ic_splash.png", "PNG")

    # Connect screen header logo (288x144 centered emblem)
    header = Image.new("RGBA", (288, 144), (0, 0, 0, 0))
    hd_logo = src.resize((132, 132), Image.Resampling.LANCZOS)
    header.paste(hd_logo, ((288 - 132) // 2, 6), hd_logo)
    header.save(nodpi / "app_logo.png", "PNG")
    print("[ok] Icons and splash generated")

if __name__ == "__main__":
    patch_build_gradle()
    patch_constants()
    patch_strings_and_colors()
    patch_default_server()
    install_updater()
    generate_icons()
    print("[DONE] SkriFlix branding applied cleanly")
