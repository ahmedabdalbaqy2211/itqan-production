#!/usr/bin/env python3
"""بناء مشهد ثلاثي الأبعاد في ملف HTML واحد.

Build one self-contained scene HTML from a JSON spec. Every field in the spec is
applied; `inline_three` embeds the pinned library, otherwise the library is
copied next to the output so the relative path always resolves. The brand mark
is placed as the approved original image, and its ink must match the scene
background (navy on light, ivory on dark — never gold on a light background).
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
ASSETS = os.path.join(SKILL, "assets", "logo")
BASE = os.path.join(SKILL, "templates", "three", "room.html")
VENDOR = os.path.join(SKILL, "assets", "vendor", "three.min.js")
TOKENS = os.path.join(SKILL, "assets", "brand-tokens.json")
MANIFEST = os.path.join(SKILL, "assets", "brand", "manifest.json")


def approved_palette():
    tok = json.load(open(TOKENS, encoding="utf-8"))
    return {k: v["hex"].upper() for k, v in tok["palette"].items()}


def manifest():
    if os.path.isfile(MANIFEST):
        return json.load(open(MANIFEST, encoding="utf-8")).get("assets", {})
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--inline-three", action="store_true")
    a = ap.parse_args()

    spec = json.load(open(a.spec, encoding="utf-8"))
    html = open(BASE, encoding="utf-8").read()
    pal = approved_palette()
    inline = bool(spec.get("inline_three", False)) or a.inline_three
    out_dir = os.path.dirname(os.path.abspath(a.out)) or "."

    bg = (spec.get("background") or pal["ivory"]).upper()
    html = html.replace("__BG__", bg)
    html = html.replace("__NAVY__", pal["navy"]).replace("__SAND__", pal["sand"])
    html = html.replace("__TITLE__", spec.get("title") or "مشهد إتقان")
    html = html.replace("__HUD__", spec.get("hud") or "مشهد توضيحي — مش صورة واقعية")

    wanted = {"floor": "NAVY", "wall": "IVORY", "accent": "GOLD"}
    for key, const in wanted.items():
        value = (spec.get("palette", {}) or {}).get(key)
        if value:
            if value.upper() not in set(pal.values()):
                print("PALETTE FAIL: %s=%s is not in the approved palette" % (key, value), file=sys.stderr)
                return 5
            html = re.sub(r"\b%s=0x[0-9A-Fa-f]{6}" % const,
                          "%s=0x%s" % (const, value.upper().lstrip("#")), html)

    logo = spec.get("logo")
    if logo is None:
        print("LOGO FAIL: المشهد لازم يحدد logo (true للأصل المعتمد، أو اسم ملف أصل مسجّل)",
              file=sys.stderr)
        return 6
    if logo is True:
        # true = the approved mark itself (never a stand-in drawing)
        logo = "octagon-84.png"
        src = os.path.join(ASSETS, logo)
        if not os.path.isfile(src):
            print("LOGO FAIL: %s is missing from assets/logo" % logo, file=sys.stderr)
            return 6
    elif logo:
        src = os.path.join(os.path.dirname(os.path.abspath(a.spec)), logo)
    if logo:
        if not os.path.isfile(src):
            print("LOGO FAIL: %s not found next to the spec" % logo, file=sys.stderr)
            return 6
        entry = next((v for v in manifest().values()
                      if os.path.basename(v.get("file", "")) == os.path.basename(logo)), None)
        if entry is None:
            print("LOGO FAIL: %s is not an approved original in assets/brand/manifest.json" % logo,
                  file=sys.stderr)
            return 6
        dark = bg.upper() != pal["ivory"]
        if entry.get("for_background") == "light" and dark:
            print("LOGO FAIL: %s is drawn for a light background, the scene is dark" % logo, file=sys.stderr)
            return 6
        if entry.get("for_background") == "dark" and not dark:
            print("LOGO FAIL: %s is drawn for a dark background, the scene is light" % logo, file=sys.stderr)
            return 6
        dst = os.path.join(out_dir, os.path.basename(logo))
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy(src, dst)
        html = html.replace('<img id="brandlogo" alt="">',
                            '<img id="brandlogo" src="%s" alt="">' % os.path.basename(logo))
        html = html.replace("__LOGO_DISPLAY__", "block")
    else:
        html = html.replace("__LOGO_DISPLAY__", "none")

    if inline:
        if not os.path.isfile(VENDOR):
            print("VENDOR FAIL: %s is missing — run scripts/three/fetch_three.sh first" % VENDOR,
                  file=sys.stderr)
            return 7
        lib = open(VENDOR, encoding="utf-8").read()
        html = html.replace('<script src="__THREE_SRC__"></script>', "<script>\n" + lib + "\n</script>")
    else:
        if not os.path.isfile(VENDOR):
            print("VENDOR FAIL: %s is missing — run scripts/three/fetch_three.sh first" % VENDOR,
                  file=sys.stderr)
            return 7
        shutil.copy(VENDOR, os.path.join(out_dir, "three.min.js"))
        html = html.replace("__THREE_SRC__", "./three.min.js")

    os.makedirs(out_dir, exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(html)
    print(json.dumps({"out": a.out, "bytes": len(html.encode("utf-8")),
                      "inline_three": inline, "logo": bool(logo)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
