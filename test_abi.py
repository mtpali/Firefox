import io
import unittest
import zipfile
from baseline import verify_arm64


class AbiTests(unittest.TestCase):
    def check(self, *libraries):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            for library in libraries:
                archive.writestr('lib/' + library, b'')
        verify_arm64(data)

    def test_arm64(self):
        self.check('arm64-v8a/libxul.so')

    def test_mixed(self):
        for abi in ('x86_64', 'armeabi-v7a', 'x86'):
            with self.subTest(abi=abi), self.assertRaises(ValueError):
                self.check('arm64-v8a/libxul.so', abi + '/other.so')

    def test_missing_engine(self):
        with self.assertRaisesRegex(ValueError, 'Gecko'):
            self.check('arm64-v8a/other.so')

    def test_no_libraries(self):
        with self.assertRaises(ValueError):
            self.check()
