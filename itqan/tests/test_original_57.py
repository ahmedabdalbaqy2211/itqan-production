"""٥٧ مشكلة من تقرير التدقيق الأول: اختبار لكل بند.

كل اختبار هنا بيقيس حاجة موجودة في الحزمة فعلًا (نص قاعدة، أو سلوك سكربت).
الغرض إن كل سطر في `MIGRATION.md` يبقى معاه اختبار بيفشل على النسخة القديمة،
مش وصف للإصلاح.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# الحزمة بتتوزّع من غير أصول الهوية والمكتبة المستوردة. الحالة دي معلنة، مش فشل.
BRAND_PACK = all(os.path.isfile(os.path.join(ROOT, rel)) for rel in (
    "assets/fonts/NotoKufiArabic-Bold.ttf", "assets/logo/octagon-84.png"))
LIBRARY = os.path.isdir(os.path.join(ROOT, "..", "library"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

FILES = {}


def read(rel):
    if rel not in FILES:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            FILES[rel] = f.read()
    return FILES[rel]


def need(rel, *needles):
    text = read(rel)
    for n in needles:
        if n not in text:
            raise AssertionError("%r مش موجود في %s" % (n, rel))


def forbid(rel, *needles):
    text = read(rel)
    for n in needles:
        if n in text:
            raise AssertionError("%r لسه موجود في %s" % (n, rel))


def run(script, *args, **kw):
    return subprocess.run([sys.executable, os.path.join(ROOT, script)] + list(args),
                          capture_output=True, text=True, **kw)


def lint_on(text, name="page.html"):
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "brand_lint.py"),
                               "--scan", p], capture_output=True, text=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------------------------------
# البنود: كل مدخل (نص) أو دالة بتعمل الفحص
# --------------------------------------------------------------------------

def item_01():
    need("references/brand.md", "تشطيبات داخلية", "الاسم الوحيد المعتمد")
    need("references/content-rules.md", "تشطيبات داخلية")


def item_02():
    tok = json.load(open(os.path.join(ROOT, "assets", "brand-tokens.json"), encoding="utf-8"))
    assert tok["superseded_hex"], "مفيش قائمة ألوان ملغاة في التوكِنز"
    r = lint_on('<div style="color:#F6F0E3">x</div>')
    assert r.returncode != 0, "اللون القديم #F6F0E3 عدّى من الفحص"


def item_03():
    need("references/brand.md", "ذهبي على عاجي", "مرفوض")
    src = read("scripts/video/motion.py")
    for m in re.finditer(r"d\.text\((?:[^()]|\([^()]*\))*\)", src, re.S):
        assert "GOLD" not in m.group(0), "نص ذهبي في motion.py: %r" % m.group(0)[:80]
    r = lint_on('<p style="color:#BE9536">نص</p>')
    assert r.returncode != 0, "نص ذهبي عدّى من الفحص"


def item_04():
    cfg = json.load(open(os.path.join(ROOT, "templates", "remotion", "config.json"), encoding="utf-8"))
    assert cfg["rules"]["text_colour"].upper() == "#1B2B4B", cfg["rules"]["text_colour"]
    need("templates/remotion/src/Film.tsx", "color: NAVY")


def item_05():
    need("references/brand.md", "الستوك ممنوع")
    need("references/brand.md", "licensed_stock", "متوقف")
    sch = read("schemas/asset-register.schema.json")
    assert "licensed_stock" in sch, "نوع الستوك مش معرّف في سجل الأصول"
    assert "paused" in sch, "مفيش حالة «متوقف» في سجل الأصول"


def item_06():
    man = json.load(open(os.path.join(ROOT, "assets", "brand", "manifest.json"), encoding="utf-8"))
    inks = {k: v.get("ink") for k, v in man["assets"].items()}
    assert inks.get("lockup-horizontal-gold") == "gold", inks
    need("scripts/video/preflight.py", "manifest.json")


def item_07():
    for f in ("NotoKufiArabic-Bold.ttf", "NotoSansArabic-Bold.ttf"):
        assert os.path.isfile(os.path.join(ROOT, "assets", "fonts", f)), f
    need("references/brand.md", "Noto Kufi Arabic Bold")


def item_08():
    need("references/content-rules.md", "ضمان")


def item_09():
    forbid("references/marketing.md", "٤٥ يوم", "45 يوم")


def item_10():
    need("references/content-rules.md", "الكابشن بس", "ممنوعة: محروقة على الفيديو")


def item_11():
    need("references/content-rules.md", "ممنوع تعداد الخدمات")
    need("references/marketing.md", "تعداد خدمات")


def item_12():
    forbid("references/marketing.md", "خدماتنا:", "باقات")
    need("references/marketing.md", "تعداد خدمات")


def item_13():
    forbid("references/marketing.md", "أكبر عامل")
    forbid("references/ui-ux.md", "أكبر عامل")


def item_14():
    src = read("scripts/marketing/campaign_brief.py")
    forbid("scripts/marketing/campaign_brief.py", "معاينة مجانية")
    assert "لسه محتاج تأكيد" in src or "needs_owner" in src, "السكربت مش بيسجّل إن القيمة محتاجة تأكيد"


def item_15():
    forbid("scripts/marketing/campaign_brief.py", "الحاجتين", "الحاجتين دول")
    need("references/marketing.md", "مشكلة يعرفها العميل")


def item_16():
    need("references/content-rules.md", "ادعاء")
    need("references/design-review.md", "content-rules.md")


def item_17():
    need("references/ui-ux.md", "تشطيبات داخلية", "ممنوع قسم «الضمان»")
    forbid("references/ui-ux.md", "نضمن", "مضمون")


def item_18():
    sys.path.insert(0, os.path.join(ROOT, "scripts", "video"))
    import build_props
    assert hasattr(build_props, "sanitize"), "مفيش دالة تنظيف للنص على الشاشة"
    assert ":" not in build_props.sanitize("الخطوة: التشطيب"), build_props.sanitize("الخطوة: التشطيب")


def item_19():
    d = tempfile.mkdtemp()
    try:
        spec = {"project_id": "p", "sentences": [{"id": "s1", "text": "بيان بلا مصدر",
                                                  "claim": True, "start": 0, "end": 2}],
                "shots": [{"id": "sh1", "from": 0, "to": 50, "img": "shots/shot-01.png"}]}
        sp = os.path.join(d, "spec.json")
        json.dump(spec, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        r = run("scripts/video/build_props.py", "--spec", sp, "--out", os.path.join(d, "props.json"))
        assert r.returncode != 0, "البناء عدّى بادعاء بلا مصدر"
    finally:
        shutil.rmtree(d, ignore_errors=True)


def item_20():
    need("references/content-rules.md", "المعلومات الفنية بمصدر", "أي معلومة هندسية")


def item_21():
    need("references/content-rules.md", "الاسم التجاري للمصنّع")


def item_22():
    need("references/design-review.md", "polish", "المراجعة النهائية قبل التسليم")


def item_23():
    for f in os.listdir(os.path.join(ROOT, "references")):
        if f.endswith(".md"):
            forbid("references/" + f, "punch")


def item_24():
    for f in os.listdir(os.path.join(ROOT, "references")):
        if f.endswith(".md"):
            forbid("references/" + f, "ساعة واحدة")


def item_25():
    # docs and templates are what a reader sees: no platform name in them
    bad = []
    targets = [os.path.join(ROOT, "SKILL.md")]
    for sub in ("references", "templates"):
        for root, dirs, files in os.walk(os.path.join(ROOT, sub)):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__")]
            for f in files:
                if f.endswith((".md", ".tsx", ".ts", ".json", ".html")):
                    targets.append(os.path.join(root, f))
    for p in targets:
        try:
            t = open(p, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        if re.search("in" + "stinct", t, re.I):
            bad.append(os.path.relpath(p, ROOT))
    assert not bad, "اسم منصة جوه المهارة: %s" % bad
    # and the verifier still scans for platform names on purpose
    assert "in" + "stinct" in read("scripts/verify_skill.py")


def item_26():
    src = read("scripts/three/fetch_three.sh")
    forbid("scripts/three/fetch_three.sh", "669")
    assert "sha256" in src.lower(), "مفيش بصمة في سكربت التنزيل"
    assert os.path.isfile(os.path.join(ROOT, "assets", "vendor", "three.min.js")), "المكتبة مش في الحزمة"


def item_27():
    html = read("templates/three/room.html")
    assert '<img id="brandlogo" alt="">' in html, "الشعار مش صورة أصل معتمد"
    assert "__LOGO_DISPLAY__" in html, "الشعار مخفي افتراضيًا بدل ما البناء يفعّله"
    assert "display:none" not in html, "الشعار مخفي في القالب"
    assert "<svg" not in html.split('id="brandlogo"')[1][:200], "فيه رسم بديل للشعار"


def item_28():
    src = read("scripts/three/fetch_three.sh")
    assert re.search(r"[0-9a-f]{64}", src), "مفيش بصمة مثبتة (٦٤ حرف) في السكربت"
    assert "three.min.js" in src


def item_29():
    need("scripts/three/build_scene.py", "dirname(os.path.abspath(__file__))")


def item_30():
    d = tempfile.mkdtemp()
    try:
        out = os.path.join(d, "scene.html")
        spec = {"logo": True, "inline_three": True, "background": "#1B2B4B", "out": out}
        sp = os.path.join(d, "spec.json")
        json.dump(spec, open(sp, "w", encoding="utf-8"))
        r = run("scripts/three/build_scene.py", "--spec", sp, "--out", out)
        assert r.returncode == 0, r.stdout + r.stderr
        html = open(out, encoding="utf-8").read()
        assert "1B2B4B" in html, "الخلفية من المواصفات مش متطبقة"
        assert 'id="brandlogo" src="octagon-84.png"' in html, "الشعار من المواصفات مش متطبق"
        assert "<script" in html and len(html) > 200000, "المكتبة مش مدموجة مع inline_three"
        assert "display:none" not in html, "الشعار لسه مخفي في المشهد"
        # سطح عاجي + مارك ذهبي = الأساس (قرار المالك)، والبناء بينجح
        spec2 = {"logo": True, "inline_three": True, "background": "#F4ECDA", "out": out}
        json.dump(spec2, open(sp, "w", encoding="utf-8"))
        r2 = run("scripts/three/build_scene.py", "--spec", sp, "--out", out)
        assert r2.returncode == 0, (r2.returncode, r2.stdout, r2.stderr)
        html2 = open(out, encoding="utf-8").read()
        assert 'id="brandlogo" src="octagon-84.png"' in html2, "المارك مش متطبق على السطح العاجي"
        # لكن حبر مرسوم لخلفية داكنة (النسخة العاجية) على سطح عاجي بيفشل
        ivory = os.path.join(d, "lockup-hero-horizontal-ivory-v1.4.png")
        shutil.copy(os.path.join(ROOT, "assets", "logo", "lockup-hero-horizontal-ivory-v1.4.png"), ivory)
        spec3 = {"logo": os.path.basename(ivory), "inline_three": True, "background": "#F4ECDA", "out": out}
        json.dump(spec3, open(sp, "w", encoding="utf-8"))
        r3 = run("scripts/three/build_scene.py", "--spec", sp, "--out", out)
        assert r3.returncode == 6, (r3.returncode, r3.stdout, r3.stderr)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def item_31():
    need("templates/remotion/src/Film.tsx", "octagon-240.png")
    forbid("templates/remotion/src/Film.tsx", "lockup-hero-horizontal-ivory")


def item_32():
    need("scripts/video/build.py", "def panel_geom", "def wrap_lines", "FONTS", "INK", "GOLD", "def font_path")


def item_33():
    src = read("scripts/video/build_props.py")
    for flag in ("--project", "--tmap", "--out"):
        assert flag in src, "مش وسيط سطر أوامر: " + flag
    forbid("scripts/video/build_props.py", "/Users/", "C:\\")


def _props_project(d, words):
    project = {"fps": 25, "hook_seconds": 0.0, "tail_seconds": 0.0,
               "sentences": [{"text": " ".join(words), "words": words, "segments": [0, len(words) - 1]}],
               "shots": [{"img": "shots/shot-01.png", "sentence": 0, "from": 0.0, "to": 0.5,
                          "subject": "موضوع"},
                         {"img": "shots/shot-02.png", "sentence": 0, "from": 0.5, "to": 1.0,
                          "subject": "موضوع"}]}
    tmap = [{"t": i * 0.5, "dur": 0.5} for i in range(len(words))]
    pp = os.path.join(d, "project.json")
    tp = os.path.join(d, "tmap.json")
    json.dump(project, open(pp, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(tmap, open(tp, "w", encoding="utf-8"), ensure_ascii=False)
    return pp, tp


def item_34():
    d = tempfile.mkdtemp()
    try:
        words = "أول كلمة على الحدود بين مشهدين".split()
        pp, tp = _props_project(d, words)
        out = os.path.join(d, "timeline.json")
        r = run("scripts/video/build_props.py", "--project", pp, "--tmap", tp, "--out", out)
        assert r.returncode == 0, r.stdout + r.stderr
        tl = json.load(open(out, encoding="utf-8"))
        seen = [w["text"] for sh in tl["shots"] for w in sh.get("words", [])]
        assert sorted(seen) == sorted(words), (seen, words)
        assert all(sh.get("caption") == " ".join(words) for sh in tl["shots"]), tl["shots"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def item_35():
    need("scripts/video/gates.py", "true_peak", "loudnorm")


def item_36():
    need("scripts/video/gates.py", "G1 timeline present")


def item_37():
    need("scripts/video/gates.py", "lufs_landscape")


def item_38():
    need("scripts/video/gates.py", "logo sha256")


def item_39():
    need("scripts/video/run.sh", "MUSIC_REQUIRED")
    need("scripts/video/preflight.py", "music_required")


def item_40():
    src = read("scripts/video/palette_check.py")
    assert "0x" in src, "الفحص مش بيقرا 0xRRGGBB"
    assert "{3}" in src, "الفحص مش بيقرا #RGB الثلاثي"


def item_41():
    r = lint_on('<a href="tel:٠١٠١٢٣٤٥٦٧٨">اتصال</a>')
    assert r.returncode != 0, "رقم بأرقام عربية عدّى من الفحص"


def item_42():
    src = read("scripts/brand_lint.py")
    assert "ضمان" in src and "مضمون" in src, "الفاحص مش بيمسك الادعاءات"
    r = lint_on('<p>بنقدم ضمان ١٠ سنين</p>')
    assert r.returncode != 0, "ادعاء الضمان عدّى من الفحص"


def item_43():
    for text in ("<p>القناع ده</p>", "<p>بيتك بيتهد وبنهار</p>", "<p>شغل باتقان</p>"):
        r = lint_on(text)
        assert r.returncode == 0, (text, r.stdout)


def item_44():
    need("scripts/xlsx/build_xlsx.py", "mismatches", "_cell_num")


def item_45():
    d = tempfile.mkdtemp()
    try:
        spec = {"sheets": [{"name": "s", "columns": [{"header": "a"}, {"header": "b"}],
                            "rows": [["x"]]}]}
        sp = os.path.join(d, "spec.json")
        json.dump(spec, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        r = run("scripts/xlsx/build_xlsx.py", "--spec", sp, "--out", os.path.join(d, "o.xlsx"))
        assert r.returncode == 4, (r.returncode, r.stdout, r.stderr)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def item_46():
    for f in os.listdir(os.path.join(ROOT, "schemas")):
        if f.endswith(".schema.json"):
            sch = json.load(open(os.path.join(ROOT, "schemas", f), encoding="utf-8"))
            assert "$schema" in sch, f
    assert os.path.isdir(os.path.join(ROOT, "schemas", "examples"))


def item_47():
    need("schemas/examples/asset-register.json", '"brand_asset": true')


def item_48():
    need("scripts/studio/quality_report.py", "pix_fmt", "sample_rate", "audio_channels", "video_codec")


def item_49():
    need("tests/run_tests.sh", "test_runner_integration.sh")
    forbid("tests/test_runner_integration.sh", "test_render_real.sh")


def item_50():
    need("templates/remotion/src/Film.tsx", "#F4ECDA", "#1B2B4B", "ItqanArabic")
    cfg = json.load(open(os.path.join(ROOT, "templates", "remotion", "config.json"), encoding="utf-8"))
    assert cfg["type"]["font"] == "NotoKufiArabic-Bold.ttf", cfg["type"]


def item_51():
    need("scripts/video/text_layout.py", "raise")


def item_52():
    need("scripts/video/vo_trim.py", "silence_spans")


def item_53():
    forbid("references/video-pipeline.md", "٢٣٣", "233", "١٧٢", "172")


def item_54():
    forbid("references/video-pipeline.md", "٩ سكربتات", "تسع سكربتات", "٨ سكربتات")


def item_55():
    need("references/roles/accountant.md", "منع تعداد الخدمات يخص المحتوى التسويقي")


def item_56():
    need("references/research.md", "سرد قصير")


def item_57():
    need("references/content-rules.md", "## ١.")
    need("references/design-review.md", "content-rules.md")


CASES = {n: globals()["item_%02d" % n] for n in range(1, 58)}


class Original57(unittest.TestCase):
    pass


BRAND_ITEMS = {7, 30}
LIBRARY_ITEMS = {26}


def _make(n, fn):
    def t(self, fn=fn, n=n):
        if n in BRAND_ITEMS and not BRAND_PACK:
            self.skipTest("brand pack not installed")
        if n in LIBRARY_ITEMS and not LIBRARY:
            self.skipTest("library not included in this package")
        try:
            fn()
        except AssertionError as e:
            raise AssertionError("بند %d: %s" % (n, e))
    t.__name__ = "test_item_%02d" % n
    t.__doc__ = fn.__doc__
    setattr(Original57, t.__name__, t)


for _n, _fn in CASES.items():
    _make(_n, _fn)


if __name__ == "__main__":
    unittest.main()

