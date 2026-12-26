import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import e164_lookup as e  # noqa: E402
from e164_lookup.cli import main  # noqa: E402


class ParseCountries(unittest.TestCase):
    def check(self, raw, e164, region, region_hint=None):
        r = e.parse(raw, region_hint)
        self.assertTrue(r.valid, "%s: %s" % (raw, r.reason))
        self.assertEqual(r.e164, e164)
        self.assertEqual(r.region, region)
        return r

    def test_united_kingdom(self):
        r = self.check("+44 20 7946 0018", "+442079460018", "GB")
        self.assertEqual(r.calling_code, 44)
        self.assertEqual(r.national, "02079460018")

    def test_united_states_nanp_format(self):
        r = self.check("+1 (212) 555-0123", "+12125550123", "US")
        self.assertEqual(r.national, "(212) 555-0123")
        self.assertEqual(r.international, "+1 2125550123")

    def test_canada_by_area_code(self):
        self.check("+1 416 555 0199", "+14165550199", "CA")

    def test_puerto_rico_by_area_code(self):
        self.check("+1 787 555 0199", "+17875550199", "PR")

    def test_germany_mobile(self):
        self.check("+49 151 23456789", "+4915123456789", "DE")

    def test_france(self):
        r = self.check("+33 1 42 68 53 00", "+33142685300", "FR")
        self.assertEqual(r.national, "0142685300")

    def test_italy_keeps_leading_zero(self):
        r = self.check("+39 06 1234 5678", "+390612345678", "IT")
        self.assertEqual(r.national_number, "0612345678")

    def test_vatican_inside_italy_code(self):
        self.check("+39 06698 12345", "+390669812345", "VA")

    def test_kazakhstan_shares_plus7(self):
        self.check("+7 701 123 4567", "+77011234567", "KZ")

    def test_russia_main_for_plus7(self):
        r = self.check("+7 495 123 45 67", "+74951234567", "RU")
        self.assertIn("KZ", r.candidates)

    def test_jersey_and_isle_of_man(self):
        self.check("+44 1534 123456", "+441534123456", "JE")
        self.check("+44 7624 123456", "+447624123456", "IM")

    def test_india_three_parts(self):
        self.check("+91 98765 43210", "+919876543210", "IN")

    def test_brazil(self):
        self.check("+55 11 91234 5678", "+5511912345678", "BR")

    def test_japan(self):
        self.check("+81 3 1234 5678", "+81312345678", "JP")

    def test_three_digit_code_ukraine(self):
        self.check("+380 44 123 4567", "+380441234567", "UA")

    def test_highest_codes(self):
        self.check("+998 90 123 45 67", "+998901234567", "UZ")
        self.check("+996 312 123456", "+996312123456", "KG")

    def test_non_geographic_code(self):
        r = self.check("+800 1234 5678", "+80012345678", "001")
        self.assertEqual(r.country, "International (non-geographic)")


class ParseInputForms(unittest.TestCase):
    def test_double_zero_prefix(self):
        self.assertEqual(e.to_e164("0044 20 7946 0018"), "+442079460018")

    def test_us_exit_code_with_region(self):
        self.assertEqual(e.to_e164("011 49 30 1234567", "US"), "+49301234567")

    def test_national_with_trunk_prefix(self):
        self.assertEqual(e.to_e164("020 7946 0018", "GB"), "+442079460018")
        self.assertEqual(e.to_e164("8 (495) 123-45-67", "RU"), "+74951234567")

    def test_us_national_with_and_without_1(self):
        self.assertEqual(e.to_e164("(212) 555-0123", "US"), "+12125550123")
        self.assertEqual(e.to_e164("1-212-555-0123", "US"), "+12125550123")

    def test_tel_uri_and_extension(self):
        r = e.parse("tel:+49 30 123456 ext. 12")
        self.assertTrue(r.valid)
        self.assertEqual(r.e164, "+4930123456")
        self.assertEqual(r.extension, "12")

    def test_dots_and_slashes(self):
        self.assertEqual(e.to_e164("+33.1.42.68.53.00"), "+33142685300")
        self.assertEqual(e.to_e164("+49 30/1234567"), "+49301234567")


