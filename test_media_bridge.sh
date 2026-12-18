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
open class View(val context: Context = Context())
class Context {
    val resources get() = this
    val displayMetrics get() = this
    val density = 1f
    fun getString(label: Int) = "Save"
    val applicationContext get() = this
    val contentResolver = Unit
    var enabled = false
    fun getSharedPreferences(s: String, n: Int) = this
    fun contains(k: String) = k == "detectMedia"
    fun getBoolean(k: String, fallback: Boolean) = if (contains(k)) enabled else fallback
    fun getString(label: Int, host: String) = "$label:$host"
}
object Gravity { const val CENTER_VERTICAL = 16; const val END = 8 }
package android
object R { object string { const val cancel=0 } }
package mozilla.components.ui.icons
object R { object drawable { const val mozac_ic_download_24=1 } }
package android.graphics
object Color { const val WHITE = -1 }
package android.graphics.drawable
class GradientDrawable {
    companion object { const val OVAL = 1 }
    var shape = 0
    fun setColor(c:Int) {}
    fun setStroke(width:Int,c:Int) {}
}
class InsetDrawable(val shape:GradientDrawable, val inset:Int)
package android.widget
import android.view.*
class FrameLayout : View() {
    var current:ImageButton? = null
    class LayoutParams(val w:Int,val h:Int,val g:Int) { var marginEnd=0 }
    fun removeView(v:ImageButton) { if (current === v) current=null }
    fun addView(v:ImageButton, p:LayoutParams) {
        check(current == null && p.w == 48 && p.h == 48)
        current = v
    }
}
class ImageButton(ctx:Context):View(ctx) {
    var contentDescription = ""
    var background: Any? = null
    var elevation = 0f
    var callback:Runnable? = null
    var onClick:(()->Unit)? = null
    fun click() { onClick?.invoke() }
    fun postDelayed(r:Runnable,ms:Long) { check(ms==3000L); callback=r }
    fun removeCallbacks(r:Runnable) { if (callback === r) callback=null }
    fun setImageResource(id:Int) {}
    fun setColorFilter(c:Int) {}
    fun setPadding(a:Int,b:Int,c:Int,d:Int) {}
    fun setOnClickListener(listener:(()->Unit)?) { onClick=listener }
}
object Toast {
    const val LENGTH_SHORT=0
    var errors = 0
    fun makeText(c:Any,s:Int,d:Int) = this
    fun show() { errors++ }
}
package androidx.appcompat.app
class AlertDialog { var isShowing=true; fun dismiss() { isShowing=false } }
package com.google.android.material.dialog
import androidx.appcompat.app.AlertDialog
class MaterialAlertDialogBuilder(c:Any) {
    companion object { lateinit var select:(Int)->Unit; lateinit var labels:Array<String> }
    val dialog = AlertDialog()
    fun setTitle(id:Int) = this
    fun setNegativeButton(id:Int,cb:Any?) = this
    fun setItems(items:Array<String>,action:(Any,Int)->Unit):MaterialAlertDialogBuilder {
        labels=items
        select={i -> dialog.dismiss(); action(dialog,i)}
        return this
    }
    fun show() = dialog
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
package mozilla.components.feature.downloads
object MediaPlaylist {
    fun inspect(client: Any, address: String, audio: Boolean): String? =
        if (address.contains("complete.m3u8")) "audio/mpeg" else null
}
package mozilla.components.browser.state.action
import mozilla.components.browser.state.state.content.DownloadState
object ContentAction { data class UpdateDownloadAction(val id: String, val item: DownloadState) }
package mozilla.components.browser.state.state.content
data class DownloadState(val url: String, val contentType: String, val directoryPath: String,
    val sessionId: String, val skipConfirmation: Boolean, val id: String, val fileName: String?)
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
    fun optJSONArray(k: String) = values[k] as? JSONArray
    fun optBoolean(k: String) = values[k] == true
    fun optString(k: String) = values[k] as? String ?: ""
}
class JSONArray(val rows: List<JSONObject>) {
    fun length() = rows.size
    fun optJSONObject(i: Int) = rows.getOrNull(i)
}
package org.mozilla.fenix
object R { object string { const val black_media_audio = 1; const val black_media_video = 2; const val black_media_save = 3; const val black_media_silent = 4; const val black_media_unavailable = 5 } }
package org.mozilla.fenix.ext
val org.mozilla.fenix.browser.BaseBrowserFragment.requireComponents get() = components
package org.mozilla.fenix.settings.downloads
class DownloadLocationManager(settings: Any, resolver: Any) { val defaultLocation = "selected-directory" }
package org.mozilla.fenix.browser
import android.view.View
import androidx.lifecycle.*
import org.json.JSONArray
import android.widget.*
import com.google.android.material.dialog.MaterialAlertDialogBuilder as Picker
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
    val client = Unit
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
    val view = FrameLayout()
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
    val first = view.current!!
    first.callback!!.run()
    check(view.current == null && first.onClick == null)
    check(send(audio))
    val pending = view.current!!
    check(pending.contentDescription == "Save · 1:cdn.example.org · mp3" && host.queue.isEmpty())
    host.stateFlow.value = State(tab.copy(private = true))
    pending.click()
    until { view.current == null }
    check(!send(audio) && host.queue.isEmpty())
    host.stateFlow.value = State(tab)
    until { send(audio) }
    view.context.enabled = false
    view.current!!.click()
    check(host.queue.isEmpty() && !send(audio))
    view.context.enabled = true
    check(send(audio))
    view.current!!.click()
    until { host.queue.isNotEmpty() }
    val action = host.queue.single()
    check(action.id == tab.id && action.item.contentType == "audio/mpeg" && action.item.url == audio)
    check(!action.item.skipConfirmation && action.item.directoryPath == "selected-directory")
    check(action.item.id.startsWith("fb9-media-"))
    check(send("https://cdn.example.org/blocked.m3u8"))
    view.current!!.click()
    Picker.select(0)
    until { Toast.errors == 1 }
    check(host.queue.size == 1)
    check(send("https://cdn.example.org/complete.m3u8"))
    view.current!!.click()
    Picker.select(0)
    until { host.queue.size == 2 }
    check(host.queue.last().item.id.startsWith("fb9-hls-"))
    check(host.queue.last().item.fileName!!.endsWith(".mp3"))
    val other = JSONObject("url" to "https://cdn.example.org/resource?mime=video%2Fmp4",
        "type" to "video/mp4", "separate" to true)
    val multi = JSONObject("page" to page,"url" to audio,"audio" to true,
        "alternatives" to JSONArray(listOf(other)))
    check(Bridge.handler!!.onMessage(multi,tab.engineSession) == true)
    view.current!!.click()
    check(Picker.labels.last().startsWith("4:"))
    Picker.select(1)
    until { host.queue.size == 3 }
    check(host.queue.last().item.contentType == "video/mp4")
    val stale = Picker.select
    Bridge.handler!!.onMessage(JSONObject("page" to page,"clear" to true),tab.engineSession)
    stale(1)
    delay(25)
    check(host.queue.size == 3 && view.current == null)
    host.stateFlow.value = State(null)
    until { view.current == null }
    check(!send(audio))
    coroutineContext.cancelChildren()
    println("Media bridge verified with simulated lifecycle, stale recipient, privacy, click and download queue")
}
KT
java -Xmx420m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work/bin" "$src" "$(dirname "$src")/MediaChip.kt" "$work"/*.kt
java -cp "$cp:$work/bin" org.mozilla.fenix.browser.Fixture21Kt
