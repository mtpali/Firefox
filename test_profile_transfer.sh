#!/usr/bin/env bash
# Execute ProfileTransfer with in-memory stores. The real Room and Android UI still require a device.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
base=$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix
ac=$FENIX_TREE/mobile/android/android-components/components/feature/top-sites/src/main/java/mozilla/components/feature/top/sites
classes=$DEPS/gradle-dist/lib
compiler=$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar
cp="$classes/kotlin-stdlib-2.4.21.jar:$classes/kotlinx-coroutines-core-jvm-1.10.2.jar"
awk -v path="$work" '/^package / {file=path "/Fixture" (++n) ".kt"} {print >file}' <<'KT'
package android.content
import java.io.File
import org.mozilla.fenix.ext.Components
import org.mozilla.fenix.home.topsites.BlackHome
internal class Context(val noBackupFilesDir: File) {
    val scope = Components()
    val prefs = SharedPreferences()
    var home = BlackHome.Layout(false, emptyList(), org.mozilla.fenix.home.topsites.ShortcutShelf())
    fun getSharedPreferences(name: String, mode: Int) = prefs
    fun getString(id: Int) = "firefox"
}
internal class SharedPreferences {
    val all = mutableMapOf<String, Any>()
    fun edit() = this
    fun putBoolean(k:String, v:Boolean) { all[k] = v }
    fun putInt(k:String, v:Int) { all[k] = v }
    fun putFloat(k:String, v:Float) { all[k] = v }
    fun putString(k:String, v:String) { all[k] = v }
    fun remove(k:String) { all.remove(k) }
    fun commit() = true
}
package android.util
import java.io.*
internal class AtomicFile(val file: File) {
    fun startWrite() = file.outputStream()
    fun finishWrite(out: FileOutputStream) = out.close()
    fun failWrite(out: FileOutputStream) = out.close()
    fun openRead() = file.inputStream()
}
package mozilla.appservices.places
enum class BookmarkRoot(val id: String) { Mobile("mobile") }
package mozilla.components.concept.storage
data class BookmarkNode(val title: String?, val url: String?, val children: List<BookmarkNode>? = null)
package org.mozilla.fenix
object R { object string { const val app_name = 1 } }
package org.mozilla.fenix.ext
import android.content.*
import mozilla.components.concept.storage.BookmarkNode
import mozilla.components.feature.top.sites.TopSite
internal val Context.components get() = scope
internal class Components {
    val settings = Settings()
    val core = Core()
}
internal class Settings { val preferences = SharedPreferences() }
internal class Core {
    val pinnedSiteStorage = Pins()
    val topSitesStorage = pinnedSiteStorage
    val bookmarksStorage = Bookmarks()
    val store = this
    val state get() = this
    val tabs = listOf(Tab(null,false), Tab("space",false), Tab(null,true))
}
internal class Tab(val contextId: String?, val private: Boolean) {
    val title = "Tab"
    val url = "https://example.test/$contextId/$private"
    val content get() = this
}
internal class Pins {
    val entries = mutableListOf<TopSite>()
    var uid = 0L
    fun getPinnedSites() = entries.toList()
    fun addTopSites(items:List<Pair<String,String>>, isDefault:Boolean) {
        items.forEach { entries.add(TopSite.Pinned(++uid, it.first, it.second, null)) }
    }
    fun restorePinnedSites(items:List<Pair<String,String>>): List<Long> {
        entries.clear()
        addTopSites(items,false)
        return entries.map { it.id!! }
    }
}
internal class Bookmarks {
    var fail = false
    var folderCreated = false
    fun getTree(id:String, recursive:Boolean) = Result.success<BookmarkNode?>(BookmarkNode("Root",null,
        listOf(BookmarkNode("Sample","https://sample.test"), BookmarkNode("Internal","about:config"))))
    fun addFolder(id:String, name:String): Result<String> { folderCreated=true; return Result.success("new") }
    fun addItem(id:String, url:String, title:String, pos:Int?): Result<Unit> =
        if (fail) Result.failure(IllegalStateException()) else Result.success(Unit)
    fun deleteNode(id:String) {folderCreated = false}
}
package org.mozilla.fenix.home.topsites
import android.content.Context
internal object BlackHome {
    data class Layout(val list: Boolean, val ids: List<Long>, val shelf:ShortcutShelf)
    fun snapshot(app:Context) = app.home
    fun restoreShelf(app:Context, data:Layout) { app.home=data }
    fun restore(app:Context, ids:List<Long>) { app.home=app.home.copy(ids=ids) }
}
package org.mozilla.fenix.settings
import android.content.Context
import java.io.File
import org.mozilla.fenix.ext.components
import org.mozilla.fenix.home.topsites.*
import kotlinx.coroutines.runBlocking
internal object LauncherPins {
    fun current(app:Context) = listOf("Phone" to "https://phone.example")
}
fun main(args:Array<String>) = runBlocking {
    val app = Context(File(args[0]))
    val core = app.components.core
    val service = ProfileTransfer(app)
    val existing = "one" to "https://old.example"
    val imported = "two" to "https://new.example"
    core.topSitesStorage.addTopSites(listOf(existing),false)
    app.prefs.all.putAll(mapOf("parallel" to 3,"wifi" to true))
    app.components.settings.preferences.all["account"] = "untouched"
    val pass = "Synthetic-Test-13".toCharArray()
    val original = service.capture(BackupSection.entries.toSet())
    check(original.links!!.map { it.second } == listOf("https://sample.test","https://example.test/null/false"))
    check(original.phone!!.size == 1 && original.preferences!!.size == 2)
    val shelf = ShortcutShelf(listOf("مهم")).moveGroup("",-1).change(setOf(7L)) { it.copy(star=true,group="مهم") }
    val backup = FullBackup(mapOf("parallel" to 1),
        ShelfBackup(listOf(imported), listOf(7L), shelf, true, listOf(7L)))
    service.apply(backup,false,pass)
    check(service.pins().entries == listOf(imported,existing))
    check(app.prefs.all["wifi"] == true && app.prefs.all["parallel"] == 1)
    check(service.recovery(pass) == original.select(backup.sections))
    service.apply(backup,true,pass)
    check(service.pins().entries == listOf(imported))
    check(service.pins().shelf!![service.pins().keys.first()].star)
    check("wifi" !in app.prefs.all && app.components.settings.preferences.all["account"] == "untouched")
    val safety = service.recovery(pass)
    service.apply(safety,true,pass)
    check(service.pins().entries == listOf(imported,existing))
    core.bookmarksStorage.fail = true
    check(runCatching { service.apply(original,true,pass) }.isFailure)
    check(!core.bookmarksStorage.folderCreated)
    check(service.pins().entries == listOf(imported,existing) && app.prefs.all["parallel"] == 1)
    println("Passed: ProfileTransfer merge, replace, recovery, failed bookmark rollback, profile key boundaries and private tab exclusions")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$work"/*.kt "$ac/TopSite.kt" "$base/home/topsites"/{ShortcutShelf,PinnedOrder}.kt "$base"/settings/{FullBackup,BackupPreferences,LauncherLinks,ShortcutArchive,ProfileTransfer}.kt
java -Xmx192m -cp "$cp:$work" org.mozilla.fenix.settings.Fixture8Kt "$work"
