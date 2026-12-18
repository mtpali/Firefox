"""Checks on the patched tree, including boundaries between UI and persistence."""
from test_black5 import JAVA, MAIN
import unittest
from xml.etree import ElementTree


@unittest.skipUnless((JAVA / "home/topsites/BlackHome.kt").is_file(), "needs patched Fenix")
class BlackSixTest(unittest.TestCase):
    def test_label(self):
        for flavor in ("main", "release"):
            xml = ElementTree.parse(MAIN.parent / flavor / "res/values/static_strings.xml")
            self.assertEqual(xml.find("string[@name='app_name']").text, "firefox")

    def test_headers(self):
        src = (JAVA / "settings/BlackOptions.kt").read_text().split("fun install()", 1)[1]
        self.assertLess(src.index("screen.addPreference(category)"), src.index("BlackGroups(category)"))
        self.assertLess(src.index("BlackGroups(category)"), src.index("withContext(Dispatchers.IO)"))
        self.assertIn("requested.add(title)", (JAVA / "settings/BlackTools.kt").read_text())
        self.assertIn("listView.itemAnimator = null", (JAVA / "settings/SettingsFragment.kt").read_text())

    def test_list(self):
        src = (JAVA / "home/topsites/ShortcutBoard.kt").read_text()
        for part in ("LazyVerticalGrid(", "GridCells.Fixed(1)", "heightIn(min = 48.dp)", "TopSiteFavicon(", "22.dp", "PinnedOrder.move("):
            self.assertIn(part, src)
        self.assertLess(src.index("if (expanded && mode == BoardMode.OPEN)"), src.index("menu(site)"))
        for lang in ("values", "values-fa"):
            xml = ElementTree.parse(MAIN / "res" / lang / "black.xml")
            for key in ("order", "done", "move_up", "move_down", "reset_order", "order_pick", "order_drop"):
                self.assertTrue(xml.find(f"string[@name='black_{key}']").text)

    def test_backup(self):
        src = (JAVA / "settings/BlackOptions.kt").read_text().split("fun transferLinks(", 1)[1]
        self.assertIn("BlackHome.restore(app, PinnedOrder.restored(", src)
        self.assertIn("val sites = PinnedOrder.arrange(", src)
