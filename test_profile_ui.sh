#!/usr/bin/env bash
# Compile the production profile controller against small dialog/context doubles.
# Real Kotlin coroutines and file operations, synthetic app data only.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/black"
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$DEPS/central/org/jetbrains/kotlinx/kotlinx-coroutines-core-jvm/1.10.2/kotlinx-coroutines-core-jvm-1.10.2.jar"
cd "$work"
python3 - "$src" <<'PY'
from pathlib import Path
import re,sys
src=Path(sys.argv[1])/'BlackProfiles.kt'
keys=sorted(set(re.findall(r'R.string.(black_\w+)',src.read_text())))
Path('R.kt').write_text('package org.mozilla.fenix\nobject R { object string {\n'+
    ''.join(f'const val {key} = {i+10}\n' for i,key in enumerate(keys))+'}}')
PY
cat > doubles <<'KT'
package android
object R { object string { const val cancel=1; const val ok=2 } }
package android.content
import java.io.File
object DialogInterface { const val BUTTON_POSITIVE=1 }
class SharedPreferences {
    val all = mutableMapOf<String, Any>()
    fun contains(k:String)=all.containsKey(k)
    fun getString(k:String,d:String?)=all[k] as? String ?: d
    fun getBoolean(k:String,d:Boolean)=all[k] as? Boolean ?: d
    fun edit()=Editor()
    inner class Editor {
        val updates=mutableMapOf<String,Any?>()
        fun putString(k:String,v:String)=also { updates[k]=v }
        fun putBoolean(k:String,v:Boolean)=also { updates[k]=v }
        fun remove(k:String)=also { updates[k]=null }
        fun commit():Boolean { updates.forEach { (k,v)-> if(v==null) all.remove(k) else all[k]=v };return true }
        fun apply(){ commit() }
    }
}
open class Context(val dataDir:File) {
    companion object { const val MODE_PRIVATE=0 }
    val cacheDir=File(dataDir,"cache")
    val filesDir=File(dataDir,"files")
    val noBackupFilesDir=File(dataDir,"no_backup")
    val applicationContext get()=this
    val packageManager get()=this
    val packageName="demo"
    val prefs=SharedPreferences()
    fun getSharedPreferences(name:String,mode:Int):SharedPreferences { check(name=="black_profile_catalog");return prefs }
    fun getString(id:Int,vararg a:Any)=id.toString()
    fun getLaunchIntentForPackage(p:String):Intent?=null
    fun startActivity(i:Intent):Unit = error("unexpected restart")
}
class Intent { val component="launch"; companion object { fun makeRestartActivityTask(a:String)=Intent() } }
package android.os
object Process { fun myPid()=1;fun killProcess(i:Int):Unit=error("kill") }
package android.text.format
object Formatter { fun formatFileSize(c:Any,n:Long)=n.toString() }
package android.text
object InputType { const val TYPE_CLASS_TEXT=1; const val TYPE_TEXT_FLAG_NO_SUGGESTIONS=2 }
object InputFilter { class LengthFilter(n:Int) }
package android.widget
class EditText(c:Any) {
    var isSingleLine=false; var isSaveEnabled=false; var inputType=0
    var filters=emptyArray<android.text.InputFilter.LengthFilter>()
    var listener:(String)->Unit={}
    var value=""
    val text get()=value
    fun setText(s:String) { value=s; listener(s) }
}
object Toast {
    const val LENGTH_LONG=1
    var last=0
    fun makeText(c:Any,t:Int,l:Int)=also { last=t }
    fun show() {}
}
package androidx.core.widget
fun android.widget.EditText.doAfterTextChanged(cb:(String)->Unit) { listener=cb }
package androidx.preference
class PreferenceFragmentCompat(val ctx:android.content.Context) {
    val isResumed=true; val isAdded=true
    fun requireContext()=ctx
}
package androidx.lifecycle
import kotlinx.coroutines.*
val scope = CoroutineScope(Dispatchers.Unconfined + SupervisorJob())
val androidx.preference.PreferenceFragmentCompat.lifecycleScope get()=scope
package mozilla.components.browser.state.state.content
class DownloadState(val status:Status) { enum class Status { DOWNLOADING, INITIATED } }
package org.mozilla.fenix.ext
object Core {
    val core get()=this
    val store get()=this
    val state get()=this
    val sessionStorage get()=this
    val restoreComplete=true
    val downloads=emptyMap<String,mozilla.components.browser.state.state.content.DownloadState>()
    fun save(s:Any)=true
}
val android.content.Context.components get()=Core
package com.google.android.material.dialog
import android.widget.EditText
class MaterialAlertDialogBuilder(c:Any) {
    companion object { lateinit var last:MaterialAlertDialogBuilder }
    var isEnabled=true; var isShowing=false
    var items=listOf<String>()
    lateinit var choose:(Any,Int)->Unit
    var ok:((Any,Int)->Unit)?=null
    lateinit var field:EditText
    fun setTitle(s:Any)=this
    fun setMessage(s:Any)=this
    fun setItems(a:Array<String>,f:(Any,Int)->Unit)=also { items=a.toList(); choose=f }
    fun setNegativeButton(t:Int,f:Any?)=this
    fun setPositiveButton(t:Int,f:((Any,Int)->Unit)?)=also {ok=f}
    fun setView(v:EditText)=also { field=v }
    fun setCancelable(b:Boolean)=this
    fun show()=also {last=this;isShowing=true}
    fun dismiss(){isShowing=false}
    fun getButton(i:Int)=this
    fun setOnDismissListener(cb:()->Unit){}
}
KT
awk '/^package /{f="stub"++n".kt"} {print > f}' doubles
cat > Check.kt <<'KT'
package org.mozilla.fenix.black
import android.content.Context
import androidx.preference.PreferenceFragmentCompat
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import org.mozilla.fenix.R.string as S
import java.io.File
import java.util.UUID
import java.nio.file.Files
import kotlinx.coroutines.*

