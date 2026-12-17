"""Inspect final signed arm64 APK. Run with ANDROID_HOME set."""
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from verify_black3 import require
from verify_black5 import verify


def six(apk):
    verify(apk, version=6)
    aapt = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0/aapt2"
    resources = subprocess.check_output([aapt, "dump", "resources", apk], text=True)
    for name in ("order", "done", "move_up", "move_down", "reset_order", "order_pick", "order_drop"):
        require("string/black_" + name in resources, name)
    badging = subprocess.check_output([aapt, "dump", "badging", apk], text=True)
    labels = [line for line in badging.splitlines() if line.startswith("application-label")]
    require(labels and all(line.endswith(":'firefox'") for line in labels), f"Unexpected labels {labels}")
    needed = {b"/PinnedOrder;", b"/BlackHome;", b"home.pinOrder", b"black_reset_order",
              b"black_move_down", b"black_move_up", b"installSection", b"TopSiteFavicon"}
    with zipfile.ZipFile(apk) as z:
        for path in z.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                dex = z.read(path)
                needed = {x for x in needed if x not in dex}
    require(not needed, f"Missing code or resources {needed}")
    print("firefox label, ordering, favicons and settings section checks passed")


if __name__ == "__main__":
    six(Path(sys.argv[1]))
