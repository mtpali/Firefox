"""Check private Android release continuity before testing an in-place installation.

No signing key needed. The pinned certificate represents the first stable release.
A changing source revision must never automatically replace that identity.
"""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess

from baseline import verify_arm64

PACKAGE = "com.firefoxblack.browser.stable"
SIGNER = "fe226e22b7be5b8a29ab27d73613633b00729882b886edceaa5643481e061b50"


@dataclass(frozen=True)
class Release:
    package: str
    code: int
    cert: str
    debuggable: bool


def read(apk, tools):
    verify_arm64(apk)
    info = subprocess.check_output([tools / "aapt2", "dump", "badging", apk], text=True)
    package = re.search(r"^package: name='([^']+)' versionCode='([0-9]+)'", info, re.M)
    if not package:
        raise ValueError(f"{apk}: package information unavailable")
    signed = subprocess.check_output(
        [tools / "apksigner", "verify", "--verbose", "--print-certs", apk], text=True
    )
    certs = set(re.findall(r"certificate SHA-256 digest: ([0-9a-f]{64})", signed))
    if len(certs) != 1:
        raise ValueError(f"{apk}: ambiguous or missing signing certificate")
    for scheme in ("v2", "v3"):
        if not re.search("Verified using " + scheme + " .*: true", signed):
            raise ValueError(f"{apk}: missing signature {scheme}")
    subprocess.run([tools / "zipalign", "-c", "-P", "16", "4", apk], check=True)
    return Release(package[1], int(package[2]), certs.pop(), "application-debuggable" in info)


def validate(release):
    if release.package != PACKAGE:
        raise ValueError("This is not the independent stable application ID")
    if release.cert != SIGNER:
        raise ValueError("The signing certificate differs from the original stable certificate")
    if release.debuggable or release.code < 7:
        raise ValueError("Not a stable release")


def check(previous, candidate):
    validate(previous)
    validate(candidate)
    if candidate.code <= previous.code:
        raise ValueError("Increase versionCode relative to the installed release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, help="Android SDK build-tools directory")
    args = parser.parse_args()
    tools = args.tools or Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0"
    old = read(args.previous, tools)
    new = read(args.candidate, tools)
    check(old, new)
    print(f"{PACKAGE} {old.code} -> {new.code}: signature, ABI, alignment and identity checks passed.")
    print("Verify installation and profile data on a test device before distribution.")
