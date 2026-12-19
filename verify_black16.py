"""Verify the optimized stable ARM64 build, including compact shortcuts, Lens, media and profile controls."""
from argparse import ArgumentParser
from io import BytesIO
import os
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
from zipfile import ZipFile
from verify_black8 import verify

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--cert")
    args = parser.parse_args()
    verify(args.apk, args.cert, version=16)
    aapt = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0/aapt2"
    resources = subprocess.check_output([aapt, "dump", "resources", args.apk])
    if b"string/homepage_shortcuts_popular_sites" in resources:
        raise ValueError("Unexpected suggested-site label in resources")
    for key in ("shelf_launch", "shelf_group", "shelf_move", "shelf_stars", "shelf_search"):
        if ("string/" + key).encode() not in resources:
            raise ValueError("Missing organizer resource " + key)
    for key in ("black_full_save", "black_full_load", "black_previous", "black_merge", "black_replace",
                "shelf_position", "shelf_reset_title", "shelf_close_search", "lens_search_content_description",
                "context_menu_open_image_with_google_lens", "search_settings_google_lens_title"):
        if ("string/" + key).encode() not in resources:
            raise ValueError("Missing home or Lens resource " + key)
    manifest = subprocess.check_output([aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", args.apk])
    for key in (b"LensCameraActivity", b"com.firefoxblack.browser.stable.lens.fileprovider", b"android.permission.CAMERA"):
        if key not in manifest:
            raise ValueError(f"Missing Lens component {key}")
    markers = {b'requestAutofill', b'requestAppCode', b'addChildCount', b'namedAppCode', b'SMS verification code', b'setMaxTextLength', b'previous-profile.fblack', b'firefox-full-', b'fenix.contextmenu.open_with_google_lens', b'home.shortcutShelf.v1', b'mozilla.components.feature.pwa.VIEW_PWA', b'cleanup.', b'black_profiles', b'black_profile_catalog', b'shared_prefs', b'.xml.bak'}
    with ZipFile(args.apk) as archive:
        for path in archive.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                dex = archive.read(path)
                markers = {key for key in markers if key not in dex}
    if markers:
        raise ValueError(f"Missing profile or shortcut markers: {markers}")
    print("Release 16 backup, category, profile, shortcut and Lens markers verified")
    root = Path(__file__).resolve().parent
    with TemporaryDirectory() as work, ZipFile(args.apk) as apk:
        with ZipFile(BytesIO(apk.read("assets/omni.ja"))) as engine:
            for name in ("actors/GeckoViewAutoFillChild.sys.mjs", "actors/GeckoViewAutoFillParent.sys.mjs",
                         "modules/GeckoViewAutofill.sys.mjs"):
                engine.extract(name, work)
        subprocess.run(["node", root / "test_autofill_windows.cjs", work], check=True)
        subprocess.run(["node", root / "test_pwa_otp.cjs",
                        Path(work) / "actors/GeckoViewAutoFillChild.sys.mjs"], check=True)
    print("Release 16 packaged window and code-field tests passed")
