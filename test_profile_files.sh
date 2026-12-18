#!/usr/bin/env bash
# Synthetic v9 storage layout. No real user profile is used.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/black"
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar"
cat > "$work/Check.kt" <<'KT'
package org.mozilla.fenix.black

import java.io.File
import java.nio.file.Files
import java.util.UUID

fun main(args: Array<String>) {
    val data = File(args.single(), "sandbox")
    val nb = File(data, "no_backup")
    val cache = File(data, "cache")
    val files = File(data, "files")
    val prefs = File(data, "shared_prefs")
    val storage = ProfileFiles(data, nb, cache, files)
    val a = ProfileSpace(UUID.randomUUID().toString())
    val b = ProfileSpace(UUID.randomUUID().toString())
    fun save(file: File, value: String): File {
        file.parentFile.mkdirs()
        file.writeText(value)
        return file
    }
    val original = listOf(
        save(File(files, "mozilla/test.bin"), "original"),
        save(File(prefs, "black_tools.xml"), "prefs"),
        save(File(data, "databases/test"), "db"),
        save(File(cache, "tmp"), "cache"),
        save(File(nb, "backup"), "test"),
    )
    fun seed(s: ProfileSpace) = listOf(
        save(File(s.directory(nb, "files"), "mozilla/nested/test"), "synthetic"),
        save(File(s.directory(nb, "no_backup"), "local"), "metadata"),
        save(s.database(nb, "places.db"), "database"),
        save(File(s.directory(cache, "cache"), "a"), "temporary"),
        save(File(prefs, s.preference("theme.xml")), "OLED"),
        save(File(prefs, s.preference("theme.xml.bak")), "backup"),
    )
    val first = seed(a)
    val second = seed(b)
    val keep = original + first + listOf(
        save(File(prefs, "black_profile_catalog.xml"), "catalog"),
        save(File(data, "Download/shared.mp3"), "download"),
        save(File(prefs, "black.${b.id}x.prefs.xml"), "similar"),
    )
    val snapshot = (keep + second).associateWith { it.readText() }
    fun intact(paths: List<File>) = paths.all { it.readText() == snapshot[it] }
    check(storage.bytes("main") == original.sumOf { it.length() })
    check(storage.bytes(a.id) == first.sumOf { it.length() })
    check(storage.bytes(b.id) == second.sumOf { it.length() })
    check(intact(keep + second))
    for (bad in listOf("main", a.id, "../", "x", "", b.id.uppercase() + "/..")) {
        check(runCatching { storage.eraseInactive(bad, a.id, a.id) }.isFailure)
    }
    check(runCatching { storage.eraseInactive(b.id, a.id, b.id) }.isFailure)
    check(intact(keep + second))
    val link = File(b.directory(nb, "files"), "escape").toPath()
    Files.createSymbolicLink(link, files.toPath())
    check(storage.bytes(b.id) == second.sumOf { it.length() })
    val blocked = UUID.randomUUID().toString()
    val alias = File(nb, "black_profiles/$blocked").toPath()
    Files.createSymbolicLink(alias, files.toPath())
    check(runCatching { storage.eraseInactive(blocked, a.id, a.id) }.isFailure)
    check(intact(keep + second))
    repeat(2) { storage.eraseInactive(b.id, a.id, a.id) }
    check(storage.bytes(b.id) == 0L)
    check(second.none { it.exists() })
    check(intact(keep))
    check(!Files.isSymbolicLink(link))
    val before = storage.bytes(a.id)
    seed(b)
    storage.eraseInactive(b.id, "main", "main")
    check(storage.bytes(a.id) == before && intact(keep))
    check(storage.bytes(UUID.randomUUID().toString()) == 0L)
    println("v9 fixtures: read-only sizing, main/active/selected guards, isolation, traversal, links, retry and fresh storage passed")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$src/ProfileSpace.kt" "$src/ProfileFiles.kt" "$work/Check.kt"
java -cp "$cp:$work" org.mozilla.fenix.black.CheckKt "$work"
