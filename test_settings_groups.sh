#!/usr/bin/env bash
set -euo pipefail
: "${FENIX_TREE:?path to compiled Fenix checkout}"
: "${DEPS:?path to android-gradle-dependencies}"
: "${ANDROID_HOME:?path to Android SDK}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
variant=${VARIANT:-debug}
case "$variant" in debug|release) ;; *) echo "Use debug or release" >&2;exit 2;; esac
classes="$FENIX_TREE/obj-android/gradle/build/mobile/android/fenix/app/intermediates/built_in_kotlinc/$variant/compile${variant^}Kotlin/classes"
c=$DEPS/central
mockito=$c/org/mockito/mockito-core/5.24.0/mockito-core-5.24.0.jar
cp="$work:$classes:$ANDROID_HOME/platforms/android-37.2/android.jar:$DEPS/gradle-dist/lib/kotlin-stdlib-2.4.21.jar:$mockito:$c/net/bytebuddy/byte-buddy/1.18.2/byte-buddy-1.18.2.jar:$c/net/bytebuddy/byte-buddy-agent/1.18.2/byte-buddy-agent-1.18.2.jar:$c/org/objenesis/objenesis/3.4/objenesis-3.4.jar"
base="$FENIX_TREE/obj-android/gradle/build/mobile/android/fenix/app/intermediates"
rjar=$(find "$base/compile_r_class_jar" -name R.jar -path "*/$variant/*" -print -quit)
test -s "$rjar"
a="$DEPS/google/androidx"
for aar in preference/preference/1.2.1/preference-1.2.1 core/core/1.19.1/core-1.19.1 \
           recyclerview/recyclerview/1.4.0/recyclerview-1.4.0 customview/customview/1.2.0/customview-1.2.0; do
    unzip -p "$a/$aar.aar" classes.jar > "$work/$(basename "$aar").jar"
done
cp="$cp:$work/*:$rjar:$a/collection/collection-jvm/1.6.0/collection-jvm-1.6.0.jar"
javac -proc:none -nowarn -cp "$cp" -d "$work" "$(dirname "$0")/TestSettingsGroups.java"
java -Xmx192m "-javaagent:$mockito" -cp "$cp" TestSettingsGroups
