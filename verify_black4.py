"""Black 4 package checks. Optionally check companion signed by same key."""
import os
from pathlib import Path
import subprocess
import sys
import zipfile
from verify_black3 import verify, require
from verify_pair import pair
from verify_black import inspect


def four(apk, version=4):
    verify(apk, b"BlackRanges;" if version == 5 else b"BlackTail;")
    tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0"
    def dump(*args):
        return subprocess.check_output([tools / "aapt2", "dump", *args, apk], text=True)
    info = dump("badging")
    require(f"versionCode='{version}'" in info and f"versionName='162.0.1-black.{version}'" in info, "Wrong build")
    xml = dump("xmltree", "--file", "res/xml/home_preferences.xml")
    require('"black_home_list"' in xml, "Missing Home list option")
    resources = dump("resources")
    for key in ["black_pin_export", "black_pin_import", "black_profiles", "black_list", "black_pin_migrate", "black_options_save", "black_options_load"]:
        require("string/" + key in resources, key)
    wanted = {b"/LauncherPins;", b"/LauncherLinks;", b"/ProfileSpace;", b"/ProfileContext;",
              b"/BlackProfiles;", b"phone-home.fblack", b"getPinnedShortcuts", b"black_profiles",
              b"black_home_list", b"requestPinShortcut", b"/PortablePreferences;", b"settings.fblack"}
    with zipfile.ZipFile(apk) as z:
        for path in z.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                data = z.read(path)
                wanted = {k for k in wanted if k not in data}
    require(not wanted, f"Missing feature code: {wanted}")
    print(apk.name, f"Black {version} profile, launcher links, homepage resources and build metadata passed")


if __name__ == "__main__":
    apks = list(map(Path, sys.argv[1:]))
    if len(apks) == 1:
        inspect(apks[0], legacy=True)
    elif len(apks) == 2:
        pair(*apks)
    else:
        raise SystemExit("usage: verify_black4.py MAIN.apk [COMPANION.apk]")
    for apk in apks:
        four(apk)
