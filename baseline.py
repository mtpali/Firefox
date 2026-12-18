"""Fetch a pristine Mozilla tree and run the ARM64 Fenix baseline on Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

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


def verify_arm64(apk):
    with zipfile.ZipFile(apk) as archive:
        libs = {name for name in archive.namelist()
                if name.startswith('lib/') and name.endswith('.so')}
    if {name.split('/')[1] for name in libs} != {'arm64-v8a'}:
        raise ValueError('Only arm64-v8a native libraries are permitted')
    if 'lib/arm64-v8a/libxul.so' not in libs:
        raise ValueError('Missing Gecko engine')


def apply_black(tree):
    patches = sorted((ROOT / 'patches').glob('*.patch'))
    if not patches:
        raise RuntimeError('Black patch queue missing')
    for patch in patches:
        subprocess.run(['git', 'apply', '--check', patch], cwd=tree, check=True)
        subprocess.run(['git', 'apply', patch], cwd=tree, check=True)


def build(tree, black=False, second=False, release=False):
    env = dict(os.environ, MOZCONFIG=str(ROOT / 'mozconfig'))
    def mach(*args):
        subprocess.run(['./mach', *args], cwd=tree, env=env, check=True)
    # The Mozilla artifact installer requires a VCS checkout, even for a local zip.
    subprocess.run(['git', 'init', '-q'], cwd=tree, check=True)
    if black:
        apply_black(tree)
    engine = tree.parent / 'target.maven.zip'
    if not engine.exists():
        subprocess.run(['curl', '-fsSL', '--retry', '3',
                        'https://firefox-ci-tc.services.mozilla.com/api/queue/v1/task/'
                        'SPNVGkLVR025-klOVrWqmA/artifacts/public/build/target.maven.zip',
                        '-o', engine], check=True)
    with engine.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != 'dfe27d3f5a0deb32ff2a2fca6de015db83127ee1a0b8e4817560107d6d120d4b':
        raise ValueError('ARM64 artifact mismatch')
    env['MOZ_ARTIFACT_FILE'] = str(engine)
    mach('configure')
    mach('artifact', 'install', str(engine))
    if release:
        for stage in ('export', 'faster', 'stage-package'):
            mach('build', '-j2', stage)
        mach('gradle', 'fenix:assembleRelease', '-PdisableDebugSigning', '--max-workers=1',
             '-Pkotlin.compiler.execution.strategy=in-process')
        out = tree / 'obj-android/gradle/build/mobile/android/fenix/app/outputs/apk/release'
        apks = list(out.rglob('*.apk'))
        if len(apks) != 1:
            raise RuntimeError(f'Expected one unsigned ARM64 release, found {apks}')
        verify_arm64(apks[0])
        print('Unsigned release', apks[0])
        return
    mach('build', '-j2')
    # Fenix 162 uses this property to limit the ABI split to arm64-v8a.
    flags = ['-PblackSecondProfile'] if second else ([] if black else ['-PbenchmarkTest'])
    mach('gradle', 'fenix:assembleDebug', *flags)
    out = tree / 'obj-android/gradle/build/mobile/android/fenix/app/outputs/apk/debug'
    apks = sorted(out.rglob('*.apk'))
    if not apks:
        raise RuntimeError('No Fenix debug APK')
    tools = Path(env['ANDROID_HOME']) / 'build-tools/37.0.0'
    for apk in apks:
        if black:
            from verify_black import inspect
            inspect(apk, second, version=11)
        verify_arm64(apk)
        subprocess.run([tools / 'apksigner', 'verify', apk], check=True)
        info = subprocess.check_output([tools / 'aapt2', 'dump', 'badging', apk], text=True)
        print(*(s for s in info.splitlines() if s.startswith(('package:', 'native-code:'))), sep='\n')
        subprocess.run(['sha256sum', apk], check=True)
    mach('gradle', 'fenix:testDebugUnitTest', 'fenix:lintDebug', *flags)


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--prepare-only', action='store_true')
    args.add_argument('--black', action='store_true')
    args.add_argument('--second', action='store_true', help='Build optional second Black package')
    args.add_argument('--release', action='store_true', help='Build the unsigned optimized Black APK')
    options = args.parse_args()
    if options.release and options.second:
        args.error('--release uses the stable primary identity only')
    dest = Path.cwd() / 'mozilla'
    prepare(Path.cwd() / f'firefox-{VERSION}.tar.xz', dest)
    if not options.prepare_only:
        build(dest, options.black or options.second or options.release, options.second, options.release)
