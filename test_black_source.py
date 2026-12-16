"""Tests that can run on the extracted tree after applying the Black patch series."""
from pathlib import Path
import os
import unittest
from xml.etree import ElementTree

APP = Path(os.getenv("FENIX_TREE", "mozilla")) / "mobile/android/fenix/app"
MAIN = APP / "src/main"
CODE = MAIN / "java/org/mozilla/fenix"


@unittest.skipUnless((CODE / "settings/BlackOptions.kt").exists(), "requires patched Fenix")
class BlackSourceTests(unittest.TestCase):
    def test_removed_settings(self):
        prefs = ElementTree.parse(MAIN / "res/xml/preferences.xml")
        keys = {e.get("{http://schemas.android.com/apk/res/android}key") for e in prefs.iter()}
        source = (CODE / "settings/SettingsFragment.kt").read_text()
        for name in ("sync_debug", "ai_controls", "data_choices", "firefox_labs", "rate", "about"):
            self.assertNotIn("@string/pref_key_" + name, keys)
            self.assertNotIn("R.string.pref_key_" + name, source)

    def test_no_search_entries(self):
        providers = (CODE / "components/SettingsSearchProviders.kt").read_text()
        for name in ("DataChoicesSearchProvider", "AIControlsSearchProvider", "FirefoxLabsSettingsSearchProvider"):
            self.assertNotIn(name, providers)

    def test_persian_parity(self):
        def keys(folder):
            return {row.get("name") for row in ElementTree.parse(MAIN / f"res/{folder}/black.xml").getroot()}
        self.assertTrue(keys("values"))
        self.assertEqual(keys("values"), keys("values-fa"))
        gradle = (APP / "build.gradle").read_text()
        self.assertIn('new String[]{"en-US","fa"}', gradle)

    def test_no_orphan_settings_actions(self):
        graph = (MAIN / "res/navigation/nav_graph.xml").read_text()
        for page in ("dataChoices", "firefoxLabs", "aiControls", "about", "syncDebug"):
            self.assertNotIn("action_settingsFragment_to_" + page + "Fragment", graph)
