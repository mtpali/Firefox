#!/usr/bin/env bash
# Run with bash from a clean directory on a provisioned Linux x86-64 host.
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "$PWD/.fenix-tools.XXXXXXXX")
fetch() {
  local name=$1 task=$2 sha=$3
  local archive="$work/$name.tar.zst"
  curl --retry 3 -fsSL "https://firefox-ci-tc.services.mozilla.com/api/queue/v1/task/$task/artifacts/public/build/$name.tar.zst" -o "$archive"
  printf '%s  %s\n' "$sha" "$archive" | sha256sum -c -
  tar --zstd -xf "$archive" -C "$work"
}
fetch embedded-uniffi-bindgen Gtg9kAzFRsi7VeJ0t7MUJw 341016c62a8e411bd3b6bbeca0073a1910f891b0bf206c130cbe936fd9ebcdcc
fetch nimbus-fml L2-mBdGwTJGXgOgZwkS7QQ 23be9ff1d7bbf2f551087461a2ac382589593d17aaed9335cc85a6e3d50e9e49
fetch android-gradle-dependencies WuLjtNl7S6CGNmRyppYZmw 90047fb236892522dfb9c640e5269d58e1463b8897c04ff6894b3d7fad558e24
export PATH="$work/embedded-uniffi-bindgen:$work/nimbus-fml:$PATH"
d="$work/android-gradle-dependencies"
export GRADLE_MAVEN_REPOSITORIES="file://$d/mozilla,file://$d/google,file://$d/central,file://$d/gradle-plugins"
export NIMBUS_FML_REPOSITORY="$d/nimbus-fml"
exec python3 "$root/baseline.py" "$@"
