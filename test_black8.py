"""Release 8 UI wiring, privacy boundaries and build configuration."""
from test_black5 import JAVA, MAIN
import json
import unittest
from xml.etree import ElementTree

@unittest.skipUnless((JAVA / 'browser/PlayingMedia.kt').is_file(), 'needs patched Fenix')
class ReleaseEightTest(unittest.TestCase):
    def test_manager_destination(self):
        target = (JAVA / 'settings/downloads/DownloadsSettingsFragment.kt').read_text()
        for value in ('number("parallel"', 'number("parts"', 'toggle("wifi"', 'toggle("detectMedia"',
                      'getSharedPreferences("black_tools"', 'withContext(Dispatchers.IO)', 'listOf(1, 2, 4, 8)'):
            self.assertIn(value, target)
        for f in ('BlackOptions.kt', 'BlackTools.kt'):
            self.assertNotIn('black_group_downloads', (JAVA / 'settings' / f).read_text())

    def test_signin_order(self):
        xml = ElementTree.parse(MAIN / 'res/xml/preferences.xml')
        ns = '{http://schemas.android.com/apk/res/android}'
        for key in ('sign_in', 'account_category'):
            pref, = [e for e in xml.getroot() if e.get(ns + 'key') == '@string/pref_key_' + key]
            self.assertLess(int(pref.get(ns + 'order')), -100)

    def test_icon(self):
        v = ElementTree.parse(MAIN / 'res/drawable/black_mark.xml')
        ns = '{http://schemas.android.com/apk/res/android}'
        for axis in 'XY':
            self.assertEqual(v.find('group').get(ns + 'scale' + axis), '0.9')

    def test_quiet_launch(self):
        self.assertIn("onboardingFeatureEnabled = false", (JAVA / "FeatureFlags.kt").read_text())
        self.assertNotIn("showFullscreenMessageIfNeeded(applicationContext)", (JAVA / "HomeActivity.kt").read_text())
        home = (JAVA / 'home/HomeFragment.kt').read_text()
        for entry in ['initContinuousOnboardingFeature()', 'initMessagingFeature(view = view)',
                      'initReviewPromptBinding(view = view)']:
            self.assertNotIn('        ' + entry, home)
        self.assertIn('initIpProtectionBindings(view = view)', home)

    def test_vpn(self):
        src = (JAVA / 'ipprotection/store/FenixIPProtectionEligibilityStorage.kt').read_text()
        local = src.index('BuildConfig.MLS_TOKEN.isEmpty() && region.home == "XX"')
        self.assertLess(src.index('!nimbus.enabled'), local)
        self.assertLess(src.index('region == null'), local)
        self.assertIn('else -> EligibilityStatus.UnsupportedRegion', src)
        settings = (JAVA / 'settings/SettingsFragment.kt').read_text()
        self.assertIn('EligibilityStatus.Eligible -> null', settings)
        self.assertIn('actionSettingsFragmentToIpProtectionFragment', settings)
        self.assertNotIn('isVisible = ipProtectionStore.state.isEligible', settings)

    def test_extension_boundary(self):
        path = MAIN / 'assets/extensions/blackmedia'
        manifest = json.loads((path / 'manifest.json').read_text())
        self.assertNotIn("background", manifest)
        self.assertFalse(manifest["content_scripts"][0]["all_frames"])
        self.assertEqual(manifest["content_scripts"][0]["matches"], ["https://*/*"])
        self.assertEqual(set(manifest["permissions"]),
                         {"geckoViewAddons", "nativeMessaging", "nativeMessagingFromContent"})
        target = (JAVA / 'browser/PlayingMedia.kt').read_text()
        self.assertIn(manifest["browser_specific_settings"]["gecko"]["id"], target)
        for part in ('source !== engine', '!tab.content.private', 'Lifecycle.State.RESUMED',
                     'tab.id == selected.first', 'prefs.getBoolean("detectMedia", false)',
                     'uri.rawUserInfo != null', 'skipConfirmation = false', 'registerContentMessageHandler(engine, idle)'):
            self.assertIn(part, target)
        self.assertLess(target.index('chip.show('), target.index('ContentAction.UpdateDownloadAction'))
        self.assertNotIn('Cookie', target)
        self.assertNotIn('Log.', target)

    def test_version(self):
        gradle = (MAIN.parent.parent / 'build.gradle').read_text()
        self.assertIn('versionCode 10', gradle)
        self.assertIn('versionName "162.0.1-black.10"', gradle)
