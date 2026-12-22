#!/usr/bin/env python3
"""بريف حملة إتقان — بلا وعود ولا أرقام مخترعة.

Draft a campaign brief in Egyptian Arabic. No network, no writes. The script
never invents a commercial promise and never fixes a runtime structure: the
length follows the information, and the offer comes from the owner or is marked
as pending.
"""
import argparse

HOOKS = [
    "الشق اللي في السقف ده مش عيب دهان",
    "قبل ما تسلم شقتك، اعرف إيه اللي بيتقاس الأول",
]

BANNED = [
    "أسماء مدن أو أرقام تليفونات في أي تصميم — اللينك في الكابشن بس",
    "أحمر أو أسود أو بني في أي تصميم",
    "ضمان أو مدة تنفيذ أو عدد عملاء أو سنين خبرة بدون مصدر موثّق",
    "قائمة خدمات أو باقات مرقّمة في المحتوى التسويقي",
    "ترجمة حرفية أو كلمة مخترعة (مثال مرفوض: «كوف» — الصح «إضاءة مخفية»)",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--goal", default="leads", choices=["leads", "trust", "launch", "retention"])
    ap.add_argument("--audience", default="أصحاب شقق جديدة")
    ap.add_argument("--channel", default="tiktok")
    ap.add_argument("--offer", default="", help="العرض التجاري كما اعتمده المالك؛ فاضي يعني لسه محتاج تأكيد")
    a = ap.parse_args()
    print("# بريف حملة إتقان\n")
    print("- الهدف: %s" % a.goal)
    print("- النشاط: تشطيبات داخلية")
    print("- الجمهور: %s" % a.audience)
    print("- القناة: %s" % a.channel)
    print("- العرض: %s\n" % (a.offer or "لسه محتاج تأكيد من المالك — مفيش عرض افتراضي"))
    print("## هوكات مقترحة")
    for h in HOOKS:
        print("- " + h)
    print("\n## الهيكل (من غير أزمنة ثابتة — الطول حسب المعلومة)")
    print("1. هوك بصورة مشكلة حقيقية")
    print("2. السبب والخطوة الصح، بمصدر لو فيه معلومة فنية")
    print("3. دليل: صورة أو مقطع من شغلنا")
    print("4. دعوة واحدة، في الكابشن")
    print("\n## نصوص ممنوعة")
    for b in BANNED:
        print("- " + b)
    print("\n## مؤشرات تتسجل")
    print("- مشاهدات ٣ ثواني | حفظ | تعليقات أسئلة | محادثات واتساب | معاينات | إغلاق | متوسط الفاتورة")
    print("\n## قبل النشر")
    print("- مراجعة بشرية للفيديو النهائي، وفحص الهوية بـ scripts/brand_lint.py")


if __name__ == "__main__":
    main()
