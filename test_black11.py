"""Regression boundaries on the source produced by the ordered queue."""
import unittest
from test_black5 import JAVA, MAIN
from xml.etree import ElementTree

home = JAVA / "home"
pins = home / "topsites"


@unittest.skipUnless((pins / "ShortcutBoard.kt").exists(), "requires patched Fenix")
class ShortcutBoardTests(unittest.TestCase):
    def test_manual_only(self):
        for path in [home / "ui/Homepage.kt", *pins.rglob("*.kt")]:
            text = path.read_text()
            for word in ("getTopDomains(", "PopularSite", "AddShortcutBottomSheet", "AddShortcutSource.POPULAR"):
                self.assertNotIn(word, text, path)
        self.assertIn("ChooseGroup(", (pins / "ui/AddShortcutDialog.kt").read_text())

    def test_suggestion_resources_removed(self):
        for path in (MAIN / "res").glob("values*/strings.xml"):
            self.assertNotIn("homepage_shortcuts_popular_sites", path.read_text(), str(path))
        self.assertNotIn('POPULAR("popular")', (pins / "AddShortcutTelemetry.kt").read_text())
        ui = MAIN.parent / "androidTest/java/org/mozilla/fenix/ui"
        test = (ui / "efficiency/tests/ShortcutsTest.kt").read_text()
        self.assertNotIn("POPULAR_SITES_LIMIT", test)
        self.assertIn("MANUAL_SHORTCUT_TITLE", test)
        self.assertIn("MANUAL_SHORTCUT_NAME", test)

    def test_shared_library(self):
        self.assertIn("library = true", (pins / "ui/ShortcutsScreen.kt").read_text())
        self.assertIn("ShortcutBoard(", (pins / "TopSites.kt").read_text())
        src = (pins / "ShortcutBoard.kt").read_text()
        for token in ("GridCells.Adaptive", "GridCells.Fixed(1)", "LazyVerticalGrid", "detectDragGesturesAfterLongPress",
                      "shelf.closed", "BoardMode.SELECT", "shelf_move", "shelf_launch", "option.star", "query.trim()",
                      "Modifier.weight(1f, fill = library)", "site.url.contains", "site.title.orEmpty().contains"):
            self.assertIn(token, src)

    def test_safe_launch(self):
        src = (pins / "ShortcutLaunch.kt").read_text()
        for token in ("!it.content.private", "it.contextId == null", "installableManifest()", "inAppScope",
                      "setPackage(packageName)", "WebAppIntentProcessor.ACTION_VIEW_PWA", "sameWebOrigin",
                      "WebAppManifest.DisplayMode.FULLSCREEN"):
            self.assertIn(token, src)
        for token in ("requestPinShortcut", "evaluateJavascript", "ignoreSsl", "engine.settings.userAgentString"):
            self.assertNotIn(token, src)

    def test_locales(self):
        for lang in ("values", "values-fa"):
            res = ElementTree.parse(MAIN / "res" / lang / "black.xml")
            for key in ("new", "list", "grid", "move", "launch", "agent_note", "none", "drag", "stars", "fallback"):
                self.assertTrue(res.find(f"string[@name='shelf_{key}']").text)
