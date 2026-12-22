"""أصول الهوية: غايبة = حالة معلنة، موجودة وغلط = فشل.

The package is distributed without the brand pack. That is a documented state,
not a failure: the identity gates report it and are skipped. An asset that is
present but wrong — a digest that does not match, a missing file the manifest
still lists — is still a FAIL.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from helpers import ROOT, load  # noqa: E402
import verify_skill  # noqa: E402


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


class BrandPackStates(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="pack-")
        os.makedirs(os.path.join(self.root, "assets", "brand"))
        os.makedirs(os.path.join(self.root, "assets", "logo"))

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def manifest(self, digest, file_rel="assets/logo/octagon-84.png"):
        data = {"assets": {"octagon-84": {"file": file_rel, "sha256": digest,
                                          "ink": "gold", "for_background": "any"}}}
        with open(os.path.join(self.root, "assets", "brand", "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def check(self):
        results = []
        verify_skill.check_manifest(self.root, results)
        return results[-1]

    def test_absent_pack_is_a_documented_state_not_a_failure(self):
        self.manifest("0" * 64)
        name, ok, detail = self.check()
        self.assertEqual(name, "brand manifest")
        self.assertTrue(ok, detail)
        self.assertIn("brand pack not installed", detail)

    def test_present_asset_with_a_wrong_digest_still_fails(self):
        path = os.path.join(self.root, "assets", "logo", "octagon-84.png")
        with open(path, "wb") as f:
            f.write(b"not the real logo")
        self.manifest("0" * 64)
        _, ok, detail = self.check()
        self.assertFalse(ok, detail)
        self.assertIn("digest mismatch", detail)

    def test_present_asset_with_the_right_digest_passes(self):
        path = os.path.join(self.root, "assets", "logo", "octagon-84.png")
        with open(path, "wb") as f:
            f.write(b"a logo")
        self.manifest(sha(path))
        _, ok, detail = self.check()
        self.assertTrue(ok, detail)
        self.assertIn("1 assets verified", detail)

    def test_manifest_listing_a_missing_file_fails_when_the_pack_is_present(self):
        present = os.path.join(self.root, "assets", "logo", "octagon-84.png")
        with open(present, "wb") as f:
            f.write(b"a logo")
        self.manifest(sha(present), file_rel="assets/logo/does-not-exist.png")
        _, ok, detail = self.check()
        self.assertFalse(ok, detail)

    def test_the_shipped_package_reports_the_pack_state(self):
        results = []
        verify_skill.check_manifest(ROOT, results)
        name, ok, detail = results[-1]
        self.assertTrue(ok, detail)
        if not verify_skill.brand_pack_installed(ROOT):
            self.assertIn("brand pack not installed", detail)

    def test_the_manifest_itself_is_still_valid(self):
        data = load("assets/brand/manifest.json")
        self.assertIn("assets", data)
        for name, meta in data["assets"].items():
            self.assertTrue(meta.get("file"), name)
            self.assertTrue(meta.get("ink"), name)


if __name__ == "__main__":
    unittest.main()
