#!/usr/bin/env python3
"""بيانات فيديو يوتيوب من نقطة oEmbed العامة — بلا مفتاح وبلا تسجيل دخول.

YouTube metadata via the public oEmbed endpoint. Verified working 2026-12-18.
Transcripts are NOT available this way; the transcript route is in
references/research.md.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request


def meta(url):
    ep = "https://www.youtube.com/oembed?" + urllib.parse.urlencode({"url": url, "format": "json"})
    req = urllib.request.Request(ep, headers={"User-Agent": "itqan-research/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    a = ap.parse_args()
    try:
        d = meta(a.url)
    except Exception as e:
        print("FAILED: %s" % e, file=sys.stderr)
        return 1
    print("TITLE: %s" % d.get("title"))
    print("AUTHOR: %s (%s)" % (d.get("author_name"), d.get("author_url")))
    print("THUMB: %s" % d.get("thumbnail_url"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

