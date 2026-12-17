#!/usr/bin/env bash
set -euo pipefail
: "${FENIX_TREE:?set FENIX_TREE to the patched Mozilla root}"
: "${DEPS:?set DEPS to the extracted android-gradle-dependencies directory}"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar:$DEPS/central/junit/junit/4.13.2/junit-4.13.2.jar:$DEPS/central/org/hamcrest/hamcrest-core/1.3/hamcrest-core-1.3.jar"
cd "$FENIX_TREE/mobile/android"
app=fenix/app/src
ac=android-components/components/feature/downloads/src
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$build" \
    "android-components/components/feature/top-sites/src/main/java/mozilla/components/feature/top/sites/TopSite.kt" \
    "$app/main/java/org/mozilla/fenix/home/topsites/PinnedOrder.kt" \
    "$app/test/java/org/mozilla/fenix/home/topsites/PinnedOrderTest.kt" \
    "$app/main/java/org/mozilla/fenix/settings/PortablePreferences.kt" \
    "$app/test/java/org/mozilla/fenix/settings/PortablePreferencesTest.kt" \
    "$app/main/java/org/mozilla/fenix/settings/LauncherLinks.kt" \
    "$app/main/java/org/mozilla/fenix/black/ProfileSpace.kt" \
    "$app/test/java/org/mozilla/fenix/settings/BlackFourTest.kt" \
    "$app/main/java/org/mozilla/fenix/settings/ShortcutArchive.kt" \
    "$app/test/java/org/mozilla/fenix/settings/ShortcutArchiveTest.kt" \
    "$ac/main/java/mozilla/components/feature/downloads/BlackTransfer.kt" \
    "$ac/test/java/mozilla/components/feature/downloads/BlackTransferTest.kt"
java -cp "$cp:$build" org.junit.runner.JUnitCore org.mozilla.fenix.home.topsites.PinnedOrderTest org.mozilla.fenix.settings.PortablePreferencesTest org.mozilla.fenix.settings.BlackFourTest org.mozilla.fenix.settings.ShortcutArchiveTest mozilla.components.feature.downloads.BlackTransferTest
