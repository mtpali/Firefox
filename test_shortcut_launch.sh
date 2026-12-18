#!/usr/bin/env bash
# Execute the production shortcut launcher and Mozilla installability predicate against JVM doubles.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$classes/kotlinx-coroutines-core-jvm-1.10.2.jar"
base="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix"
ac="$FENIX_TREE/mobile/android/android-components/components/feature/pwa/src/main/java/mozilla/components/feature/pwa"
awk -v path="$work" '/^package / {file=path "/Fixture" (++n) ".kt"} {print >file}' <<'KT'
package android.app
import android.content.Intent
class Activity {
    var isDestroyed = false
    val isFinishing = false
    val packageName = "demo"
    val launched = mutableListOf<Intent>()
    var fail = false
    fun startActivity(intent: Intent) {
        if (fail) error("no handler")
        launched.add(intent)
    }
}
package android.content
class Intent(val action: String, val url: String) {
    var target = ""
    var override: String? = null
    fun setPackage(s: String) = apply { target = s }
    fun addFlags(i: Int) = apply { check(i == FLAG_ACTIVITY_NEW_DOCUMENT) }
    companion object { const val FLAG_ACTIVITY_NEW_DOCUMENT = 1 }
}
package android.widget
object Toast {
    const val LENGTH_LONG = 1
    var count = 0
    fun makeText(a: android.app.Activity, res: Int, duration: Int) = this
    fun show() { count++ }
}
package androidx.core.net
fun String.toUri() = this
package mozilla.components.concept.engine
class EngineSession {
    val settings = Settings()
    class Settings { var userAgentString: String? = "prior" }
    interface Observer {
        fun onLocationChange(url: String, hasUserGesture: Boolean)
        fun onLoadRequest(url: String, triggeredByRedirect: Boolean, triggeredByWebContent: Boolean)
    }
    var observer: Observer? = null
    fun register(o: Observer) { observer = o }
    fun unregister(o: Observer) { check(o == observer); observer = null }
}
package mozilla.components.concept.engine.manifest
data class WebAppManifest(val startUrl: String, val scope: String?, val display: DisplayMode, val big: Boolean = true) {
    enum class DisplayMode { STANDALONE, FULLSCREEN, BROWSER }
    fun hasLargeIcons() = big
}
package mozilla.components.browser.state.state
import mozilla.components.concept.engine.manifest.WebAppManifest
data class SessionState(val content: Content, val contextId: String? = null)
data class Content(val url: String, val webAppManifest: WebAppManifest?, val private: Boolean = false, val isSecure: Boolean = true) {
    val securityInfo get() = this
}
package mozilla.components.feature.pwa.ext
fun android.content.Intent.putUrlOverride(url: String) = apply { override = url }
package mozilla.components.feature.pwa.intent
object WebAppIntentProcessor { const val ACTION_VIEW_PWA = "test.pwa" }
package org.mozilla.fenix
object R { object string { const val shelf_fallback = 1 } }
package org.mozilla.fenix.ext
import mozilla.components.browser.state.state.SessionState
import mozilla.components.concept.engine.manifest.WebAppManifest
val android.app.Activity.components get() = Fixture
object Fixture {
    val core get() = this
    val store get() = this
    val state get() = this
    val webAppManifestStorage get() = this
    var tabs = listOf<SessionState>()
    var saved = listOf<WebAppManifest>()
    suspend fun loadManifest(url: String) = saved.firstOrNull { it.startUrl == url }
    suspend fun loadManifestsByScope(url: String) = saved
    suspend fun saveManifest(m: WebAppManifest) { saved = listOf(m) }
}
KT
cat > "$work/Check.kt" <<'KT'
package org.mozilla.fenix.home.topsites
import mozilla.components.browser.state.state.*
import mozilla.components.concept.engine.EngineSession
import mozilla.components.concept.engine.manifest.WebAppManifest
import mozilla.components.concept.engine.manifest.WebAppManifest.DisplayMode.*
import org.mozilla.fenix.ext.Fixture
import android.widget.Toast
import kotlinx.coroutines.runBlocking
fun main() = runBlocking {
    val activity = android.app.Activity()
    val start = "https://example.test/shop/main"
    val url = "https://example.test/shop/account"
    val app = WebAppManifest(start, "https://example.test/shop/", STANDALONE)
    val page = Content(start, app)
    for (tab in listOf(SessionState(page, "other"), SessionState(page.copy(private = true)),
        SessionState(page.copy(isSecure = false)), SessionState(page.copy(webAppManifest = app.copy(big = false))),
        SessionState(page.copy(webAppManifest = app.copy(display = BROWSER))),
        SessionState(page.copy(webAppManifest = app.copy(startUrl = "https://other.test/"))))) {
        Fixture.tabs = listOf(tab)
        check(!activity.launchWebShortcut(url, OpenMode.AUTO))
    }
    check(Toast.count == 0 && activity.launched.isEmpty() && Fixture.saved.isEmpty())
    Fixture.tabs = listOf(SessionState(page))
    check(!activity.launchWebShortcut(url, OpenMode.FULLSCREEN))
    check(Toast.count == 1)
    check(activity.launchWebShortcut(url, OpenMode.APP))
    val intent = activity.launched.single()
    check(intent.url == start && intent.override == url && intent.target == activity.packageName)
    Fixture.tabs = emptyList()
    check(activity.launchWebShortcut(start, OpenMode.AUTO))
    check(!activity.launchWebShortcut("https://example.test/other", OpenMode.APP))
    Fixture.saved = listOf(app.copy(display = FULLSCREEN))
    check(activity.launchWebShortcut(url, OpenMode.FULLSCREEN))
    activity.fail = true
    check(!activity.launchWebShortcut(url, OpenMode.APP))
    val session = EngineSession()
    session.useShortcutAgent(start, "Test/1")
    session.observer!!.onLocationChange(url, true)
    check(session.settings.userAgentString == "Test/1")
    session.observer!!.onLoadRequest("https://other.test/", true, true)
    check(session.settings.userAgentString == "prior" && session.observer == null)
    println("Passed: real launch function with doubles, active/saved PWA, deep link, fullscreen, browser fallback, private/context exclusions, insecure/invalid manifests, origin change and tab agent reset")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$work"/*.kt "$base/home/topsites"/{ShortcutShelf,ShortcutLaunch}.kt "$base/settings/ShortcutArchive.kt" "$ac/ext/SessionState.kt"
java -cp "$cp:$work" org.mozilla.fenix.home.topsites.CheckKt
