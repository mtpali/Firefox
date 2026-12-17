#!/usr/bin/env bash
set -euo pipefail
: "${FENIX_TREE:?path to patched tree}"
: "${DEPS:?path to android-gradle-dependencies}"
: "${ANDROID_ALL:?path to org.robolectric android-all 14-robolectric-10818077 jar}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/black"
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$ANDROID_ALL"
cat >"$work/Scoped.kt" <<'KOTLIN'
package org.mozilla.fenix.black

import android.content.ContextWrapper
import java.io.File
import java.util.UUID

private class Base(private val parent: File) : ContextWrapper(null) {
    override fun getFilesDir() = File(parent,"files").apply { mkdirs() }
    override fun getNoBackupFilesDir() = File(parent,"no_backup").apply { mkdirs() }
    override fun getCacheDir() = File(parent,"cache").apply { mkdirs() }
    override fun getDatabasePath(name: String) = File(parent,"databases/$name")
}

fun main(args: Array<String>) {
    val base = Base(File(args.first()))
    val id = UUID.randomUUID().toString()
    val a = ProfileContext(base, ProfileSpace(id))
    val b = ProfileContext(base, ProfileSpace(UUID.randomUUID().toString()))
    val again = ProfileContext(base, ProfileSpace(id))
    fun paths(ctx: ContextWrapper) = listOf(ctx.filesDir, ctx.cacheDir, ctx.noBackupFilesDir,
        ctx.getDatabasePath("top_sites"), ctx.getDatabasePath("logins2.sqlite"))
    check(paths(a).intersect(paths(b).toSet()).isEmpty())
    check(paths(base).intersect(paths(a).toSet()).isEmpty())
    check(paths(a) == paths(again))
    for (name in listOf("session.json", "places.sqlite", "mozilla/profiles.ini")) {
        val f = File(a.filesDir, name)
        f.parentFile.mkdirs()
        f.writeText("synthetic")
        check(!File(b.filesDir,name).exists())
        check(File(again.filesDir,name).readText() == "synthetic")
    }
    check(runCatching { a.getDatabasePath(b.getDatabasePath("top_sites").path) }.isFailure)
    println("Scoped Android ContextWrapper storage paths verified")
}
KOTLIN
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$src/ProfileSpace.kt" "$src/ProfileContext.kt" "$work/Scoped.kt"
java -cp "$cp:$work" org.mozilla.fenix.black.ScopedKt "$work"
