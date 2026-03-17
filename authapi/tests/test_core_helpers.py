"""
Tests for apps/core/helpers.py
Covers: safe_b64encode, safe_b64decode, format_to_yyyy_mm_dd
"""
import base64
from django.test import TestCase

from apps.core.helpers import safe_b64encode, safe_b64decode, format_to_yyyy_mm_dd


class SafeB64EncodeTests(TestCase):
    def test_encodes_plain_text(self):
        result = safe_b64encode("hello")
        expected = base64.b64encode(b"hello").decode()
        self.assertEqual(result, expected)

    def test_encodes_email(self):
        result = safe_b64encode("user@example.com")
        decoded = base64.b64decode(result.encode()).decode()
        self.assertEqual(decoded, "user@example.com")

    def test_encodes_empty_string(self):
        result = safe_b64encode("")
        self.assertEqual(result, "")

    def test_encodes_unicode(self):
        result = safe_b64encode("مرحبا")
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)


class SafeB64DecodeTests(TestCase):
    def test_decodes_valid_base64(self):
        encoded = base64.b64encode(b"hello world").decode()
        result = safe_b64decode(encoded)
        self.assertEqual(result, "hello world")

    def test_returns_original_on_invalid_input(self):
        invalid = "not-valid-base64!!!"
        result = safe_b64decode(invalid)
        self.assertEqual(result, invalid)

    def test_roundtrip(self):
        original = "test@email.com"
        encoded = safe_b64encode(original)
        decoded = safe_b64decode(encoded)
        self.assertEqual(decoded, original)

    def test_handles_empty_string(self):
        result = safe_b64decode("")
        self.assertEqual(result, "")

    def test_handles_corrupted_base64(self):
        # Should return the bad input rather than raise
        result = safe_b64decode("====bad====")
        self.assertIsInstance(result, str)


class FormatToYyyyMmDdTests(TestCase):
    def test_already_correct_format(self):
        self.assertEqual(format_to_yyyy_mm_dd("2024-03-15"), "2024-03-15")

    def test_slash_format_ymd(self):
        self.assertEqual(format_to_yyyy_mm_dd("2024/03/15"), "2024-03-15")

    def test_slash_format_dmy(self):
        self.assertEqual(format_to_yyyy_mm_dd("15/03/2024"), "2024-03-15")

    def test_dash_format_dmy(self):
        self.assertEqual(format_to_yyyy_mm_dd("15-03-2024"), "2024-03-15")

    def test_month_year_abbrev(self):
        result = format_to_yyyy_mm_dd("Mar 2024")
        self.assertEqual(result, "2024-03-01")

    def test_month_year_full(self):
        result = format_to_yyyy_mm_dd("March 2024")
        self.assertEqual(result, "2024-03-01")

    def test_year_only(self):
        result = format_to_yyyy_mm_dd("2024")
        self.assertEqual(result, "2024-01-01")

    def test_none_input(self):
        self.assertIsNone(format_to_yyyy_mm_dd(None))

    def test_empty_string(self):
        self.assertIsNone(format_to_yyyy_mm_dd(""))

    def test_whitespace_stripped(self):
        self.assertEqual(format_to_yyyy_mm_dd("  2024-03-15  "), "2024-03-15")

    def test_unrecognized_format_returns_none(self):
        self.assertIsNone(format_to_yyyy_mm_dd("not-a-date"))
