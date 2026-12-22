#!/usr/bin/env python3
"""علامات الكلام الآلي في العربي المصري — فحص نص قبل ما يوصل للمالك.

Arabic copy review: catches the constructions that make a script read as
machine-written. Each finding carries the tell's number from
references/ai-tells-ar.md, the line, and the fix in plain words.

    python3 scripts/ai_tells.py PROJECT/script.md
    python3 scripts/ai_tells.py --text "في عالم التشطيبات، من المهم أن نلاحظ…"
    python3 scripts/ai_tells.py PROJECT/script.md --json --max 20

Exit 0 = clean, 1 = tells found, 2 = nothing to check.
"""
import argparse
import json
import re
import sys

AR = "\u0600-\u06FF"
TELLS = [
    ("T1", "مقدمة عامة قبل الموضوع", r"في عالم|في ظل التطور|في ظل التقدم|في عصر",
     "ابدأ بالفعل نفسه: «الوزرة بتحمي الحيطة من الماية»"),
    ("T2", "«من المهم» و«من الضروري»", r"من المهم|من الضروري|من الأهمية بمكان",
     "شيل التحذير وسيب الجملة — معناها شايل نفسه"),
    ("T3", "«لا شك أن» و«مما لا شك فيه»", r"لا شك أن|لا شك في|مما لا شك فيه|بلا شك",
     "قول الجملة على طول، من غير توكيد فاضي"),
    ("T4", "«ليس فقط… بل أيضاً»", r"ليس فقط|لا يقتصر[\s\S]{0,15}على",
     "«المعجون بيملا وبيحمي» — اربط بالفعل مش بالتركيب المترجم"),
    ("T5", "«دعنا نتحدث عن» و«خلينا نغوص في»", r"دعنا|دعونا|خلينا نغوص|نغوص في|نتحدث عن",
     "ادخل في الموضوع: «الجبس حاجتين: بلاستر وبورد»"),
    ("T6", "التلاتيات المتكلفة", r"دقة[\s\S]{0,6}جودة|جودة[\s\S]{0,6}احترافية|احترافية[\s\S]{0,6}إبداع",
     "جملة واحدة concrete بدل تلات صفات"),
    ("T7", "كلمات الشركات الفاضية", r"رحلة|تجربة استثنائية|تجربة فريدة|حلول مبتكرة|حلول متكاملة|نسعى|نلتزم|أعلى المعايير",
     "استبدلها بمعلومة تتفند أو بشيلها"),
    ("T8", "«يُعد» و«تم» بدل الفعل المباشر", r"يُعد|يعتبر من|تم اختيار|تم تنفيذ|تم استخدام|تم رفع",
     "قول مين عمل إيه: «اخترناه عشان…»"),
    ("T9", "«بالإضافة إلى ذلك» و«علاوة على ذلك»", r"بالإضافة إلى ذلك|علاوة على ذلك|فضلًا عن ذلك|فضلا عن ذلك",
     "«وكمان» أو انتقال حقيقي للفكرة اللي بعدها"),
    ("T10", "«في الختام» و«يمكن القول»", r"في الختام|يمكن القول|خلاصة القول|في النهاية يمكن",
     "اقفل بحاجة concrete: «آخر حاجة…»"),
    ("T11", "«تجدر الإشارة» و«الجدير بالذكر»", r"تجدر الإشارة|الجدير بالذكر|من الجدير بالذكر",
     "قول الحاجة على طول بدل ما تقول إنك هتقولها"),
    ("T12", "الوعظ والوصايا", r"يجب عليك|عليك دائمًا|عليك دائما|احرص على|لا تنسى أن|لا تنسَ أن",
     "حوّلها لتجربة: «اختار فني شاف شغل زي ده»"),
    ("T13", "رقم مستدير بلا مصدر", r"\d+\s*(?:٪|%)",
     "اربط الرقم بمصدر أو استبدله بقياس من شغل حقيقي"),
    ("T14", "تكرار المرادف في نفس السطر", r"احترافي[\s\S]{0,12}متقن|متقن[\s\S]{0,12}عالي الجودة|نضيف[\s\S]{0,12}مرتب",
     "كلمة واحدة تكفي: «شغل نضيف»"),
    ("T15", "الشرطة والنقطتين في نص عربي على الشاشة", r"[%s]\s*[:—–]\s*[%s]" % (AR, AR),
     "شيل العلامة: «السيراميك أهم خامة»"),
    ("T16", "الترجمة الحرفية للمصطلح الأجنبي", r"غسيل الحيطة|كوف\b|فينيش|لايتنج",
     "«تنضيف الحيطة» و«إضاءة مخفية» — المصطلح الغلط بيوقف الفهم"),
    ("T17", "الإفراط في «بشكل» و«كذلك»", r"بشكل كبير|بشكل عام|بشكل واضح|كذلك",
     "«جامد» و«كمان» بدل الحشو"),
    ("T18", "سؤال بلاغي في الأول من غير إجابة", r"هل تساءلت|هل فكرت يومًا|هل فكرت يوما|هل تعلم أن",
     "جاوب على السؤال في نفس الجملة، أو ابدأ بالإجابة"),
]


def scan(text):
    findings = []
    for tid, label, pattern, fix in TELLS:
        for m in re.finditer(pattern, text):
            line = text.count("\n", 0, m.start()) + 1
            findings.append({"tell": tid, "label": label,
                             "line": line, "match": m.group(0).strip(), "fix": fix})
    findings.sort(key=lambda f: (f["line"], f["tell"]))
    return findings


def main():
    ap = argparse.ArgumentParser(description="فحص علامات الكلام الآلي في النص العربي")
    ap.add_argument("file", nargs="?", help="ملف النص (.md أو .txt)")
    ap.add_argument("--text", default="", help="نص على الطاير بدل ملف")
    ap.add_argument("--json", action="store_true", help="اطبع النتايج JSON")
    ap.add_argument("--max", type=int, default=40, help="أقصى عدد نتايج")
    a = ap.parse_args()
    if a.text:
        text, source = a.text, "نص مباشر"
    elif a.file:
        try:
            with open(a.file, encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print("مش قادر أقرا الملف: %s" % e)
            return 2
        source = a.file
    else:
        print("محتاج ملف أو --text")
        return 2

    findings = scan(text)[: a.max]
    report = {"source": source, "verdict": "FAIL" if findings else "PASS",
              "count": len(findings), "findings": findings}
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    elif findings:
        print("FAIL — %d علامة كلام آلي:" % len(findings))
        for f in findings:
            print("  سطر %d · %s %s · «%s»" % (f["line"], f["tell"], f["label"], f["match"]))
            print("      الإصلاح: %s" % f["fix"])
    else:
        print("PASS — مفيش علامات كلام آلي.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
