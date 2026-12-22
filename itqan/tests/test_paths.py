"""Every path constant a script points at must exist in the package."""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import sys  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import BRAND_PACK  # noqa: E402

MODULES = {
    "video_build": ("scripts/video/build.py", ["FONTS", "PRIMARY_FONT", "FALLBACK_FONT"]),
    "video_preflight": ("scripts/video/preflight.py", ["MANIFEST"]),
    "video_gates": ("scripts/video/gates.py", ["DEFAULT_CONFIG"]),
    "video_palette": ("scripts/video/palette_check.py", ["DEFAULT_TOKENS"]),
    "three_build": ("scripts/three/build_scene.py", ["BASE", "TOKENS"]),
    "brand_lint": ("scripts/brand_lint.py", ["TOKENS"]),
}


def load(name, rel):
    path = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PathConstantTests(unittest.TestCase):
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_constants_exist(self):
        for name, (rel, consts) in MODULES.items():
            mod = load(name, rel)
            for c in consts:
                value = getattr(mod, c, None)
                self.assertIsNotNone(value, "%s.%s is missing" % (name, c))
                self.assertTrue(os.path.exists(value), "%s.%s -> %s does not exist"
                                % (name, c, value))


if __name__ == "__main__":
    unittest.main()

