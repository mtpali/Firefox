"""Validate a signed, ARM64-only Black 5 debug build."""
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from verify_black import inspect
from verify_black3 import require
from verify_black4 import four


def verify(apk, version=5):
    inspect(apk, version=version)
    four(apk, version=version)
    aapt = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0/aapt2"
    manifest = subprocess.check_output([aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk], text=True)
    require("android.app.shortcuts" not in manifest, "Static long-press actions still registered")
    resources = subprocess.check_output([aapt, "dump", "resources", apk], text=True)
    for name in ("parts", "cancel", "group_profiles", "group_browser", "group_phone", "group_backup", "group_downloads"):
        require("string/black_" + name in resources, name)
    require("string/black_speed" not in resources, "Stale speed setting")
    needed = {b"/BlackGroups;", b"/BlackRanges;", b"BlackRange", b"black_cancel", b"black_parts"}
    with zipfile.ZipFile(apk) as z:
        require("res/xml/shortcuts.xml" not in z.namelist(), "Stale shortcuts")
        for path in z.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                dex = z.read(path)
                require(b"/BlackPace;" not in dex and b"/BlackTail;" not in dex, "Legacy transfer code")
                needed = {x for x in needed if x not in dex}
    require(not needed, f"Missing code or resources {needed}")
    print(f"Black {version} settings, download engine and long-press menu checks passed")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
