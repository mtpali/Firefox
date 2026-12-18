#!/usr/bin/env bash
# Compare the two real Kotlin filter bodies without simulating Compose layout.
set -euo pipefail
: "${FENIX_TREE:?}" "${DEPS:?}"
root=$(cd "$(dirname "$0")" && pwd)
rel=mobile/android/fenix/app/src/main/java/org/mozilla/fenix/home/topsites/ShortcutBoard.kt
J=$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix
H=$J/home/topsites
A=$FENIX_TREE/mobile/android/android-components/components
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar"
mkdir -p "$work/$(dirname "$rel")"
cp "$FENIX_TREE/$rel" "$work/$rel"
(cd "$work" && git apply -R --include="$rel" "$root/patches/0045-backup-and-home-controls.patch")
(cd "$work" && git apply -R --include="$rel" "$root/patches/0044-compact-home-and-lens.patch")
cp "$work/$rel" "$work/old.kt"
python3 - "$work" "$H" <<'PY'
from pathlib import Path
import sys
w,h=map(Path,sys.argv[1:])
def block(p):
 s=p.read_text()
 return s[s.index('    val grouped = remember' if 'val grouped = remember' in s else '    val groups = remember'):s.index('    fun reset()')]
out='''package org.mozilla.fenix.home.topsites
import mozilla.components.feature.top.sites.TopSite
private fun <T> remember(vararg ignored: Any?, block: () -> T) = block()
'''
for name,file in [('old',w/'old.kt'),('current',h/'ShortcutBoard.kt')]:
 out+=f'private fun {name}(sites: List<TopSite>, shelf: ShortcutShelf, query: String, stars: Boolean, none: String): List<Pair<String,List<TopSite>>> {{\n'+block(file)+'    return groups\n}\n'
out+='''
fun main() {
    val groups = listOf("سلام", "WORK", "خالی", "یادگیری", "امروز", "School")
    val urls = (1L..2000L).map { TopSite.Pinned(it, if (it%17L == 0L) null else "میانبر $it", "https://example.test/number/$it", null) }
    val picks = (1L..2000L).associateWith { PinOptions(group = (groups.filterNot { it == "خالی" } + "")[(it%6L).toInt()],star = it % 11L == 0L) }
    val shelf = ShortcutShelf(groups, setOf("سلام", ""), picks)
    var count = 0
    for (sites in listOf(emptyList(), urls.take(1), urls.take(39), urls.take(500), urls, urls.reversed())) {
        for (stars in listOf(false, true)) for (none in listOf("بدون دسته‌بندی", "Uncategorized", "منابع")) {
            for (query in listOf("","  ", " امروز ","sCh","ترکیب","دسته","UNCAT","منابع","میانبر 1","WORK","سلام","Test/NUMBER","/123","یادگیری","خالی")) {
                val a = old(sites, shelf, query, stars, none)
                val b = current(sites, shelf, query, stars, none)
                check(a == b)
                if (query.isBlank() && !stars) check(b.sumOf { it.second.size } == sites.size)
                count++
            }
        }
    }
    println("$count comparisons matched across 0..2000 shortcuts including custom titles, blank groups, favorite filters, RTL and reverse order")
}
'''
(w/'Comparison.kt').write_text(out)
PY
java -Xmx360m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" "$work/Comparison.kt" "$H/ShortcutShelf.kt" "$H/PinnedOrder.kt" "$A/feature/top-sites/src/main/java/mozilla/components/feature/top/sites/TopSite.kt" "$J/settings/ShortcutArchive.kt"
java -Xmx180m -cp "$cp:$work" org.mozilla.fenix.home.topsites.ComparisonKt
