"""Optional check against Google libphonenumber example numbers.

Runs only when the `phonenumbers` package is installed (it is not a dependency).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import e164_lookup as e  # noqa: E402

try:
    import phonenumbers
    from phonenumbers import PhoneNumberType as T
except ImportError:  # pragma: no cover
    phonenumbers = None


@unittest.skipUnless(phonenumbers, "phonenumbers not installed")
class CrossCheck(unittest.TestCase):
    def test_example_numbers_every_region(self):
        checked, wrong = 0, []
        for region in sorted(phonenumbers.SUPPORTED_REGIONS):
            for kind in (T.FIXED_LINE, T.MOBILE):
                n = phonenumbers.example_number_for_type(region, kind)
                if n is None:
                    continue
                text = phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
                r = e.parse(text, strict=True)
                checked += 1
                if not r.valid or r.e164 != text or r.region != phonenumbers.region_code_for_number(n):
                    wrong.append((region, text, r.region, r.reason))
        self.assertGreater(checked, 400)
        self.assertEqual(wrong, [])
