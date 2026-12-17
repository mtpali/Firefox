#!/usr/bin/env bash
# Compile the actual pre-Black 4 codec alongside the new one using a temporary class name.
set -euo pipefail
: "${FENIX_TREE:?path to patched Fenix source}"
: "${DEPS:?path to android-gradle-dependencies}"
repo=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
settings=mobile/android/fenix/app/src/main/java/org/mozilla/fenix/settings
classes=$DEPS/gradle-dist/lib
compiler=$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar
cp="$classes/kotlin-stdlib-2.4.21.jar"
(
    cd "$work"
    for patch in "$repo"/patches/00{0[1-9],1[0-7]}-*.patch; do
        git apply --include="$settings/ShortcutArchive.kt" "$patch"
    done
    sed 's/object ShortcutArchive/object LegacyArchive/' "$settings/ShortcutArchive.kt" > LegacyArchive.kt
)
cat >"$work/LegacyTest.kt" <<'KT'
package org.mozilla.fenix.settings

fun main() {
    val pass = "فقط-آزمون-انتقال".toCharArray()
    val sample = listOf("آزمون" to "https://example.org/a?q=1&y=test#part", "Home" to "https://example.com/")
    val legacy = LegacyArchive.encode(sample, pass)
    val restored = ShortcutArchive.decode(legacy.inputStream(), pass)
    check(restored == sample)
    check(restored.map { (title, url) -> LauncherLinks.entry(title, url) } == sample)
    check(LegacyArchive.decode(ShortcutArchive.encode(sample, pass).inputStream(), pass) == sample)
    check(runCatching { ShortcutArchive.decode(legacy.inputStream(), pass, ShortcutArchive.Kind.LAUNCHER) }.isFailure)
    check(runCatching { PortablePreferences.decode(legacy.inputStream(), pass) }.isFailure)
    println("Black 3 / Black 4 links compatible in both directions. Other archive types rejected.")
}
KT
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect \
    -cp "$cp" -d "$work" "$work"/{LegacyArchive,LegacyTest}.kt \
    "$FENIX_TREE/$settings"/{ShortcutArchive,LauncherLinks,PortablePreferences}.kt
java -cp "$cp:$work" org.mozilla.fenix.settings.LegacyTestKt
