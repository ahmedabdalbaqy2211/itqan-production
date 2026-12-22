# إتقان — حزمة مهارات إنتاج الفيديو

**إيه ده:** حزمة مهارة واحدة بتخلّي وكيل يشتغل على فيديو زي فريق إنتاج كامل — بحث، سكريبت، ستوري بورد، صوت،
مونتاج، رندر، فحص، نشر — بقواعد مكتوبة وبوابات بتتنفذ كسكربتات، مش نصايح.

**لمين:** لصاحب شغل حقيقي عايز الوكيل يسلّم فيلم جاهز من غير ما يخترع رقم، ومن غير ما ينشر من نفسه.
القواعد مكتوبة أصلًا لشغل تشطيبات داخلية (ITQAN)، وطريقة البناء — العقود، الحكم بين المراحل، سجل النشر،
ملف الحدود — تتنقل لأي علامة بتحتاج نفس الانضباط.

## الآلة

تسع مراحل، تسعة أدوار، وبين كل دور واللي بعده **حكم** بيقرا المخرج ويقرر: اللي بعده يبدأ ولا لأ.

```
بريف → [باحث] → RESEARCH.md
             ↓ حكم 01
       [مخرج إبداعي] → hook.md
             ↓ حكم 02
       [كاتب] → script.md + fact-check.md + claims.json
             ↓ حكم 03 (كل رقم له ادعاء ومصدر بيتحل)
       [مخطط لقطات] → storyboard.json + معاينة
             ↓ بوابة الستوري بورد + اعتماد المالك
       [منفّذ موشن] → config.json + timeline.json
             ↓ حكم 05
       [مسؤول صوت] → vo/ + audio/
             ↓ حكم 06
       [مشغّل رندر] → out/final.mp4
             ↓ حكم 07 + بوابات G0–G7 واللاودنس
       [مدقّق جودة] → quality-report.json + QA.md
             ↓ حكم 08 + اعتماد المالك للتسليم
       [مسؤول نشر] → platform-packs/ + publish-ledger.jsonl
             ↓ بعد النشر
       سطر في السجل + فحص مستحق بعده
```

**الحكم بيفشل مقفول:** مخرج ناقص، JSON مش صالح، مكان فاضي لسه، أو رقم بلا مصدر = FAIL، مش تحذير.
والدور اللي نفّذ مايقدرش يحكم على شغله.

**اعتماد المالك في مرحلتين بس:** الستوري بورد قبل الرندر، والملف النهائي قبل النشر. باقي المراحل آلية.

## الحاجات اللي بتخليها آلة

| الملف | بيحل إيه |
|---|---|
| `itqan/SKILL.md` | القواعد الحاكمة (١١)، الراوتر، البوابات |
| `itqan/schemas/stage-contracts.json` | عقود التسع مراحل: مدخلات، مخرجات، بوابة كل مرحلة |
| `itqan/scripts/judge.py` | الحكم المستقل بين المراحل — بيفشل مقفول |
| `itqan/scripts/claims_check.py` | كل رقم في السكريبت له ادعاء ومصدر بيتحل |
| `itqan/scripts/storyboard_check.py` | الستوري بورد بيتعرض ويتترفض لوحده قبل الرندر |
| `itqan/scripts/publish_ledger.py` | سجل النشر: إيه اللي طلع، فين، إمتى، وإيه اللي يتفحص بعده |
| `itqan/LIMITS.md` | القايمة الوحيدة لحدود النظام (١٤ حد) |
| `itqan/references/ai-tells-ar.md` | ١٨ علامة كلام آلي في المصري، بمثال وإصلاح |
| `itqan/references/rejections.md` | كل رفض بقى قاعدة بتاريخه واختباره |

## الأرقام (٢٣ ديسمبر ٢٠٢٦)

٩ مراحل بعقود · ٥ بوابات سكربت · ٩ عقود JSON · ١٤ حد معلن · ١٨ علامة كتابة آلية · ١٠ رفوض بقواعدها ·
٢٨١ اختبار على الحزمة الجديدة (٢٥٩ شغالة، ٢٢ بتتقفل لما أصول الهوية مش موجودة).

## التشغيل

```bash
cd itqan
bash tests/run_tests.sh                       # كل الاختبارات اللي مش محتاجة محرك رندر
python3 scripts/verify_skill.py               # الفحص الذاتي
python3 scripts/judge.py --stage 04-storyboard --project <job>
python3 scripts/storyboard_check.py <job> --require-approval
python3 scripts/publish_ledger.py verify --ledger <job>/publish-ledger.jsonl --due
python3 scripts/claims_check.py <job>
python3 scripts/ai_tells.py <job>/script.md
```

## اللي مش موجود هنا

- **مكتبة المهارات المستوردة (١٧٢ مهارة)** مش في المستودع ده: كل واحدة ليها ترخيصها، وإعادة توزيعها
  باسم إتقان مش من حقنا. الحزمة مش معتمدة عليها — بتشتغل لوحدها.
- **أصول هوية إتقان** (الشعار والخطوط) مش مرخّصة لإعادة الاستخدام، ومش متوزّعة مع الحزمة. راجع `NOTICE.md`.

### لو عندك أصول الهوية

الحزمة بتشتغل من غيرها. لما تحطها في مكانها، بوابات الهوية بتشتغل لوحدها، ولو الأصل موجود وغلط
(بصمة مختلفة أو ملف مش موجود) الفحص بيفشل — الغياب حالة معلنة، والغلط مش كذلك.

المكان اللي بيتوقّعه `verify_skill.py` جوّه `itqan/`:

| الأصل | المكان |
| --- | --- |
| الشعارات (SVG/PNG بمقاساتها) | `assets/logo/` |
| الخطوط المرخّصة للاستخدام | `assets/fonts/` |
| ملفات المورّد اللي بتتسطّب محليًا | `assets/vendor/` |

والبصمات في `assets/brand/manifest.json`. لو بصمة أصل مش مطابقة، الفحص بيقول أي أصل والفرق.

## الترخيص

MIT للكود والنصوص. أصول الهوية والاسم لكل واحدة وضعها — شوف [`NOTICE.md`](NOTICE.md).

## English

One skill package that makes an agent work like a full production team on a video: research, script,
storyboard, voice, edit, render, QA, publish — with rules that are written down and gates that are
executables, not advice.

Nine stages, nine roles, and an independent judge between every two of them that fails closed: a missing
artifact, broken JSON, an unresolved placeholder, or a number with no resolvable source is a FAIL, never a
warning. The role that produced a stage cannot judge it. The owner approves twice — the storyboard before
render, and the final file before publish — and the approval is recorded in a file with its date, what was
approved and who wrote the line.

`LIMITS.md` declares the 14 things the system never does on its own. `publish_ledger.py` writes what went
out, where and when, and what still has to be checked. `claims_check.py` refuses a script where a number
has no claim, or a claim's source does not resolve. `ai_tells.py` catches the 18 constructions that make
Egyptian Arabic copy read as machine-written.

MIT for our code and docs; brand assets and the imported skill library are excluded — see `NOTICE.md`.
