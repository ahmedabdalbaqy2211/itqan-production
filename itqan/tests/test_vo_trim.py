import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "video"))

try:
    from vo_trim import silence_spans
except Exception as e:  # numpy is optional in this environment
    silence_spans = None
    IMPORT_ERROR = e


@unittest.skipIf(silence_spans is None, "numpy is not available")
class VoTrimTests(unittest.TestCase):
    def test_trailing_silence_is_closed_at_eof(self):
        stderr = "silence_start: 0.00\nsilence_end: 0.50\nsilence_start: 4.20\n"
        spans = silence_spans(stderr, 6.0, 0.18)
        self.assertEqual(spans, [(0.0, 0.5), (4.2, 6.0)])

    def test_paired_silences_are_kept(self):
        stderr = "silence_start: 1.0\nsilence_end: 1.6\n"
        self.assertEqual(silence_spans(stderr, 3.0, 0.18), [(1.0, 1.6)])


if __name__ == "__main__":
    unittest.main()

