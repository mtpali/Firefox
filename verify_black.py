"""Inspect the packaged Android build using Android SDK tools without installing it."""
import os
import re
from pathlib import Path
import subprocess
import sys
import zipfile
from baseline import verify_arm64

PACKAGE = 'com.firefoxblack.browser.v6.debug'


def inspect(apk, second=False, legacy=False, version=6, release=False):
    package = 'com.firefoxblack.browser.v6.second.debug' if second else PACKAGE
    if legacy:
        version = 4
    package = package.replace(".v6.", f".v{version}.")
    if version >= 7:
        package = "com.firefoxblack.browser.stable"
        if not release:
            package += ".second.debug" if second else ".debug"
    label = 'Firefox Black B' if second else ('firefox' if version >= 6 else 'Firefox Black')
    tools = Path(os.environ['ANDROID_HOME']) / 'build-tools/37.0.0'
    subprocess.run([tools / 'apksigner', 'verify', apk], check=True)
    verify_arm64(apk)
    with zipfile.ZipFile(apk) as container:
        for name in container.namelist():
            if name.startswith('lib/') and name.endswith('.so'):
                with container.open(name) as lib:
                    header = lib.read(20)
                if header[:6] != b'\x7fELF\x02\x01' or header[18:] != b'\xb7\x00':
                    raise ValueError('Invalid AArch64 ELF: ' + name)
    def dump(*args):
        return subprocess.check_output([tools / 'aapt2', 'dump', *args, apk], text=True)
    info = dump('badging')
    for value in (f"package: name='{package}'", f"application-label:'{label}'",
                  "native-code: 'arm64-v8a'"):
        if value not in info:
            raise ValueError('Missing ' + value)
    locales = next(line for line in info.splitlines() if line.startswith('locales:'))
    if set(re.findall(r"'([^']+)'", locales)) != {'--_--', 'fa'}:
        raise ValueError('Expected English fallback and Persian resources only')
    subprocess.run([tools / 'zipalign', '-c', '-P', '16', '4', apk], check=True)
    manifest = dump('xmltree', '--file', 'AndroidManifest.xml')
    word = ("stable" if release else "stable-debug") if version >= 7 else {4: "four", 5: "five", 6: "six"}[version]
    scheme = "firefoxblack-" + word + ("-second" if second else "")
    if f'"{scheme}"' not in manifest or 'android:sharedUserId(' in manifest:
        raise ValueError('Unexpected profile isolation metadata')
    # Fenix launches through an activity-alias, omitted by aapt2 badging.
    aliases = re.split(r"(?m)^          E: ", manifest)
    active = [a for a in aliases if a.startswith("activity-alias ")
              and 'android.intent.category.LAUNCHER' in a
              and 'android.intent.action.MAIN' in a
              and not re.search(r'android:enabled\([^)]*\)=false', a)]
    if (len(active) != 1 or f'"{package}.App"' not in active[0]
            or '"org.mozilla.fenix.HomeActivity"' not in active[0]
            or not re.search(r'android:exported\([^)]*\)=true', active[0])):
        raise ValueError('Expected a single enabled Black launcher alias')
    for value in ('android.appwidget.action.APPWIDGET_UPDATE', 'android.appwidget.provider',
                  'org.mozilla.fenix.debug.', 'install_search_widget'):
        if value in manifest:
            raise ValueError('Unexpected manifest entry: ' + value)
    authorities = [s for s in manifest.splitlines() if 'android:authorities(' in s]
    if not authorities or any(package not in s for s in authorities):
        raise ValueError('Unexpected provider authorities: ' + str(authorities))
    print(f'{package}: signature, ABI, label, launcher, widgets and {len(authorities)} provider entries OK')


if __name__ == '__main__':
    inspect(Path(sys.argv[1]), '--second' in sys.argv)
