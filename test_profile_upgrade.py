"""Invariants for the v9 catalog, inactive profile controls and opt-in cleanup."""
import os
from pathlib import Path
import unittest
from xml.etree import ElementTree

root = Path(os.getenv("FENIX_TREE", "mozilla")) / "mobile/android/fenix/app/src/main"
code = root / "java/org/mozilla/fenix/black"


@unittest.skipUnless((code / "ProfileFiles.kt").exists(), "requires patched Fenix")
class ProfileUpgrade(unittest.TestCase):
    def setUp(self):
        self.source = (code / "BlackProfiles.kt").read_text()

    def test_existing_catalog(self):
        for value in ('"selected"', '"black_profile_catalog"', '"first_start"', '"name."', '"main"'):
            self.assertIn(value, self.source)
        init = self.source.split('fun show(')[0]
        self.assertNotIn('eraseInactive(', init)
        self.assertNotIn('cleanup(', init)
        self.assertIn('return ProfileContext(base, scope)', init)
        self.assertIn('"black.$id.$name"', (code / "ProfileSpace.kt").read_text())

    def test_double_confirmation(self):
        self.assertIn('id != MAIN && id != active', self.source)
        self.assertIn('button.isEnabled = false', self.source)
        self.assertIn('if (input.text.toString() == name) cleanup(', self.source)
        self.assertIn('id == MAIN || id == active', self.source)
        self.assertIn('selected != id && catalog.getString(PREFIX + id, null) == name', self.source)

    def test_interruption(self):
        src = self.source
        self.assertLess(src.index('putBoolean(PENDING + id, true).commit()'), src.index('.eraseInactive('))
        self.assertLess(src.index('.eraseInactive('), src.index('remove(PREFIX + id)'))
        self.assertIn('switching || catalog.contains(PENDING + id)', src)
        self.assertIn('if (reset) changes.putString(PREFIX + UUID.randomUUID().toString(), name)', src)

    def test_translations(self):
        for lang in ['values', 'values-fa']:
            xml = ElementTree.parse(root / 'res' / lang / 'black.xml')
            labels = {s.attrib['name']: s.text for s in xml.findall('string')}
            for key in ('profile_size', 'profile_delete', 'profile_reset', 'active_locked',
                        'original_locked', 'cleanup_failed', 'type_name'):
                self.assertTrue(labels['black_' + key])
            for key in ('reset_warning', 'delete_warning', 'type_name'):
                self.assertIn('%1$s', labels['black_' + key])
