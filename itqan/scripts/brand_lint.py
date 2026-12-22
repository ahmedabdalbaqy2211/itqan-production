#!/usr/bin/env python3
"""بوابة الهوية والمحتوى لكل سطح يشوفه العميل.

Identity and content gate for anything a customer will see.

    python3 brand_lint.py --contrast [--fail-on-rejected]
    python3 brand_lint.py --scan page.html src/ [--surface public|internal|all] [--lenient]
    python3 brand_lint.py --on-screen onscreen.txt

Rules (each one is a numbered rule in references/brand.md or content-rules.md):
  colours   approved palette only; superseded hexes, black and red always fail
  gold      gold is never a text colour
  cities    no city or district name on a public surface (Arabic word boundary)
  phones    no phone number, in any digit system or spacing
  claims    no warranty, duration, customer-count, experience or "free" promise
  listing   no list of separate services in marketing copy
  name      the business name is written one way only
  tone      no exclamation marks in Arabic copy
  on-screen no colon, question mark or semicolon inside on-screen Arabic

Exit 1 when a hard error is found.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TOKENS = os.path.join(SKILL, "assets", "brand-tokens.json")

HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|0x[0-9a-fA-F]{6}\b")
CSS_COLOUR_WORD = re.compile(r"(?<![a-z-])(red|black|darkred|crimson|maroon)(?![a-z-])", re.I)
AR_DIGITS = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
AR_DIGITS.update({ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")})
AR = "\u0621-\u064A"

CITIES = [
    "بنها", "القاهرة", "الجيزة", "طنطا", "المنصورة", "الإسكندرية", "الاسكندرية",
    "شبين", "قليوب", "الزقازيق", "المنوفية", "القليوبية", "بني سويف", "الفيوم", "أسيوط",
    "أسوان", "الأقصر", "الاقصر", "بورسعيد", "السويس", "الإسماعيلية", "دمياط", "كفر الشيخ",
    "دمنهور", "الغربية", "سوهاج", "قنا", "مرسى مطروح", "العين السخنة", "حلوان", "المعادي",
    "مدينة نصر", "المهندسين", "6 أكتوبر", "الشيخ زايد", "التجمع الخامس", "مدينتي",
]
LATIN_CITIES = ["cairo", "giza", "banha", "tanta", "mansoura", "alexandria", "zagazig",
                "ismailia", "portsaid", "suez", "faiyum", "luxor", "aswan", "damietta"]

PHONE_PATTERNS = [
    re.compile(r"\+?20[\s\-]?1[0125]\d{8}(?!\d)"),
    re.compile(r"(?<!\d)0?1[0125]\d{8}(?!\d)"),
    re.compile(r"(?<!\d)0[2-9]\d{7}(?!\d)"),
]

CLAIMS = [
    (r"ضمان|ضمانة|نضمن|مضمون", "ضمان أو وعد"),
    (r"سنين خبرة|سنوات خبرة|سنة خبرة|خبرة\s*\d+", "ادعاء سنوات خبرة"),
    (r"عدد\s*العملاء|\d+\s*عميل|عميل\s*سعيد", "ادعاء عدد عملاء"),
    (r"مجان|مجاني|مجانية|ببلاش", "عرض مجاني غير معتمد"),
    (r"\d+\s*(?:يوم|أسبوع|شهر)\s*(?:تنفيذ|تسليم|تركيب)|في\s*\d+\s*يوم", "وعد زمني"),
    (r"أفضل\s+في|الأفضل|الأول\s+في|رقم\s*واحد|الأسرع|نسبة\s*نجاح", "ادعاء تفوق"),
]
SERVICES = ["جبس بورد", "جبسوم", "دهانات", "سيراميك", "تشطيب كامل", "نجارة", "كهرباء", "سباكة", "محارة"]
BRAND_MISSPELLING = re.compile(r"(?<![%s])اتقان(?![%s])" % (AR, AR))
ON_SCREEN_BANNED = re.compile(r"[:\u061b\u061f]")

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".mypy_cache"}
TEXT_EXT = {".md", ".txt", ".html", ".htm", ".tsx", ".ts", ".jsx", ".js", ".css",
            ".scss", ".json", ".svg", ".py", ".sh"}
# only these paths inside THIS skill are treated as internal documentation
INTERNAL_DIRS = ("references", "schemas", "tests", "scripts")
INTERNAL_NAMES = {"SKILL.md", "README.md", "MIGRATION.md", "SOURCES.md", "CHANGELOG.md"}


def load_tokens(path=TOKENS):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def norm_hex(raw):
    h = raw.lower()
    if h.startswith("0x"):
        h = "#" + h[2:]
    if len(h) == 4:                       # #abc -> #aabbcc
        h = "#" + "".join(c * 2 for c in h[1:])
    return h.upper()


def hex_rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def lum(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = lum(hex_rgb(a)), lum(hex_rgb(b))
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def is_red(rgb):
    r, g, b = rgb
    return r >= 120 and r >= g + 55 and r >= b + 55


def is_black(rgb):
    return max(rgb) < 60


def is_internal(path):
    """Internal documentation, judged only inside this skill's own tree."""
    real = os.path.abspath(path)
    if not real.startswith(os.path.abspath(SKILL) + os.sep):
        return False
    rel = os.path.relpath(real, SKILL)
    parts = rel.split(os.sep)
    if parts and parts[0] in INTERNAL_DIRS:
        return True
    return os.path.basename(real) in INTERNAL_NAMES


