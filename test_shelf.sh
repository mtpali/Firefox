#!/usr/bin/env bash
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar"
base="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix"
cat > "$work/Check.kt" <<'KT'
package org.mozilla.fenix.home.topsites

import org.mozilla.fenix.settings.ShortcutArchive

fun main() {
    val old = ShortcutShelf.decode(null)
    val ids = (1L..500L).toList()
    check(ids.all { old[it] == PinOptions() })
    val changed = old.category(null, "کار").category(null, "Tests").category(null, "Empty")
        .move(ids.take(300).toSet(), "کار")
        .change(setOf(7L)) { it.copy(star = true, mode = OpenMode.CUSTOM, agent = "Example/11") }
        .change(setOf(10L)) { it.copy(mode = OpenMode.APP) }
        .toggle("کار").category("کار", "روزانه").moveGroup("Tests", -1)
    check(changed.groups == listOf("Tests", "روزانه", "Empty"))
    check(changed.closed == setOf("روزانه"))
    check(changed.pins.size == 300 && changed[301L].group.isEmpty())
    check(ShortcutShelf.decode(changed.encode()) == changed)
    check(changed.category("روزانه", "")[7L] == changed[7L].copy(group = ""))
    check(changed.move(setOf(2L, 3L), "Tests")[3L].group == "Tests")
    check(runCatching { changed.category(null, "Tests") }.isFailure)
    check(runCatching { changed.category(null, "  ") }.isFailure)
    check(runCatching { PinOptions(mode = OpenMode.CUSTOM, agent = "header\nfoo") }.isFailure)
    check(runCatching { ShortcutShelf.decode("not base64!") }.isFailure)
    val custom = changed.category("", "متفرقه")
    check(custom.pins == changed.pins && custom.closed == changed.closed && custom.groups == changed.groups)
    check(custom.ungroupedTitle == "متفرقه")
    check(custom.category("", "") == changed)
    check(custom.toggle("").category("", "آزمایش").closed.contains(""))
    check(ShortcutShelf.decode(custom.encode()) == custom)
    check(java.util.Base64.getDecoder().decode(changed.encode())[3].toInt() == 1)
    check(java.util.Base64.getDecoder().decode(custom.encode())[3].toInt() == 2)
    check(runCatching { custom.category(null, "متفرقه") }.isFailure)
    check(runCatching { custom.category("", "Tests") }.isFailure)
    check(runCatching { custom.category("", "  ") }.isFailure)
    check(runCatching { custom.category("", "a".repeat(129)) }.isFailure)
    val pass = "SyntheticTestKey11".toCharArray()
    val links = ids.map { "آزمایش $it" to "https://example.test/$it?x=1#book" }
    val backup = ShelfBackup(links, ids, changed, true, ids.reversed())
    val encrypted = backup.encode(pass)
    check(ShelfBackup.decode(encrypted.inputStream(), pass) == backup)
    val legacy = ShortcutArchive.encode(links, pass)
    check(ShelfBackup.decode(legacy.inputStream(), pass) == ShelfBackup(links))
    val target = ids.map { it + 9000L }
    val local = old.category(null, "Local").move(setOf(44L), "Local")
    val customBackup = backup.copy(shelf = custom)
    val recovered = ShelfBackup.decode(customBackup.encode(pass).inputStream(), pass)
    check(recovered == customBackup)
    val named = local.category("", "Other")
    check(recovered.merge(named, target).first.ungroupedTitle == "متفرقه")
    check(recovered.merge(named.category(null, "متفرقه"), target).first.ungroupedTitle == "Other")
    check(recovered.merge(local.category(null, "متفرقه"), target).first.ungroupedTitle.isEmpty())
    check(backup.merge(named, target).first.ungroupedTitle == "Other")
    val (merged, order) = backup.merge(local, target)
    check(merged[44L].group == "Local" && merged[9007L] == changed[7L])
    check(merged[9010L].mode == OpenMode.APP && order == target.reversed())
    check(merged.groups.last() == "Local")
    check(runCatching { ShelfBackup.decode(encrypted.inputStream(), "IncorrectPass".toCharArray()) }.isFailure)
    encrypted[50] = (encrypted[50].toInt() xor 1).toByte()
    check(runCatching { ShelfBackup.decode(encrypted.inputStream(), pass) }.isFailure)
    check(runCatching { ShelfBackup(listOf("unsafe" to "file:///test")) }.isFailure)
    check(runCatching { ShelfBackup(listOf("unsafe" to "https://user@example.com/")) }.isFailure)
    val empty = ShelfBackup(emptyList(), shelf = old.category(null, "خالی"))
    check(ShelfBackup.decode(empty.encode(pass).inputStream(), pass) == empty)
    val start = "https://a.example/app/start"
    check(inAppScope("https://a.example/app/page", start, "https://a.example/app/"))
    check(inAppScope("https://a.example:443/app/path", start, null))
    for (url in listOf("https://a.example.evil/app/", "http://a.example/app/", "https://a.example:8443/app/",
        "https://name@a.example/app/", "https://a.example/app/../other", "https://a.example/elsewhere")) {
        check(!inAppScope(url, start, "https://a.example/app/"))
    }
    check(!inAppScope(start, start, "https://other.example/"))
    check(!sameWebOrigin("javascript:void(0)", start))
    println("Passed: 500 pins, 300-pin move, Persian groups, rename/remove, flags, order, v10 links, encrypted v11/v12 merge, fallback rename/reset and collisions, wrong password, tampering, empty groups and web origin/scope.")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$work/Check.kt" "$base/home/topsites/ShortcutShelf.kt" "$base/settings/ShortcutArchive.kt"
java -cp "$cp:$work" org.mozilla.fenix.home.topsites.CheckKt
