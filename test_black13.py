"""Verify release 13 UI wiring and restore boundaries on the patched tree."""
import re
import unittest
from xml.etree import ElementTree
from test_black5 import JAVA, MAIN, TREE

HOME = JAVA / "home"
SETTINGS = JAVA / "settings"


@unittest.skipUnless((SETTINGS / "ProfileTransfer.kt").exists(), "requires patched Fenix")
class BlackThirteenTest(unittest.TestCase):
    def test_shortcut_actions(self):
        board = (HOME / "topsites/ShortcutBoard.kt").read_text()
        self.assertIn("mozac_ic_settings_24", board)
        self.assertNotIn("Text(stringResource(R.string.shelf_manage)", board)
        self.assertIn("mozac_ic_sort_24", board)
        self.assertIn("shelf.orderedGroups.mapNotNull", board)
        self.assertIn("GroupPosition(shelf, name)", board)
        self.assertIn("fontSize = 21.sp", board)
        self.assertGreaterEqual(board.count("Modifier.size(20.dp)"), 3)
        for file in ("SearchBar", "HomepageHeader"):
            self.assertIn("Modifier.size(20.dp)", (HOME / f"ui/{file}.kt").read_text())

    def test_downloads(self):
        source = (SETTINGS / "downloads/DownloadsSettingsFragment.kt").read_text()
        body = source.split("private fun installManagerSettings()", 1)[1].split("private fun setUpDelete", 1)[0]
        for key in ("parallel", "parts", "wifi", "detectMedia"):
            self.assertLess(body.index('("' + key + '"'), body.index("lifecycleScope.launch"))
        self.assertLess(body.index("withContext(Dispatchers.IO)"), body.index("getSharedPreferences"))
        loc = source.split("private fun updateDownloadsLocationSummary()", 1)[1]
        self.assertLess(loc.index("withContext(Dispatchers.IO)"), loc.index("getFriendlyPath"))
        self.assertIn("locationJob?.cancel()", loc)
        self.assertIn("settings.downloadsDefaultLocation != stored", loc)

    def test_backup_paths(self):
        source = (SETTINGS / "ProfileTransfer.kt").read_text()
        for token in ("!it.content.private", "it.contextId == null", "AtomicFile", "app.noBackupFilesDir", "applyLocal(before, true)"):
            self.assertIn(token, source)
        self.assertLess(source.index("checkpoint(before, pass)"), source.index("applyLocal(data, replace)"))
        options = (SETTINGS / "BlackOptions.kt").read_text()
        self.assertLess(options.index("selectBackup(archive)"), options.index("profile.apply(selected"))
        self.assertLess(options.index("replace && !confirmReplace()"), options.index("profile.apply(selected"))
        self.assertIn("pass.fill(0.toChar())", options)
        self.assertIn("LauncherPins.show(host, phone, pins)", options)
        dao = (TREE / "mobile/android/android-components/components/feature/top-sites/src/main/java/mozilla/components/feature/top/sites/db/PinnedSiteDao.kt").read_text()
        self.assertIn("@Transaction\n    suspend fun replaceAll", dao)

    def test_allowlist(self):
        source = (SETTINGS / "BackupPreferences.kt").read_text()
        keys = set(re.findall(r'"(pref_key_[A-Za-z0-9_]+)"', source))
        actual = {v.text for v in ElementTree.parse(MAIN / "res/values/preference_keys.xml").getroot()}
        self.assertEqual(len(keys), 91)
        self.assertFalse(keys - actual)
        for token in ("password", "root_certs", "fxa_", "downloads_default_location", "permissions", "tokenserver", "accepted_google_lens"):
            self.assertNotIn(token, source)

    def test_translation(self):
        for lang in ("values", "values-fa"):
            res = ElementTree.parse(MAIN / "res" / lang / "black.xml")
            for key in ("black_full_save", "black_full_load", "black_previous", "black_replace_warning", "shelf_position"):
                self.assertTrue(res.find(f"string[@name='{key}']").text)
