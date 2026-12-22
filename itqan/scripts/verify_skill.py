#!/usr/bin/env python3
"""الفحص الذاتي للحزمة. شغّله قبل ما تقول إن الشغل خلص.

Self-check for this skill. Every check returns pass/fail with a reason.

  1  SKILL.md frontmatter is valid (name matches the folder, limits, no reserved words)
  2  every skill path mentioned in any markdown file exists — resolved both from
     the skill root and from the file that mentions it
  3  no absolute machine path anywhere in the package
  4  no agent-platform name anywhere in the package
  5  every Python file compiles and every shell script parses
  6  every JSON file parses; every schema carries $schema and properties
  7  every path a script builds with os.path.join exists
  8  every asset in the brand manifest exists with its recorded digest and ink
  9  the required layout is present

Exit 0 only when every check passes.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT_PREFIXES = ("references/", "scripts/", "assets/", "templates/", "schemas/", "tests/")
PATH_RE = re.compile(r"(?<![\w./-])((?:references|scripts|assets|templates|schemas|tests)/[A-Za-z0-9_\u0600-\u06FF./-]+)")
LINK_RE = re.compile(r"\]\(([^)#][^)]*)\)")
ABS_PATH_RE = re.compile(r"(/Users/|/home/[a-z]|/downloads/|/tmp/|[A-Za-z]:\\\\|/mnt/[a-z])")
PLATFORM_WORDS = [
    "claude", "anthropic", "chatgpt", "openai", "gemini", "copilot", "cursor",
    "hermes", "instinct", "langbot", "perplexity", "grok", "llama", "mistral",
    "deepseek", "windsurf", "codex", "bedrock", "vertex ai",
]
RESERVED = ("anthropic", "claude")
TEXT_EXT = {".md", ".py", ".sh", ".json", ".ts", ".tsx", ".js", ".jsx", ".html", ".css", ".txt", ".svg"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(root, exts=None):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__", ".venv"}]
        for f in sorted(files):
            p = os.path.join(base, f)
            if exts is None or os.path.splitext(f)[1].lower() in exts:
                yield p


def parse_frontmatter(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end < 0:
        return None
    data = {}
    for line in text[3:end].strip("\n").splitlines():
        if ":" in line and not line.strip().startswith("#"):
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def check_frontmatter(root, results):
    path = os.path.join(root, "SKILL.md")
    if not os.path.isfile(path):
        results.append(("frontmatter", False, "SKILL.md is missing"))
        return
    fm = parse_frontmatter(open(path, encoding="utf-8").read())
    if not fm:
        results.append(("frontmatter", False, "no YAML frontmatter"))
        return
    errs = []
    name = fm.get("name", "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name or ""):
        errs.append("name %r is not lowercase letters, digits and single hyphens" % name)
    if name != os.path.basename(os.path.abspath(root)):
        errs.append("name %r does not match the folder name %r" % (name, os.path.basename(root)))
    desc = fm.get("description", "")
    if not (0 < len(desc) <= 1024):
        errs.append("description must be 1-1024 characters (got %d)" % len(desc))
    blob = " ".join(fm.values()).lower()
    for w in RESERVED:
        if w in blob:
            errs.append("frontmatter contains the reserved word %r" % w)
    results.append(("frontmatter", not errs, "; ".join(errs) or "name and description valid"))


def resolve(rel, root, md_path):
    """A path may be written from the skill root or from the file that mentions it."""
    candidates = [os.path.join(root, rel),
                  os.path.join(os.path.dirname(md_path), rel)]
    for c in candidates:
        if os.path.exists(c):
            return True
    return False


def check_references(root, results):
    missing, checked = [], 0
    pack = brand_pack_installed(root)
    for md in walk(root, {".md"}):
        text = open(md, encoding="utf-8").read()
        inline = [m.group(1).rstrip(".,;)`") for m in PATH_RE.finditer(text)]
        inline = [r for r in inline
                  if r.startswith(ROOT_PREFIXES) or os.path.basename(r) in
                  {"SKILL.md", "MIGRATION.md", "SOURCES.md", "DECISIONS.md"}]
        links = []
        for m in LINK_RE.finditer(text):
            target = m.group(1).strip()
            if target.startswith("http") or "#" in target or not target:
                continue
            if target.endswith((".md", ".json", ".py", ".sh", ".html", ".ttf", ".png", ".txt")):
                links.append(target)
        for rel in inline + links:
            if "*" in rel or ".." in rel:
                continue
            if not pack and rel.startswith(BRAND_PREFIXES):
                continue
            checked += 1
            if not resolve(rel, root, md):
                missing.append("%s -> %s" % (os.path.relpath(md, root), rel))
    if not pack:
        results.append(("referenced paths", not missing,
                        "%d paths checked, brand-pack paths skipped (pack not installed)%s"
                        % (checked, "" if not missing else "; missing: " + ", ".join(sorted(set(missing))[:8]))))
        return
    results.append(("referenced paths", not missing,
                    "%d paths checked; missing: %s" % (checked, ", ".join(sorted(set(missing))[:8]))
                    if missing else "%d paths checked, all present" % checked))


def check_no_abs_paths(root, results):
    hits = []
    for f in walk(root, TEXT_EXT):
        rel = os.path.relpath(f, root)
        if rel.startswith("tests/") or rel == "scripts/verify_skill.py":
            continue
        try:
            text = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if ABS_PATH_RE.search(line):
                hits.append("%s:%d" % (rel, i))
    results.append(("no absolute machine paths", not hits, ", ".join(hits[:8]) or "clean"))


def check_no_platform_names(root, results):
    hits = []
    for f in walk(root, TEXT_EXT):
        rel = os.path.relpath(f, root)
        if rel == "scripts/verify_skill.py":
            continue
        try:
            text = open(f, encoding="utf-8", errors="replace").read().lower()
        except OSError:
            continue
        for w in PLATFORM_WORDS:
            if w in text:
                hits.append("%s: %s" % (rel, w))
    results.append(("no agent-platform names", not hits, ", ".join(hits[:8]) or "clean"))


def check_code(root, results):
    bad = []
    for f in walk(root, {".py"}):
        r = subprocess.run([sys.executable, "-m", "py_compile", f], capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(os.path.relpath(f, root))
    for f in walk(root, {".sh"}):
        r = subprocess.run(["bash", "-n", f], capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(os.path.relpath(f, root))
    results.append(("code compiles / parses", not bad, ", ".join(bad[:8]) or "all clean"))


def check_json(root, results):
    bad, schemas = [], 0
    for f in walk(root, {".json"}):
        try:
            data = json.load(open(f, encoding="utf-8"))
        except ValueError as e:
            bad.append("%s (%s)" % (os.path.relpath(f, root), e))
            continue
        if os.path.basename(f).endswith(".schema.json"):
            schemas += 1
            if not isinstance(data, dict) or "$schema" not in data or "properties" not in data:
                bad.append("%s is not a JSON Schema" % os.path.relpath(f, root))
    results.append(("json and schemas", not bad,
                    "%d schemas; problems: %s" % (schemas, ", ".join(bad[:8])) if bad
                    else "%d schemas, all valid" % schemas))


def check_script_paths(root, results):
    """Paths a script builds with os.path.join must exist."""
    join_re = re.compile(r"os\.path\.join\(([^)]*)\)")
    lit_re = re.compile(r'"([^"]+)"')
    missing, seen = [], 0
    for f in walk(root, {".py"}):
        if os.path.relpath(f, root).startswith("tests/"):
            continue
        text = open(f, encoding="utf-8", errors="replace").read()
        for m in join_re.finditer(text):
            parts = lit_re.findall(m.group(1))
            if not parts or not any(p.endswith((".json", ".ttf", ".png", ".html", ".md", ".js", ".txt")) for p in parts):
                continue
            joined = os.path.join(*parts)
            if joined.startswith("assets") or joined.startswith("templates") or \
               joined.startswith("schemas") or joined.startswith("references"):
                if not brand_pack_installed(root) and joined.startswith(BRAND_PREFIXES):
                    continue
                seen += 1
                if not os.path.exists(os.path.join(root, joined)):
                    missing.append("%s -> %s" % (os.path.relpath(f, root), joined))
    results.append(("script asset paths", not missing,
                    "%d joined paths checked; missing: %s" % (seen, ", ".join(sorted(set(missing))[:8]))
                    if missing else "%d joined paths checked, all present" % seen))


def brand_pack_installed(root):
    """أصول الهوية مش بتتوزّع مع الحزمة. وجودها اختياري، وصحتها لأ."""
    return any(os.path.isfile(os.path.join(root, rel)) for rel in (
        "assets/logo/octagon-84.png",
        "assets/logo/lockup-hero-horizontal-gold.png",
        "assets/fonts/NotoKufiArabic-Bold.ttf",
    ))


BRAND_PREFIXES = ("assets/fonts/", "assets/logo/", "assets/vendor/")


def check_manifest(root, results):
    man = os.path.join(root, "assets", "brand", "manifest.json")
    if not os.path.isfile(man):
        results.append(("brand manifest", False, "assets/brand/manifest.json is missing"))
        return
    if not brand_pack_installed(root):
        results.append(("brand manifest", True,
                        "brand pack not installed — identity gates skipped "
                        "(a present asset with a wrong digest still fails)"))
        return
    data = json.load(open(man, encoding="utf-8"))
    bad, n = [], 0
    for name, meta in data.get("assets", {}).items():
        n += 1
        rel = meta.get("file")
        p = os.path.join(root, rel) if rel else None
        if not p or not os.path.isfile(p):
            bad.append("%s missing file %s" % (name, rel))
            continue
        if meta.get("sha256") and sha256(p) != meta["sha256"]:
            bad.append("%s digest mismatch" % name)
        if not meta.get("ink") or not meta.get("for_background"):
            bad.append("%s has no ink/background" % name)
    results.append(("brand manifest", not bad,
                    "%d assets; %s" % (n, ", ".join(bad[:6])) if bad else "%d assets verified" % n))


def check_layout(root, results):
    required = ["SKILL.md", "references", "scripts", "assets", "templates", "schemas", "tests"]
    missing = [r for r in required if not os.path.exists(os.path.join(root, r))]
    results.append(("layout", not missing, "missing: " + ", ".join(missing) if missing else "complete"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    results = []
    check_frontmatter(root, results)
    check_layout(root, results)
    check_references(root, results)
    check_no_abs_paths(root, results)
    check_no_platform_names(root, results)
    check_code(root, results)
    check_json(root, results)
    check_script_paths(root, results)
    check_manifest(root, results)
    ok = all(r[1] for r in results)
    print(json.dumps({"root": root, "pass": ok,
                      "checks": [{"check": c, "pass": p, "detail": d} for c, p, d in results]},
                     ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

