"""Static Android package checks. These cannot prove runtime storage isolation."""
import os
from pathlib import Path
import re
import subprocess
import sys
from verify_black import inspect


def pair(primary, secondary, previous=None):
    tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0"

    def signer(apk):
        result = subprocess.check_output([tools / "apksigner", "verify", "--print-certs", apk], text=True)
        hashes = set(re.findall("certificate SHA-256 digest: ([0-9a-f]+)", result))
        if len(hashes) != 1:
            raise ValueError("Expected exactly one signing certificate")
        return hashes.pop()

    def authorities(apk):
        manifest = subprocess.check_output(
            [tools / "aapt2", "dump", "xmltree", "--file", "AndroidManifest.xml", apk], text=True
        )
        return set(re.findall(r'android:authorities\([^)]*\)="([^"]+)"', manifest))

    inspect(primary)
    inspect(secondary, second=True)
    if authorities(primary) & authorities(secondary):
        raise ValueError("Overlapping provider authorities")
    cert = signer(primary)
    if signer(secondary) != cert or (previous and signer(previous) != cert):
        raise ValueError("Different signers")
    print("Separate authorities, same certificate:", cert)


if __name__ == "__main__":
    pair(*map(Path, sys.argv[1:]))
