"""Release build invariants and compact home checks on the patched source."""
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree
from test_black5 import JAVA, MAIN, TREE


@unittest.skipUnless((JAVA / "home/topsites/BlackHome.kt").exists(), "needs patched Fenix")
class ReleaseTests(unittest.TestCase):
    def test_catalogue_keys_are_unique(self):
        # Mirror Kotlin String.hashCode() over UTF-16 code units in the bundled catalogue.
        entries = json.loads((MAIN / "res/raw/default_shortcuts.json").read_text())["data"]
        seen = {}
        for entry in entries:
            url = entry["url"]
            raw = url.encode("utf-16-be")
            key = 0
            for i in range(0, len(raw), 2):
                key = (31 * key + int.from_bytes(raw[i:i+2], "big")) & 0xffffffff
            self.assertEqual(seen.setdefault(key, url), url)
        self.assertIn("https://www.wikipedia.org/", seen.values())

    def test_header(self):
        ui = JAVA / "home/ui"
        header = (ui / "HomepageHeader.kt").read_text()
        page = (ui / "Homepage.kt").read_text()
        controls = (JAVA / "home/topsites/TopSites.kt").read_text()
        self.assertNotIn("static500", header)
        self.assertIn("if (!showButtons) return", header)
        self.assertIn("if (!inlinePrivate)", page)
        for condition in ("state is HomepageState.Normal", "state.topSiteState != null",
                          "!state.showTopSitesHeader", "!state.headerState.showStoriesButton",
                          "!state.middleSearchState.isShown", "value?.list == true"):
            self.assertIn(condition, page.split("val inlinePrivate =")[1].split("if (!inlinePrivate)")[0])
        self.assertIn("PrivateBrowsingButton(", page)
        self.assertEqual(1, controls.count("shortcutAction?.invoke()"))
        self.assertLess(controls.index("shortcutAction?.invoke()"), controls.index("LazyColumn("))

    def test_release_identity(self):
        gradle = (MAIN.parent.parent / "build.gradle").read_text()
        self.assertIn('applicationId "com.firefoxblack.browser.stable"', gradle)
        release = gradle.split("release releaseTemplate >> {")[1].split("benchmark releaseTemplate")[0]
        for value in ("signingConfig = null", "debuggable = false", '"firefoxblack-stable"'):
            self.assertIn(value, release)
        for directory in ("main", "release"):
            root = ElementTree.parse(MAIN.parent / directory / "AndroidManifest.xml").getroot()
            self.assertFalse(any("sharedUser" in k for k in root.attrib))

    def test_reduction_and_abi(self):
        gradle = (MAIN.parent.parent / "build.gradle").read_text()
        self.assertIn('minifyEnabled = !project.hasProperty("disableOptimization")', gradle)
        self.assertIn('shrinkResources = !project.hasProperty("disableOptimization")', gradle)
        self.assertIn('include "arm64-v8a"', gradle)
        self.assertIn('universalApk false', gradle)
        self.assertIn('localeFilters.addAll(["en", "fa"])', gradle)

    def test_otp_present(self):
        actor = (TREE / "mobile/shared/actors/GeckoViewAutoFillChild.sys.mjs").read_text()
        self.assertIn("this.contentWindow.isSecureContext", actor)
        self.assertIn("!element.readOnly", actor)
        self.assertIn('fieldName === "one-time-code"', actor)
