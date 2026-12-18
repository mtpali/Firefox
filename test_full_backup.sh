#!/usr/bin/env bash
# Execute the release codec, file authentication, category ordering and preference policy on the JVM.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
base=$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix
classes=$DEPS/gradle-dist/lib
compiler=$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar
cp=$classes/kotlin-stdlib-2.4.21.jar
cat > "$work/Check.kt" <<'KT'
package org.mozilla.fenix.settings

import org.mozilla.fenix.home.topsites.*

fun main() {
    val password = "Synthetic-Backup-13".toCharArray()
    val old = ShortcutShelf().category(null, "شخصی").category(null, "کار").category(null, "Unused")
        .category("", "سایر").toggle("").toggle("کار")
        .change(setOf(5L)) { it.copy(group = "کار", star = true, mode = OpenMode.CUSTOM, agent = "Example/13") }
    for (from in old.orderedGroups.indices) {
        for (to in old.orderedGroups.indices) {
            val names = old.orderedGroups.toMutableList()
            val name = names.removeAt(from)
            names.add(to, name)
            val actual = old.moveGroup(name, to - from)
            check(names == actual.orderedGroups)
            check(actual.pins == old.pins && actual.closed == old.closed)
            check(ShortcutShelf.decode(actual.encode()) == actual)
        }
    }
    val ordered = old.moveGroup("", -2)
    check(ordered.category("شخصی", "").orderedGroups.first() == "")
    check(ordered.category("کار", "").orderedGroups == listOf("شخصی", "", "Unused"))
    check(ordered.category("", "").orderedGroups == ordered.orderedGroups)
    check(ordered.moveGroup("", 99) == ordered)
    val ids = (1L..500L).toList()
    val entries = ids.map { "URL $it" to "https://example.test/$it" }
    val shelf = ShelfBackup(entries, ids, ordered, true, ids.reversed())
    val pins = shelf.merge(ShortcutShelf(), ids.map { it + 500L })
    check(pins.first.orderedGroups == ordered.orderedGroups && pins.first[505L] == ordered[5L])
    check(pins.second == (501L..1000L).toList().reversed())
    val toolPrefs = mapOf("parts" to 4, "zone" to "Asia/Tehran", "wifi" to true, "detectMedia" to true,
        "list" to true, "parallel" to 2, "space-test" to "hidden", "password" to "secret")
    val prefs = mapOf("pref_key_dark_theme" to true, "pref_key_accessibility_font_scale" to 1.2f,
        "black.userAgent" to "Example/13", "pref_key_downloads_delete_behavior_v2" to 2,
        "pref_key_google_lens_integration_user_enabled" to false, "pref_key_downloads_default_location" to "content://local",
        "pref_key_allow_third_party_root_certs" to true, "pref_key_fxa_signed_in" to true, "cookies" to "secret")
    val settings = BackupPreferences.select(toolPrefs, prefs)
    check(settings.size == 11)
    check("cookies" !in settings && "password" !in settings && "pref_key_downloads_default_location" !in settings)
    check("pref_key_allow_third_party_root_certs" !in settings && "pref_key_fxa_signed_in" !in settings)
    check(!BackupPreferences.valid("parts", 3) && !BackupPreferences.valid("parallel", 0))
    check(!BackupPreferences.valid("black.userAgent", "X\nY") && !BackupPreferences.valid("zone", "/wrong"))
    check(!BackupPreferences.valid("pref_key_accessibility_font_scale", Float.NaN))
    val all = FullBackup(settings, shelf, entries.take(3), entries.takeLast(1))
    val encrypted = all.encode(password)
    check(FullBackup.decode(encrypted.inputStream(), password) == all)
    for (mask in 1..15) {
        val sections = BackupSection.entries.filter { it.bit and mask != 0 }.toSet()
        val snapshot = all.select(sections)
        check(snapshot.sections == sections)
        check(FullBackup.decode(snapshot.encode(password).inputStream(), password) == snapshot)
    }
    val empty = FullBackup(emptyMap(), ShelfBackup(emptyList(), shelf = ordered.copy(pins = emptyMap())), emptyList(), emptyList())
    check(FullBackup.decode(empty.encode(password).inputStream(), password) == empty)
    fun invalid(input: ByteArray, pass: CharArray = password) =
        check(runCatching { FullBackup.decode(input.inputStream(), pass) }.isFailure)
    invalid(encrypted, "Wrong-Password-13".toCharArray())
    invalid(encrypted.copyOf(encrypted.size - 1))
    invalid(encrypted.clone().also { it[52] = (it[52].toInt() xor 1).toByte() })
    invalid(shelf.encode(password))
    invalid(ShortcutArchive.seal(byteArrayOf(0,0,0,1,0,0,0,0), password, ShortcutArchive.Kind.FULL))
    check(runCatching { FullBackup(preferences = mapOf("secret" to true)) }.isFailure)
    check(runCatching { FullBackup(links = listOf("x" to "file:///test")) }.isFailure)
    check(runCatching { FullBackup(phone = listOf("x" to "https://user@example.com/")) }.isFailure)
    check(runCatching { all.select(emptySet()) }.isFailure)
    check(runCatching { all.encode("short".toCharArray()) }.isFailure)
    check(BackupPreferences.browser.size + BackupPreferences.tools.size == 99)
    println("Passed: 99 portable keys, 16 category moves, 15 section masks, empty, v3, 500 pins, remap, encryption, validation, wrong password, corruption and truncation")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$work/Check.kt" "$base/home/topsites/ShortcutShelf.kt" "$base"/settings/{FullBackup,BackupPreferences,LauncherLinks,ShortcutArchive}.kt
java -Xmx190m -cp "$cp:$work" org.mozilla.fenix.settings.CheckKt
