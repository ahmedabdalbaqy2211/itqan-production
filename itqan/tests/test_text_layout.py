import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "video"))
from text_layout import layout, LayoutError  # noqa: E402


class TextLayoutTests(unittest.TestCase):
    def test_short_line_uses_two_lines(self):
        words = [{"text": w} for w in "اللون مش ذوق".split()]
        lines, size = layout(words)
        self.assertLessEqual(len(lines), 2)
        self.assertTrue(all(w["size"] == size for w in words))

    def test_impossible_cap_raises(self):
        words = [{"text": "كلمة"} for _ in range(30)]
        with self.assertRaises(LayoutError):
            layout(words, max_lines=1)

    def test_every_word_gets_a_line(self):
        words = [{"text": w} for w in "قبل ما تشتري اطلب كارت البيانات".split()]
        layout(words)
        self.assertTrue(all("line" in w and "size" in w for w in words))


if __name__ == "__main__":
    unittest.main()