class Rejects(unittest.TestCase):
    def reason(self, raw, region=None, strict=False):
        r = e.parse(raw, region, strict)
        self.assertFalse(r.valid, raw)
        self.assertEqual(r.e164, "")
        return r.reason

    def test_empty_and_none(self):
        self.assertEqual(self.reason(""), "empty")
        self.assertEqual(self.reason("   "), "empty")
        self.assertEqual(self.reason(None), "empty")

    def test_letters(self):
        self.assertEqual(self.reason("+1 800 FLOWERS"), "invalid characters")

    def test_unknown_country_code(self):
        self.assertEqual(self.reason("+999 1234567"), "unknown country code")

    def test_no_country_code_without_region(self):
        self.assertIn("no country code", self.reason("2125550123"))

    def test_too_short_and_too_long(self):
        self.assertIn("too short", self.reason("+1 212 555 012"))
        self.assertIn("too long", self.reason("+44 20 7946 0018 99"))

    def test_more_than_15_digits(self):
        self.assertIn("15 digits", self.reason("+49 1234 5678 9012 345"))

    def test_misplaced_plus(self):
        self.assertEqual(self.reason("44+2079460018"), "misplaced +")
        self.assertEqual(self.reason("++442079460018"), "misplaced +")

    def test_strict_drops_service_lengths(self):
        # 7 digit UK numbers exist only for some service ranges
        self.assertTrue(e.is_valid("+44 800 1111"))
        self.assertIn("not used", self.reason("+44 800 1111", strict=True))

    def test_unknown_default_region_raises(self):
        with self.assertRaises(ValueError):
            e.parse("123", "ZZ")


class Lookups(unittest.TestCase):
    def test_country_for_code(self):
        self.assertEqual(e.country_for_code(44).region, "GB")
        self.assertEqual(e.country_for_code(1).region, "US")
        self.assertIsNone(e.country_for_code(999))

    def test_calling_code_for_region(self):
        self.assertEqual(e.calling_code_for_region("de"), 49)
        self.assertEqual(e.calling_code_for_region("CA"), 1)
        self.assertIsNone(e.calling_code_for_region("ZZ"))

    def test_lengths_reported(self):
        r = e.parse("+1 212 555 0123")
        self.assertEqual((r.min_length, r.max_length), (10, 10))

    def test_countries_table(self):
        cs = e.countries()
        self.assertGreater(len(cs), 240)
        regions = {c.region for c in cs}
        self.assertTrue({"US", "GB", "DE", "IN", "BR", "ZA", "AU"} <= regions)
        for c in cs:
            self.assertTrue(1 <= c.calling_code <= 999)
            self.assertLessEqual(c.min_length, c.max_length)
            self.assertNotIn("\u2014", c.name)


class Cli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_single_numbers_exit_code(self):
        code, out, _ = self.run_cli(["+44 20 7946 0018", "nope"])
        self.assertEqual(code, 1)
        self.assertIn("+442079460018", out)
        self.assertIn("INVALID", out)

    def test_json_output(self):
        code, out, _ = self.run_cli(["--json", "+81 3 1234 5678"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["region"], "JP")

    def test_csv_batch(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.csv")
            dst = os.path.join(d, "out.csv")
            with open(src, "w", newline="") as f:
                f.write("name,phone\nA,(212) 555-0123\nB,+44 20 7946 0018\nC,not a phone\n")
            code, _, err = self.run_cli(["--csv", src, "--region", "US", "-o", dst])
            self.assertEqual(code, 0)
            self.assertIn("3 rows, 2 valid, 1 invalid", err)
            with open(dst, newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["phone_e164"] for r in rows], ["+12125550123", "+442079460018", ""])
            self.assertEqual(rows[1]["phone_region"], "GB")
            code, _, _ = self.run_cli(["--csv", src, "--region", "US", "-o", dst, "--drop-invalid"])
            with open(dst, newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 2)

    def test_csv_missing_column(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.csv")
            with open(src, "w") as f:
                f.write("tel\n+1 212 555 0123\n")
            code, _, err = self.run_cli(["--csv", src])
            self.assertEqual(code, 2)
            self.assertIn("not found", err)

    def test_countries_listing(self):
        code, out, _ = self.run_cli(["--countries"])
        self.assertEqual(code, 0)
        self.assertIn("+44   GB", out)


if __name__ == "__main__":
    unittest.main()