internal class ProfileContext(c:Context, val s:ProfileSpace):Context(c.dataDir)
private val dialog get()=MaterialAlertDialogBuilder.last
private fun pick(label:String) {
    val pos=dialog.items.indexOf(label)
    check(pos>=0) { "Missing $label in ${dialog.items}" }
    dialog.choose(dialog,pos)
}
private fun accept() { check(dialog.isEnabled); dialog.ok!!(dialog,1) }
fun main()=runBlocking {
    val ctx=Context(File("sandbox").absoluteFile)
    val host=PreferenceFragmentCompat(ctx)
    val a=UUID.randomUUID().toString()
    val b=UUID.randomUUID().toString()
    val catalog=ctx.prefs.all
    catalog.putAll(mapOf("selected" to a, "name.$a" to "First", "name.$b" to "دوم", "ready.$a" to true, "ready.$b" to true))
    val original=catalog.toMap()
    val keep=File(ProfileSpace(a).directory(ctx.noBackupFilesDir,"files"),"demo").apply {writeText("stay")}
    val victim=File(ProfileSpace(b).directory(ctx.noBackupFilesDir,"files"),"demo").apply {writeText("test")}
    fun menu(s:String) { BlackProfiles.show(host);pick(s) }
    suspend fun applyAction(action:Int) {
        menu("دوم")
        pick(action.toString())
        accept()
        check(!dialog.isEnabled)
        dialog.field.setText("First")
        check(!dialog.isEnabled)
        dialog.field.setText("دوم")
        accept()
        androidx.lifecycle.scope.coroutineContext.job.children.toList().joinAll()
    }
    check((BlackProfiles.attach(ctx) as ProfileContext).s.id==a)
    BlackProfiles.onReady()
    for (name in listOf(S.black_main_profile.toString(),"✓  First")) {
        menu(name)
        check(S.black_profile_delete.toString() !in dialog.items && S.black_profile_reset.toString() !in dialog.items)
    }
    menu("دوم")
    pick(S.black_profile_delete.toString())
    accept()
    dialog.field.setText("دوم ")
    check(!dialog.isEnabled && victim.exists() && catalog==original)
    applyAction(S.black_profile_reset)
    val fresh=catalog.filterValues { it=="دوم" }.keys.single().removePrefix("name.")
    check(fresh!=b && !victim.exists() && "name.$b" !in catalog && "ready.$b" !in catalog)
    check(keep.readText()=="stay" && catalog["selected"]==a)
    val link=File(ctx.noBackupFilesDir,"black_profiles/$fresh").toPath()
    Files.createSymbolicLink(link,keep.parentFile.toPath())
    applyAction(S.black_profile_delete)
    check(catalog["cleanup.$fresh"]==true && keep.exists())
    check((BlackProfiles.attach(ctx) as ProfileContext).s.id==a)
    menu("دوم")
    check(S.black_switch.toString() !in dialog.items)
    Files.delete(link)
    applyAction(S.black_profile_delete)
    check(catalog==original.filterKeys { !it.endsWith(b) })
    check(keep.readText()=="stay")
    println("Controller passed: v9 startup, original/active guards, wrong name, Persian reset, interrupted cleanup, restart, retry and deletion")
}
KT
java -Xmx416m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d . "$src/ProfileSpace.kt" "$src/ProfileFiles.kt" "$src/BlackProfiles.kt" ./*.kt
java -cp "$cp:." org.mozilla.fenix.black.CheckKt
