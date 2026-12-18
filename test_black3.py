"""Run with FENIX_TREE pointing to a prepared tree."""
import os
from pathlib import Path
import unittest
from xml.etree import ElementTree

TREE = Path(os.environ.get("FENIX_TREE", "mozilla"))
MAIN = TREE / "mobile/android/fenix/app/src/main"
CODE = MAIN / "java/org/mozilla/fenix"


@unittest.skipUnless((CODE / "settings/BlackTools.kt").exists(), "requires Black 3 patches")
class BlackThreeTests(unittest.TestCase):
    def test_removed_rows(self):
        for page, keys in {
            "preferences": ["page_summaries", "https_only_settings", "remote_improvements"],
            "home_preferences": ["privacy_report", "wallpapers"],
            "tabs_preferences": ["privacy_report_tab_manager"],
            "customization_preferences": ["shake_gesture_enabled"],
            "secret_settings_preferences": ["enable_shake_to_summarize", "enable_longfox"],
        }.items():
            root = ElementTree.parse(MAIN / ("res/xml/" + page + ".xml"))
            actual = {node.get("{http://schemas.android.com/apk/res/android}key") for node in root.iter()}
            for key in keys:
                self.assertNotIn("@string/pref_key_" + key, actual)

    def test_routes_and_feature_gates(self):
        nav = (MAIN / "res/navigation/nav_graph.xml").read_text()
        for route in ["pageSummariesSettingsFragment", "httpsOnlyFragment", "remoteImprovementsFragment"]:
            self.assertNotIn(route, nav)
        self.assertIn("rolloutParticipation = false", (CODE / "experiments/NimbusSetup.kt").read_text())
        settings = (CODE / "utils/Settings.kt").read_text()
        for prop in ["showPrivacyReportFeature", "showPrivacyReportInTabManager",
                     "shakeToSummarizeFeatureFlagEnabled", "longfoxEnabled"]:
            self.assertIn("val " + prop + ": Boolean get() = false", settings)

    def test_home(self):
        for name, forbidden in [("Homepage.kt", "TrackersBlockedCard("), ("HomepageHeader.kt", "WordmarkAndLogo(")]:
            self.assertNotIn(forbidden, (CODE / "home/ui" / name).read_text())
        self.assertNotIn("WallpaperBackground(", (CODE / "home/HomeFragment.kt").read_text())
        self.assertNotIn("queueDownloadWallpapers(", (CODE / "FenixApplication.kt").read_text())

    def test_scoped_links(self):
        options = (CODE / "settings/ProfileTransfer.kt").read_text()
        self.assertIn("it.contextId == null && !it.content.private", options)
        self.assertIn("storage.deleteNode(folder)", options)
        self.assertIn("BookmarkRoot.Mobile.id", options)
