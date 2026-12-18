#!/usr/bin/env bash
set -euo pipefail
: "${FENIX_TREE:?path to patched tree}"
: "${DEPS:?path to android-gradle-dependencies}"
: "${ANDROID_ALL:?path to org.robolectric android-all 14-robolectric-10818077 jar}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/home/topsites"
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$ANDROID_ALL:$classes/kotlinx-coroutines-core-jvm-1.10.2.jar"
cat >"$work/ColdRead.kt" <<'KOTLIN'
package org.mozilla.fenix.home.topsites

import android.content.ContextWrapper
import android.content.SharedPreferences
import android.content.SharedPreferences.OnSharedPreferenceChangeListener
import java.lang.reflect.Proxy
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first

fun main() = runBlocking {
    val caller = Thread.currentThread()
    val waiting = CompletableDeferred<Unit>()
    val release = CountDownLatch(1)
    val listener = AtomicReference<OnSharedPreferenceChangeListener>()
    val encoded = AtomicReference("3,1,2")
    val type = SharedPreferences::class.java
    val prefs = Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, args ->
        check(Thread.currentThread() !== caller)
        when (method.name) {
            "registerOnSharedPreferenceChangeListener" -> listener.set(args[0] as OnSharedPreferenceChangeListener)
            "unregisterOnSharedPreferenceChangeListener" -> check(listener.getAndSet(null) === args[0])
            "getBoolean" -> {
                check(args[0] == "list")
                waiting.complete(Unit)
                check(release.await(5, TimeUnit.SECONDS))
                true
            }
            "getString" -> {
                check(args[0] == "home.pinOrder" || args[0] == "home.shortcutShelf.v1")
                if (args[0] == "home.pinOrder") encoded.get() else null
            }
            else -> error(method.name)
        }
    } as SharedPreferences
    val app = object : ContextWrapper(null) {
        override fun getApplicationContext() = this
        override fun getSharedPreferences(name: String, mode: Int): SharedPreferences {
            check(Thread.currentThread() !== caller && name == "black_tools")
            return prefs
        }
    }
    val job = launch(start = CoroutineStart.UNDISPATCHED) { BlackHome.observe(app) }
    try {
        withTimeout(10000) {
            waiting.await()
            check(BlackHome.layout.value == null)
            release.countDown()
            BlackHome.layout.first { it == BlackHome.Layout(true, listOf(3L, 1L, 2L)) }
            encoded.set("1,2,3")
            listener.get().onSharedPreferenceChanged(prefs, "home.pinOrder")
            BlackHome.layout.first { it == BlackHome.Layout(true, listOf(1L, 2L, 3L)) }
            encoded.set("")
            listener.get().onSharedPreferenceChanged(prefs, null)
            BlackHome.layout.first { it == BlackHome.Layout(true, emptyList()) }
        }
    } finally {
        release.countDown()
        job.cancelAndJoin()
    }
    check(listener.get() == null)
    println("Cold read off caller thread, live reorder, reset and observer cleanup passed")
}
KOTLIN
model="$FENIX_TREE/mobile/android/android-components/components/feature/top-sites/src/main/java/mozilla/components/feature/top/sites/TopSite.kt"
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$model" "$src/PinnedOrder.kt" "$src/BlackHome.kt" "$src/ShortcutShelf.kt" "$src/../../settings/ShortcutArchive.kt" "$work/ColdRead.kt"
java -cp "$cp:$work" org.mozilla.fenix.home.topsites.ColdReadKt
