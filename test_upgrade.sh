#!/usr/bin/env bash
# Reconstruct v5 codecs from the tracked patches and import archives with v6.
set -euo pipefail
: "${FENIX_TREE:?path to patched Fenix source}"
: "${DEPS:?path to android-gradle-dependencies}"
repo=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
base=mobile/android/fenix/app/src/main/java/org/mozilla/fenix
classes=$DEPS/gradle-dist/lib
compiler=$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar
cp="$classes/kotlin-stdlib-2.4.21.jar"
(
    cd "$work"
    for patch in "$repo"/patches/00{0[1-9],1[0-9],2[0-9]}-*.patch; do
        git apply --include="$base/settings/ShortcutArchive.kt" --include="$base/settings/PortablePreferences.kt" "$patch"
    done
    for codec in ShortcutArchive PortablePreferences; do
        sed 's/^package org.mozilla.fenix.settings$/package five/' "$base/settings/$codec.kt" > "Old$codec.kt"
    done
)
cat > "$work/Upgrade.kt" <<'KT'
package org.mozilla.fenix.settings

import org.mozilla.fenix.home.topsites.PinnedOrder
import mozilla.components.feature.top.sites.TopSite

fun main() {
    val password = "آزمون-انتقال-شش".toCharArray()
    val urls = listOf("https://a.example/", "https://b.example/", "https://c.example/", "https://local.example/")
    val data = listOf("ب" to urls[1], "الف" to urls[0], "پ" to urls[2])
    val options = five.PortablePreferences("UTC", true, 2, 8, false).encode(password)
    check(PortablePreferences.decode(options.inputStream(), password) == PortablePreferences("UTC", true, 2, 8, false))
    val phone = five.ShortcutArchive.encode(data, password, five.ShortcutArchive.Kind.LAUNCHER)
    check(ShortcutArchive.decode(phone.inputStream(), password, ShortcutArchive.Kind.LAUNCHER) == data)
    check(runCatching { ShortcutArchive.decode(phone.inputStream(), password) }.isFailure)
    val archive = five.ShortcutArchive.encode(data, password)
    val links = ShortcutArchive.decode(archive.inputStream(), password)
    check(links == data)
    val current = urls.mapIndexed { i, url -> TopSite.Pinned(31L + i, "Pin", url, 1L) }
    val order = PinnedOrder.restored(current, links.map { it.second })
    check(order == listOf(32L, 31L, 33L, 34L))
    val moved = PinnedOrder.move(order, 33L, 32L)
    val items = PinnedOrder.arrange(current, moved).map { it.title.orEmpty() to it.url }
    val back = ShortcutArchive.encode(items, password)
    check(five.ShortcutArchive.decode(back.inputStream(), password).map { it.second } ==
        listOf(urls[2], urls[1], urls[0], urls[3]))
    println("v5 settings, phone links and pinned links read by v6. Reordered v6 links read by v5.")
}
KT
model="$FENIX_TREE/mobile/android/android-components/components/feature/top-sites/src/main/java/mozilla/components/feature/top/sites/TopSite.kt"
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect \
    -cp "$cp" -d "$work" "$work"/*.kt "$model" "$FENIX_TREE/$base/home/topsites/PinnedOrder.kt" \
    "$FENIX_TREE/$base/settings"/{ShortcutArchive,PortablePreferences}.kt
java -cp "$cp:$work" org.mozilla.fenix.settings.UpgradeKt
