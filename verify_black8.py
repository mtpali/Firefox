"""Release 8-specific checks in addition to the stable APK invariants."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
from verify_black7 import verify_release, require

def verify(apk, cert=None, version=8):
    verify_release(apk, cert, version=version)
    with ZipFile(apk) as z:
        prefix = "assets/extensions/blackmedia/"
        manifest = json.loads(z.read(prefix + "manifest.json"))
        require(manifest["content_scripts"][0]["matches"] == ["https://*/*"], "Unexpected media scope")
        require(set(manifest["permissions"]) == {"geckoViewAddons", "nativeMessaging",
                                                 "nativeMessagingFromContent"}, "Unexpected permissions")
        script = z.read(prefix + "playing.js")
        guards = (b"e.isTrusted", b"el.mediaKeys", b"blocked.has(el)") if version == 9 else (
            b"event.isTrusted", b"element.mediaKeys")
        for token in (b"playing", *guards, b"blackPlayingMedia"):
            require(token in script, token)
        wanted = {b"detectMedia", b"blackPlayingMedia", b"pref_key_ip_protection_settings",
                  b"resource://android/assets/extensions/blackmedia/", b"ipProtectionFragment"}
        if version == 9:
            require(manifest["version"] == "2.0.0", "Stale detector")
            for part in (b"googlevideo.com", b"sndcdn.com", b"getEntriesByType", b"alternatives"):
                require(part in script, "Missing source detection code")
            wanted.update({b"fb9-media-", b"fb9-hls-", b"#EXT-X-ENDLIST", b"alternatives"})
        for path in z.namelist():
            if path.startswith("classes") and path.endswith(".dex"):
                dex = z.read(path)
                wanted = {token for token in wanted if token not in dex}
        require(not wanted, f"Missing browser integration {wanted}")
    print(f"Release {version} media detector and VPN settings verified in APK")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--cert")
    args = parser.parse_args()
    verify(args.apk, args.cert)
