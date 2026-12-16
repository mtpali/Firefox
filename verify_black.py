"""Inspect the packaged debug build using Android SDK tools without installing it."""
import os
import re
from pathlib import Path
import subprocess
import sys
import zipfile
from baseline import verify_arm64

PACKAGE = 'com.firefoxblack.browser.debug'


def inspect(apk):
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
    for value in (f"package: name='{PACKAGE}'", "application-label:'Firefox Black'",
                  "native-code: 'arm64-v8a'"):
        if value not in info:
            raise ValueError('Missing ' + value)
    manifest = dump('xmltree', '--file', 'AndroidManifest.xml')
    # Fenix launches through an activity-alias, omitted by aapt2 badging.
    aliases = re.split(r"(?m)^          E: ", manifest)
    active = [a for a in aliases if a.startswith("activity-alias ")
              and 'android.intent.category.LAUNCHER' in a
              and 'android.intent.action.MAIN' in a
              and not re.search(r'android:enabled\([^)]*\)=false', a)]
    if (len(active) != 1 or f'"{PACKAGE}.App"' not in active[0]
            or '"org.mozilla.fenix.HomeActivity"' not in active[0]
            or not re.search(r'android:exported\([^)]*\)=true', active[0])):
        raise ValueError('Expected a single enabled Black launcher alias')
    for value in ('android.appwidget.action.APPWIDGET_UPDATE', 'android.appwidget.provider',
                  'org.mozilla.fenix.debug.', 'install_search_widget'):
        if value in manifest:
            raise ValueError('Unexpected manifest entry: ' + value)
    authorities = [s for s in manifest.splitlines() if 'android:authorities(' in s]
    if not authorities or any(PACKAGE not in s for s in authorities):
        raise ValueError('Unexpected provider authorities: ' + str(authorities))
    print(f'{PACKAGE}: signature, ABI, label, launcher, widgets and {len(authorities)} provider entries OK')


if __name__ == '__main__':
    inspect(Path(sys.argv[1]))
