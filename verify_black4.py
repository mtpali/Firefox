"""Black 4 packaging and upgrade checks. Requires two APKs and previous primary."""
import os
from pathlib import Path
import subprocess
import sys
import zipfile
from verify_black3 import verify, require
from verify_pair import pair


def four(apk):
    verify(apk)
    tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0"
    def dump(*args):
        return subprocess.check_output([tools / "aapt2", "dump", *args, apk], text=True)
    info = dump("badging")
    require("versionCode='4'" in info and "versionName='162.0.1-black.4'" in info, "Wrong build")
    xml = dump("xmltree", "--file", "res/xml/home_preferences.xml")
    require('"black_home_list"' in xml, "Missing Home list option")
    resources = dump("resources")
    for key in ["black_pin_export", "black_pin_import", "black_profiles", "black_list"]:
        require("string/" + key in resources, key)
    wanted = {b"/LauncherPins;", b"/LauncherLinks;", b"/ProfileSpace;", b"/ProfileContext;",
              b"/BlackProfiles;", b"phone-home.fblack", b"getPinnedShortcuts", b"black_profiles",
              b"black_home_list", b"requestPinShortcut"}
    with zipfile.ZipFile(apk) as z:
        for path in z.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                data = z.read(path)
                wanted = {k for k in wanted if k not in data}
    require(not wanted, f"Missing feature code: {wanted}")
    print(apk.name, "Black 4 profile, launcher links, homepage resources and build metadata passed")


if __name__ == "__main__":
    first, second, previous = map(Path, sys.argv[1:])
    pair(first, second, previous)
    four(first)
    four(second)
