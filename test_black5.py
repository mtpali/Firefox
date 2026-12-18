"""Source regressions for Black 5. Use FENIX_TREE pointing at the patched source tree."""
import os
from pathlib import Path
import unittest

TREE = Path(os.getenv("FENIX_TREE", "mozilla"))
MAIN = TREE / "mobile/android/fenix/app/src/main"
JAVA = MAIN / "java/org/mozilla/fenix"
DOWNLOADS = TREE / "mobile/android/android-components/components/feature/downloads/src/main/java/mozilla/components/feature/downloads"


@unittest.skipUnless((JAVA / "settings/BlackOptions.kt").is_file(), "needs patched Fenix")
class BlackFiveTest(unittest.TestCase):
    def test_strict_home_read(self):
        src = (JAVA / "home/topsites/TopSites.kt").read_text()
        self.assertNotIn("getSharedPreferences", src)
        self.assertIn("BlackHome.layout.collectAsState()", src)
        io = (JAVA / "home/topsites/BlackHome.kt").read_text().split("fun save(", 1)[0]
        self.assertIn("withContext(Dispatchers.IO)", io)
        self.assertLess(io.index("withContext(Dispatchers.IO)"), io.index("getSharedPreferences"))
        self.assertEqual(io.count('getBoolean("list"'), 1)
        self.assertIn("unregisterOnSharedPreferenceChangeListener", io)
        self.assertNotIn("allowThreadDiskReads", src)
        self.assertIn("components.strictMode.enableStrictMode(true)", (JAVA / "FenixApplication.kt").read_text())

    def test_launcher(self):
        self.assertNotIn("android.app.shortcuts", (MAIN / "AndroidManifest.xml").read_text())
        self.assertEqual(list(MAIN.parent.glob("*/res/xml/shortcuts.xml")), [])
        self.assertNotIn("uninstallSurveyManager", (JAVA / "HomeActivity.kt").read_text())
        self.assertIn("requestPinShortcut", (JAVA / "settings/LauncherPins.kt").read_text())

    def test_downloads(self):
        service = (DOWNLOADS / "AbstractFetchDownloadService.kt").read_text()
        for code in ('getInt("parts", 8)', "Request.CookiePolicy.OMIT", "download.private", "If-Range",
                     "setDownloadJobStatus(currentDownloadJobState, PAUSED)", "ACTION_CANCEL"):
            self.assertIn(code, service)
        self.assertNotIn("BlackPace", service)
        self.assertNotIn('getInt("speed"', service)
        self.assertLess(service.index("outStream.write(data"), service.index("currentBytesCopied += bytesRead"))
        self.assertIn("R.string.black_cancel", (JAVA / "downloads/listscreen/ui/FileListItem.kt").read_text())

    def test_sections(self):
        src = (JAVA / "settings/BlackTools.kt").read_text()
        for section in ("profiles", "browser", "phone", "backup"):
            self.assertIn("R.string.black_group_" + section, src)
        self.assertNotIn("R.string.black_group_downloads", src)
        self.assertIn("R.string.black_group_downloads", (JAVA / "settings/downloads/DownloadsSettingsFragment.kt").read_text())
        self.assertIn("row.isVisible = expanded == section", src)
        self.assertNotIn('number("speed"', src)