def normalise(text):
    return text.translate(AR_DIGITS)


def scan_text(path, text, ok_hex, banned_hex, superseded, surface, lenient, terms=()):
    problems = []
    if "brand-lint: ignore-file" in text:
        return problems
    level = "warn" if lenient else "error"

    def add(i, msg, lvl="error"):
        problems.append((path, i, lvl, msg))

    for i, raw in enumerate(text.splitlines(), 1):
        line = normalise(raw)
        for m in HEX.finditer(line):
            hx = norm_hex(m.group(0))
            rgb = hex_rgb(hx)
            if hx in superseded:
                add(i, "لون ملغي من الباليت القديمة %s" % hx)
            elif hx in banned_hex or is_black(rgb):
                add(i, "أسود/داكن جدا %s — استخدم الكحلي" % hx)
            elif is_red(rgb):
                add(i, "أحمر %s — ممنوع في الهوية" % hx)
            elif hx not in ok_hex:
                add(i, "لون برة الباليت %s" % hx, level)
        if path.lower().endswith((".css", ".html", ".htm", ".svg", ".tsx", ".jsx")):
            for m in CSS_COLOUR_WORD.finditer(line):
                add(i, "كلمة لون ممنوعة: %s" % m.group(1))
        # gold is an accent, never a text colour
        if re.search(r"color\s*:\s*[\"']?(#BE9536|GOLD)\b", line, re.I) or \
           re.search(r"\.text\(.*B\.GOLD", line):
            add(i, "الذهبي مستخدم كلون نص — النص كحلي دايماً")

        if surface != "internal":
            for city in CITIES:
                if re.search(r"(?<![%s])%s(?![%s])" % (AR, re.escape(city), AR), line):
                    add(i, "اسم مدينة على سطح عام: %s" % city)
            low = line.lower()
            for city in LATIN_CITIES:
                if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(city), low):
                    add(i, "اسم مدينة على سطح عام: %s" % city)
            compact = re.sub(r"(?<=\d)[\s\-.](?=\d)", "", line)
            for pat in PHONE_PATTERNS:
                for m in pat.finditer(compact):
                    add(i, "رقم تليفون على سطح عام: %s" % m.group(0))
            for pat, label in CLAIMS:
                if re.search(pat, line):
                    add(i, "%s — ممنوع بلا مصدر معتمد" % label)
            for term in terms:
                if term in line:
                    add(i, "كلمة ممنوعة: «%s» — مفيش ترجمة حرفية ولا كلمة مخترعة" % term)
            hits = [s for s in SERVICES if s in line]
            if len(hits) >= 2:
                add(i, "تعداد خدمات (%s) — النشاط يتكتب «تشطيبات داخلية»" % " / ".join(hits))
            if "!" in line and re.search(r"[%s]" % AR, line):
                add(i, "علامة تعجب — ممنوعة في النبرة")
        if BRAND_MISSPELLING.search(line):
            add(i, "كتابة غير معتمدة لاسم النشاط — «إتقان»")
    return problems


