"""Inspect the actual payload so stale builds cannot pass based on source alone."""
import io
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from verify_pair import pair


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(apk, transfer=b"BlackTail;"):
    aapt = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0/aapt2"
    def xml(path):
        return subprocess.check_output([aapt, "dump", "xmltree", "--file", path, apk], text=True)
    manifest = xml("AndroidManifest.xml")
    for perm in ("READ_SMS", "RECEIVE_SMS", "SEND_SMS"):
        require("android.permission." + perm not in manifest, perm)
    mark = xml("res/drawable/black_mark.xml")
    require("#ffffffff" in mark and "M80.22,45.46" in mark, "Wrong monochrome mark")
    with zipfile.ZipFile(apk) as z:
        require(z.testzip() is None, "APK CRC mismatch")
        icon = next(n for n in z.namelist() if n.endswith("/black_launcher.xml"))
        require("@0x0106000c" in xml(icon), "Launcher background must use android:color/black")
        for path in ["res/xml/remote_improvements_preferences.xml", "res/layout/settings_https_only.xml"]:
            require(path not in z.namelist(), path)
        with zipfile.ZipFile(io.BytesIO(z.read("assets/omni.ja"))) as engine:
            require(b"blackTimeZone" in engine.read("modules/GeckoViewSettings.sys.mjs"), "Time zone missing")
            require(b"one-time-code" in engine.read("actors/GeckoViewAutoFillChild.sys.mjs"), "OTP missing")
        wanted = {b"BlackTools;", transfer, b"ShortcutArchive;", b"smsOTPCode",
                  b"layout.forms.reveal-password-button.enabled", b"blackTimeZone"}
        removed = {b"RemoteImprovementsFragment;", b"HttpsOnlyFragment;", b"PageSummariesSettingsFragment;",
                   b"WordmarkAndLogoKt;", b"PageSummariesSettingsSearchProvider;"}
        for name in z.namelist():
            if name.startswith("classes") and name.endswith(".dex"):
                dex = z.read(name)
                wanted = {k for k in wanted if k not in dex}
                for token in removed:
                    require(token not in dex, "Stale class: " + token.decode())
        require(not wanted, f"Missing implementations: {wanted}")
    print(apk.name, "payload, removed classes, launcher, engine and SMS permission checks passed")


if __name__ == "__main__":
    first, second = map(Path, sys.argv[1:])
    pair(first, second)
    for item in (first, second):
        verify(item)
