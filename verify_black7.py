"""Checks on the signed, optimized, standalone Firefox 7 package."""
import argparse
import io
import os
from pathlib import Path
import re
import subprocess
import zipfile

from verify_black import inspect
from verify_black3 import require


def verify_release(apk, expected_cert=None, version=7):
    tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0"
    inspect(apk, version=version, release=True)
    def dump(*args):
        return subprocess.check_output([tools / "aapt2", "dump", *args, apk], text=True)
    info = dump("badging")
    manifest = dump("xmltree", "--file", "AndroidManifest.xml")
    require(f"versionCode='{version}'" in info and f"versionName='162.0.1-black.{version}'" in info, "Wrong version")
    require("minSdkVersion:'26'" in info, "Minimum Android API changed")
    require("application-debuggable" not in info, "Debug package")
    for attr in ("testOnly", "debuggable", "allowBackup"):
        require(not re.search(r"android:" + attr + r"\([^)]*\)=true", manifest), attr)
    for perm in ("READ_SMS", "RECEIVE_SMS", "SEND_SMS"):
        require("android.permission." + perm not in manifest, perm)
    for label in ("application-label:'firefox'", "application-label-fa:'firefox'"):
        require(label in info, label)
    require("android.app.shortcuts" not in manifest, "Static launch shortcuts remain")
    sig = subprocess.check_output([tools / "apksigner", "verify", "--verbose", "--print-certs", apk], text=True)
    for scheme in ("v2", "v3"):
        require(re.search("Verified using " + scheme + " .*: true", sig), scheme)
    fingerprints = set(re.findall(r"certificate SHA-256 digest: ([0-9a-f]{64})", sig))
    require(len(fingerprints) == 1, "Unexpected certificate count")
    cert = fingerprints.pop()
    if expected_cert:
        require(cert == expected_cert.lower().replace(":", ""), "Unexpected signing key")
    print("Signing certificate SHA-256", cert)
    with zipfile.ZipFile(apk) as z:
        require(z.testzip() is None, "APK CRC mismatch")
        require(len(z.namelist()) == len(set(z.namelist())), "Duplicate path in APK")
        for name in z.namelist():
            require(not name.endswith((".keystore", ".jks", ".p12")), "Keystore in APK")
        with zipfile.ZipFile(io.BytesIO(z.read("assets/omni.ja"))) as engine:
            actor = engine.read("actors/GeckoViewAutoFillChild.sys.mjs")
            for token in (b"one-time-code", b"element.isConnected", b"isSecureContext"):
                require(token in actor, token)
            require(b"blackTimeZone" in engine.read("modules/GeckoViewSettings.sys.mjs"), "Time zone")
        # R8 may inline methods and obfuscate class names. Check the feature keys.
        wanted = {b"home.pinOrder", b"black_tools", b"smsOTPCode", b"black_profile_catalog",
                  b"phone-home.fblack", b"black.userAgent"}
        for name in z.namelist():
            if name.startswith("classes") and name.endswith(".dex"):
                dex = z.read(name)
                require(b"Landroidx/compose/ui/tooling/ComposeViewAdapter;" not in dex, "Compose preview tooling")
                wanted = {part for part in wanted if part not in dex}
        require(not wanted, f"Missing feature keys {wanted}")
    print("Release metadata, ARM64, signature, PWA, profiles, shortcuts and SMS permissions passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--cert", help="Expected signing certificate SHA-256")
    args = parser.parse_args()
    verify_release(args.apk, args.cert)
