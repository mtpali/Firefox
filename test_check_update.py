from dataclasses import replace
import unittest

from check_update import PACKAGE, SIGNER, Release, check


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.base = Release(PACKAGE, 7, SIGNER, False)
        self.next = replace(self.base, code=8)

    def test_normal(self):
        check(self.base, self.next)

    def test_reject_same_or_older_code(self):
        for code in (7, 8):
            with self.assertRaises(ValueError):
                check(self.next, replace(self.base, code=code))

    def test_reject_debug(self):
        with self.assertRaises(ValueError):
            check(self.base, replace(self.next, debuggable=True))

    def test_reject_wrong_application(self):
        with self.assertRaises(ValueError):
            check(self.base, replace(self.next, package=PACKAGE + ".debug"))

    def test_reject_different_signer(self):
        with self.assertRaises(ValueError):
            check(self.base, replace(self.next, cert="0" * 64))

    def test_reject_untrusted_pair_with_matching_certificates(self):
        with self.assertRaises(ValueError):
            check(replace(self.base, cert="0" * 64), replace(self.next, cert="0" * 64))
