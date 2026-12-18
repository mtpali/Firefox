#!/usr/bin/env bash
# Offline alternative for context/path and cold-read tests. These are JVM doubles, not an Android runtime.
set -euo pipefail
: "${ANDROID_HOME:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
base=$(cd "$(dirname "$0")" && pwd)
sdk="$ANDROID_HOME/platforms/android-37.2/android.jar"
cat > "$work/Context.java" <<'JAVA'
package android.content;
import java.io.File;
import android.database.DatabaseErrorHandler;
import android.database.sqlite.SQLiteDatabase;
public class Context {
    public Context getApplicationContext() { throw new UnsupportedOperationException(); }
    public SharedPreferences getSharedPreferences(String name, int mode) { throw new UnsupportedOperationException(); }
    public boolean deleteSharedPreferences(String name) { throw new UnsupportedOperationException(); }
    public File getFilesDir() { throw new UnsupportedOperationException(); }
    public File getCacheDir() { throw new UnsupportedOperationException(); }
    public File getNoBackupFilesDir() { throw new UnsupportedOperationException(); }
    public File getDatabasePath(String name) { throw new UnsupportedOperationException(); }
    public SQLiteDatabase openOrCreateDatabase(String name, int mode, SQLiteDatabase.CursorFactory factory) { throw new UnsupportedOperationException(); }
    public SQLiteDatabase openOrCreateDatabase(String name, int mode, SQLiteDatabase.CursorFactory factory, DatabaseErrorHandler handler) { throw new UnsupportedOperationException(); }
    public boolean deleteDatabase(String name) { throw new UnsupportedOperationException(); }
    public String[] databaseList() { throw new UnsupportedOperationException(); }
}
JAVA
cat > "$work/ContextWrapper.java" <<'JAVA'
package android.content;
public class ContextWrapper extends Context {
    private final Context base;
    public ContextWrapper(Context base) { this.base = base; }
    public Context getBaseContext() { return base; }
}
JAVA
javac -proc:none -cp "$sdk" -d "$work" "$work"/*.java
export ANDROID_ALL="$work:$sdk"
bash "$base/test_home_observer.sh"
bash "$base/test_profile_context.sh"