def scan_paths(paths, surface="public", lenient=False):
    tokens = load_tokens()
    ok_hex = {norm_hex(v["hex"]) for v in tokens["palette"].values() if v.get("hex")}
    ok_hex |= {norm_hex(h) for h in tokens.get("allowed_neutrals", [])}
    banned_hex = {norm_hex(h) for h in tokens["banned"]["colors"] if h.startswith("#") or h.startswith("0x")}
    superseded = {norm_hex(h) for h in tokens.get("superseded_hex", [])}
    terms = tuple(tokens.get("banned", {}).get("terms", []))
    problems = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for f in sorted(files):
                    fp = os.path.join(root, f)
                    if os.path.splitext(f)[1].lower() not in TEXT_EXT:
                        continue
                    if surface == "public" and is_internal(fp):
                        continue
                    try:
                        problems += scan_text(fp, open(fp, encoding="utf-8", errors="replace").read(),
                                              ok_hex, banned_hex, superseded, surface, lenient, terms)
                    except OSError as e:
                        problems.append((fp, 0, "error", "تعذر القراءة: %s" % e))
        elif os.path.isfile(p):
            problems += scan_text(p, open(p, encoding="utf-8", errors="replace").read(),
                                  ok_hex, banned_hex, superseded, surface, lenient, terms)
        else:
            problems.append((p, 0, "error", "المسار غير موجود"))
    return problems


def on_screen(path):
    problems = []
    for i, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        m = ON_SCREEN_BANNED.search(line)
        if m:
            problems.append((path, i, "error", "علامة ترقيم داخل نص على الشاشة: %r" % m.group(0)))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", nargs="+")
    ap.add_argument("--contrast", action="store_true")
    ap.add_argument("--on-screen")
    ap.add_argument("--surface", choices=["public", "internal", "all"], default="public")
    ap.add_argument("--lenient", action="store_true", help="اللون برة الباليت يبقى تحذير مش خطأ")
    ap.add_argument("--fail-on-rejected", action="store_true",
                    help="--contrast يرجع 1 لو فيه زوج ألوان مرفوض")
    a = ap.parse_args()

    tokens = load_tokens()
    pal = tokens["palette"]
    rejected = []
    if a.contrast:
        pairs = [("navy", "ivory"), ("charcoal", "ivory"), ("gold", "navy"),
                 ("navy", "white"), ("gold", "ivory")]
        for fg, bg in pairs:
            if fg not in pal or bg not in pal:
                continue
            ratio = contrast(pal[fg]["hex"], pal[bg]["hex"])
            verdict = "OK" if ratio >= 4.5 else ("نص كبير فقط" if ratio >= 3 else "مرفوض")
            if verdict == "مرفوض":
                rejected.append((fg, bg, ratio))
            print("%-8s على %-8s = %.2f:1  %s" % (fg, bg, ratio, verdict))

    problems = []
    if a.scan:
        problems += scan_paths(a.scan, a.surface, a.lenient)
    if a.on_screen:
        problems += on_screen(a.on_screen)

    if a.scan or a.on_screen:
        errors = [p for p in problems if p[2] == "error"]
        for path, line, level, msg in problems:
            print("%s:%d — [%s] %s" % (path, line, level, msg))
        print(json.dumps({"problems": len(problems), "errors": len(errors),
                          "warnings": len(problems) - len(errors)}, ensure_ascii=False))
        if errors:
            return 1
    if a.fail_on_rejected and rejected:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

