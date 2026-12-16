import tempfile
import unittest
from pathlib import Path
import baseline as b


class SourceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.android = self.root / 'mobile/android'
        for module in ('fenix/app', 'android-components', 'geckoview'):
            (self.android / module).mkdir(parents=True)
        (self.android / 'version.txt').write_text(b.VERSION + '\n')
        (self.root / 'sourcestamp.txt').write_text('https://hg.mozilla.org/releases/mozilla-release/rev/' + b.LOCK['hg'])

    def test_valid(self):
        b.check_tree(self.root)

    def test_wrong_version(self):
        (self.android / 'version.txt').write_text('nightly')
        with self.assertRaisesRegex(ValueError, 'version'):
            b.check_tree(self.root)

    def test_wrong_revision(self):
        (self.root / 'sourcestamp.txt').write_text('invalid')
        with self.assertRaisesRegex(ValueError, 'revision'):
            b.check_tree(self.root)

    def test_missing_engine(self):
        (self.android / 'geckoview').rmdir()
        with self.assertRaisesRegex(ValueError, 'geckoview'):
            b.check_tree(self.root)

    def test_corruption_stops_extraction(self):
        archive = self.root / 'bad.tar.xz'
        archive.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'SHA-512'):
            b.prepare(archive, self.root / 'dest')
        self.assertFalse((self.root / 'dest').exists())
