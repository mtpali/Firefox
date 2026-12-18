#!/usr/bin/env bash
# Compile the production receiver with a simulated browser lifecycle. No device or network requests.
set -euo pipefail
: "${FENIX_TREE:?set FENIX_TREE}" "${DEPS:?set DEPS}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$classes/kotlinx-coroutines-core-jvm-1.10.2.jar"
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/browser/PlayingMedia.kt"
# Package-separated fakes for Android and the GeckoView bridge.
awk -v path="$work" '/^package / {file=path "/Fixture" (++n) ".kt"} {print >file}' <<'KT'
package android.view
class View(val context: Context = Context())
class Context {
    val applicationContext get() = this
    val contentResolver = Unit
    var enabled = false
    fun getSharedPreferences(s: String, n: Int) = this
    fun contains(k: String) = k == "detectMedia"
    fun getBoolean(k: String, fallback: Boolean) = if (contains(k)) enabled else fallback
    fun getString(label: Int, host: String) = "$label:$host"
}
package androidx.lifecycle
import kotlinx.coroutines.*
class Lifecycle {
    enum class State { STOPPED, RESUMED; fun isAtLeast(other: State) = this >= other }
    var currentState = State.RESUMED
}
class Owner(val scope: CoroutineScope) { val lifecycle = Lifecycle() }
val Owner.lifecycleScope get() = scope
suspend fun Owner.repeatOnLifecycle(state: Lifecycle.State, block: suspend CoroutineScope.() -> Unit) =
    coroutineScope { block() }
package com.google.android.material.snackbar
class Snackbar(val text: String) {
    companion object {
        var current: Snackbar? = null
        fun make(view: Any, text: String, duration: Int) = Snackbar(text)
    }
    lateinit var click: () -> Unit
    fun setAction(label: Int, onClick: () -> Unit): Snackbar { click = onClick; return this }
    fun show() { current = this }
    fun dismiss() { if (current === this) current = null }
}
package mozilla.components.browser.state.action
import mozilla.components.browser.state.state.content.DownloadState
object ContentAction { data class UpdateDownloadAction(val id: String, val item: DownloadState) }
package mozilla.components.browser.state.state.content
data class DownloadState(val url: String, val contentType: String, val directoryPath: String,
    val sessionId: String, val skipConfirmation: Boolean)
package mozilla.components.browser.state.selector
val org.mozilla.fenix.browser.State.selectedTab get() = tab
package mozilla.components.concept.engine
class EngineSession
package mozilla.components.concept.engine.webextension
import mozilla.components.concept.engine.EngineSession
interface MessageHandler { fun onMessage(message: Any, source: EngineSession?): Any }
package mozilla.components.support.webextensions
import mozilla.components.concept.engine.webextension.MessageHandler
class BuiltInWebExtensionController(id: String, url: String, name: String) {
    companion object { var handler: MessageHandler? = null; var installs = 0 }
    fun install(engine: Any, ready: (Unit) -> Unit, error: (Throwable) -> Unit) { installs++; ready(Unit) }
    fun registerContentMessageHandler(engine: Any, h: MessageHandler) { handler = h }
}
package org.json
class JSONObject(vararg entries: Pair<String, Any>) {
    val values = mapOf(*entries)
    fun optBoolean(k: String) = values[k] == true
    fun optString(k: String) = values[k] as? String ?: ""
}
package org.mozilla.fenix
object R { object string { const val black_media_audio = 1; const val black_media_video = 2; const val black_media_save = 3 } }
package org.mozilla.fenix.ext
val org.mozilla.fenix.browser.BaseBrowserFragment.requireComponents get() = components
package org.mozilla.fenix.settings.downloads
class DownloadLocationManager(settings: Any, resolver: Any) { val defaultLocation = "selected-directory" }
package org.mozilla.fenix.browser
import android.view.View
import androidx.lifecycle.*
import com.google.android.material.snackbar.Snackbar
import mozilla.components.concept.engine.EngineSession
import mozilla.components.support.webextensions.BuiltInWebExtensionController as Bridge
import mozilla.components.browser.state.action.ContentAction.UpdateDownloadAction
import org.json.JSONObject
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
class BaseBrowserFragment(val viewLifecycleOwner: Owner) {
    val components get() = this
    val core get() = this
    val settings = Unit
    val store get() = this
    val engine = Unit
    val stateFlow = MutableStateFlow(State(Tab()))
    val state get() = stateFlow.value
    val queue = mutableListOf<UpdateDownloadAction>()
    fun dispatch(action: UpdateDownloadAction) { queue += action }
}
data class State(val tab: Tab?)
data class Tab(val id: String = "current", val engineSession: EngineSession = EngineSession(),
    val private: Boolean = false, val url: String = "https://example.org/player#hash", val download: String? = null) {
    val content get() = this
    val engineState get() = this
}
fun main() = runBlocking {
    val view = View()
    val host = BaseBrowserFragment(Owner(this))
    val tab = host.state.tab!!
    suspend fun until(block: () -> Boolean) = withTimeout(3000L) { while (!block()) delay(1) }
    PlayingMedia.bind(host, view)
    coroutineContext.job.children.toList().joinAll()
    check(Bridge.installs == 0)
    view.context.enabled = true
    PlayingMedia.bind(host, view)
    until { Bridge.handler != null }
    val page = "https://example.org/player"
    val audio = "https://cdn.example.org/a.mp3?signature=hidden"
    fun send(file: String, origin: String = page, session: EngineSession = tab.engineSession) =
        Bridge.handler!!.onMessage(JSONObject("page" to origin, "url" to file, "audio" to true), session) == true
    check(!send(audio, "https://stale.example.org"))
    check(!send(audio, session = EngineSession()))
    for (url in listOf("https://s.test/a.exe","http://s.test/a.mp3","https://u:p@s.test/a.mp3","file:///tmp/a.mp3")) {
        check(!send(url))
    }
    check(send(audio))
    val pending = Snackbar.current!!
    check(pending.text == "1:cdn.example.org" && host.queue.isEmpty())
    host.stateFlow.value = State(tab.copy(private = true))
    pending.click()
    until { Snackbar.current == null }
    check(!send(audio) && host.queue.isEmpty())
    host.stateFlow.value = State(tab)
    until { send(audio) }
    view.context.enabled = false
    Snackbar.current!!.click()
    check(host.queue.isEmpty() && !send(audio))
    view.context.enabled = true
    check(send(audio))
    Snackbar.current!!.click()
    until { host.queue.isNotEmpty() }
    val action = host.queue.single()
    check(action.id == tab.id && action.item.contentType == "audio/mpeg" && action.item.url == audio)
    check(!action.item.skipConfirmation && action.item.directoryPath == "selected-directory")
    host.stateFlow.value = State(null)
    until { Snackbar.current == null }
    check(!send(audio))
    coroutineContext.cancelChildren()
    println("Media bridge verified with simulated lifecycle, stale recipient, privacy, click and download queue")
}
KT
java -Xmx420m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work/bin" "$src" "$work"/*.kt
java -cp "$cp:$work/bin" org.mozilla.fenix.browser.Fixture14Kt
