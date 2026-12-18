"""Release 12 integration contracts on the patched Mozilla tree."""
from xml.etree import ElementTree
import unittest

from test_black5 import JAVA, MAIN

HOME = JAVA / "home"
BOARD = HOME / "topsites/ShortcutBoard.kt"


@unittest.skipUnless(BOARD.exists(), "needs the patched Android tree")
class BlackTwelveTest(unittest.TestCase):
    def test_viewport(self):
        page = (HOME / "ui/Homepage.kt").read_text()
        board = BOARD.read_text()
        self.assertIn("val viewportHeight = maxHeight", page)
        self.assertIn("heightIn(max = viewportHeight)", page)
        self.assertNotIn("400.dp", board)
        self.assertIn("Modifier.weight(1f, fill = library)", board)
        self.assertIn("imePadding()", (HOME / "HomeFragment.kt").read_text())
        self.assertIn("imePadding()", (BOARD.parent / "ui/ShortcutsScreen.kt").read_text())

    def test_focus_and_toolbar(self):
        board = BOARD.read_text()
        bar = (HOME / "toolbar/HomeToolbarComposable.kt").read_text()
        self.assertIn("ToolbarContent(wallpaperTextColor, isSearchActive || isSearching)", bar)
        self.assertIn("visible = addressBarVisibility.value || showInput", bar)
        self.assertIn("EnterTransition.None", bar)
        for token in ("if (searching)", "focus.requestFocus()", "reveal.bringIntoView()",
                      "LaunchedEffect(focused, viewport)", "BackInvokedHandler(searching)", "ImeAction.Search"):
            self.assertIn(token, board)

    def test_actions(self):
        board = BOARD.read_text()
        for token in ("mozac_ic_plus_24", "mozac_ic_search_24", "mozac_ic_edit_24",
                      "shelf_add", "shelf_stars", "contentDescription = label", "TopSitesTestTag.ADD_SHORTCUT_TITLE"):
            self.assertIn(token, board)
        self.assertNotIn('Text("＋ "', board)
        self.assertEqual(3, board.count("StarToggle("))
        self.assertIn("fontSize = 13.sp, lineHeight = 17.sp", board)
        self.assertIn("heightIn(min = 36.dp)", board)

    def test_name_surfaces(self):
        dialogs = (BOARD.parent / "ShelfDialogs.kt").read_text()
        for token in ('val ungrouped = old == ""', "else if (old != null)", "shelf_reset_title", "shelf_remove, defaultTitle"):
            self.assertIn(token, dialogs)
        for file in ("ShortcutBoard.kt", "ShelfDialogs.kt", "ui/AddShortcutDialog.kt"):
            self.assertIn("ungroupedTitle", (BOARD.parent / file).read_text())
        for loc in ("values", "values-fa"):
            res = ElementTree.parse(MAIN / "res" / loc / "black.xml")
            for key in ("shelf_reset_title", "shelf_close_search"):
                self.assertTrue(res.find(f"string[@name='{key}']").text)
            self.assertEqual(1, res.find("string[@name='shelf_remove']").text.count("%1$s"))

    def test_google_lens(self):
        settings = (JAVA / "utils/Settings.kt").read_text().split("var googleLensIntegrationEnabled by", 1)[1]
        self.assertIn("default = true", settings.split("var googleLensIntegrationUserEnabled", 1)[0])
        toolbar = (JAVA / "search/BrowserToolbarSearchMiddleware.kt").read_text()
        self.assertIn("settings.googleLensIntegrationEnabled && settings.googleLensIntegrationUserEnabled", toolbar)
        self.assertIn("browsingModeManager.mode.isPrivate", toolbar)
        self.assertIn("!selectedSearchEngine.isGoogleSearchEngine()", toolbar)
        self.assertIn("onClick = LensButtonClicked", toolbar)
        self.assertIn("hasAcceptedGoogleLensFirstRun", (JAVA / "components/LensFeature.kt").read_text())
        self.assertIn("LensFeature.register(", (HOME / "HomeFragment.kt").read_text())
        self.assertIn("LensRequestedWithImageUrl", (JAVA / "browser/BrowserFragment.kt").read_text())

    def test_reuse_and_decorations(self):
        board = BOARD.read_text()
        self.assertIn("remember(sites, shelf.pins)", board)
        self.assertIn("if (list && mode == BoardMode.REORDER)", board)
        self.assertIn('contentType = "header"', board)
        terms = (JAVA / "onboarding/view/TermsOfServiceOnboardingPage.kt").read_text()
        for token in ("terms_of_use_hero", "KitImage(", "AnimatedIllustration("):
            self.assertNotIn(token, terms)
        for token in ("BodyText(it, eventHandler)", "pageState.primaryButton.onClick", "pageState.title"):
            self.assertIn(token, terms)
        labs = (JAVA / "settings/labs/ui/FirefoxLabsScreen.kt").read_text()
        self.assertNotIn("kit_sleeping_under_laptop", labs)
        self.assertIn("firefox_labs_no_labs_available_description", labs)
