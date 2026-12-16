"""Fetch a pristine Mozilla tree and run the ARM64 Fenix baseline on Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
LOCK = json.loads((ROOT / 'upstream.json').read_text())
VERSION = LOCK['version']


def check_archive(path):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha512').hexdigest() != LOCK['sha512']:
            raise ValueError('Source SHA-512 mismatch')


def check_tree(tree):
    if (tree / 'mobile/android/version.txt').read_text().strip() != VERSION:
        raise ValueError('Android version mismatch')
    if not (tree / 'sourcestamp.txt').read_text().strip().endswith('/rev/' + LOCK['hg']):
        raise ValueError('Unexpected Mozilla revision')
    for module in ['fenix/app', 'android-components', 'geckoview']:
        if not (tree / 'mobile/android' / module).is_dir():
            raise ValueError('Missing ' + module)


def prepare(archive, tree):
    if not archive.exists():
        url = (f'https://archive.mozilla.org/pub/firefox/releases/{VERSION}/'
               f'source/firefox-{VERSION}.source.tar.xz')
        with tempfile.NamedTemporaryFile(dir=archive.parent) as tmp:
            subprocess.run(['curl', '-fsSL', '--retry', '3', url, '-o', tmp.name], check=True)
            check_archive(Path(tmp.name))
            os.link(tmp.name, archive)
    else:
        check_archive(archive)
    tree.mkdir()
    subprocess.run(['tar', '-xJf', archive, '--strip-components=1', '-C', tree], check=True)
    check_tree(tree)


def build(tree):
    env = dict(os.environ, MOZCONFIG=str(ROOT / 'mozconfig'))
    def mach(*args):
        subprocess.run(['./mach', *args], cwd=tree, env=env, check=True)
    mach('configure')
    mach('gradle', 'fenix:assembleDebug')
    out = tree / 'obj-android/gradle/build/mobile/android/fenix/app/outputs/apk/debug'
    apks = sorted(out.rglob('*.apk'))
    if not apks:
        raise RuntimeError('No Fenix debug APK')
    tools = Path(env['ANDROID_HOME']) / 'build-tools/37.0.0'
    for apk in apks:
        subprocess.run([tools / 'apksigner', 'verify', apk], check=True)
        info = subprocess.check_output([tools / 'aapt2', 'dump', 'badging', apk], text=True)
        print(*(s for s in info.splitlines() if s.startswith(('package:', 'native-code:'))), sep='\n')
        subprocess.run(['sha256sum', apk], check=True)
    mach('gradle', 'fenix:testDebugUnitTest', 'fenix:lintDebug')


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--prepare-only', action='store_true')
    options = args.parse_args()
    dest = Path.cwd() / 'mozilla'
    prepare(Path.cwd() / f'firefox-{VERSION}.tar.xz', dest)
    if not options.prepare_only:
        build(dest)
