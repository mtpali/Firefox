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
javac -proc:none -cp "$cp" -d "$work" "$(dirname "$0")/TestLauncherPins.java"
java "-javaagent:$mockito" -cp "$cp" TestLauncherPins
