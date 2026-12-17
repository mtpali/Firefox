#!/usr/bin/env bash
# Offline signing, with private material held outside the repository.
set -euo pipefail
umask 077
: "${ANDROID_HOME:?Set ANDROID_HOME}"
: "${KEYSTORE:?Set KEYSTORE to the private PKCS12 path}"
: "${STORE_PASSWORD_FILE:?Set STORE_PASSWORD_FILE to a file outside the repository}"
: "${SIGNER_SHA256:?Set SIGNER_SHA256 to the expected certificate fingerprint}"
src=${1:?Expected unsigned APK}
dest=${2:?Expected final APK path}
test ! -e "$dest" || { echo "Output already exists" >&2; exit 1; }
root=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tools="$ANDROID_HOME/build-tools/37.0.0"
python3 "$root/compact_apk.py" "$src" "$work/compressed.apk"
"$tools/zipalign" -P 16 -f 4 "$work/compressed.apk" "$work/aligned.apk"
"$tools/apksigner" sign --ks "$KEYSTORE" --ks-type PKCS12 \
  --ks-key-alias "${KEY_ALIAS:-firefox-release}" \
  --ks-pass "file:$STORE_PASSWORD_FILE" --key-pass "file:$STORE_PASSWORD_FILE" \
  --v1-signing-enabled false --v2-signing-enabled true --v3-signing-enabled true \
  --v4-signing-enabled false --out "$work/signed.apk" "$work/aligned.apk"
python3 "$root/compact_apk.py" --compare "$src" "$work/signed.apk"
python3 "$root/verify_black7.py" --cert "$SIGNER_SHA256" "$work/signed.apk"
mv "$work/signed.apk" "$dest"
sha256sum "$dest"
