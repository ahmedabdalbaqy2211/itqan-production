---
name: itqan
description: "نظام إتقان الكامل للتشطيبات الداخلية: هوية بصرية وقواعد محتوى وبوابات قبول، مع خط إنتاج فيديو وواجهات وشيتات ومشاهد ثلاثية الأبعاد وأدوار فريق. استخدمها في أي شغل يخص إتقان: صفحة أو كاروسيل أو هوية، كتابة محتوى أو حملة، إنتاج حلقة فيديو، عرض سعر أو حصر، مشهد عرض للعميل، مراجعة تصميم، أو بحث سوق."
license: "Proprietary. الترخيص والاستشهادات في SOURCES.md"
compatibility: "Python 3.9+ لسكربتات الفحص. ffmpeg وffprobe لبوابات الفيديو. Node.js ومدير حزم لمسار الرندر. openpyxl لبناء ملفات Excel."
metadata:
  version: "9.0.0"
  updated: "2026-12-23"
  owner: "ITQAN"
---

# إتقان

مهارة واحدة تحمل كل ما يخص إتقان: الهوية، المحتوى، التصميم، الفيديو، الشيتات، المراجعة، والنشر.

## اقرأ بهذا الترتيب

1. هذا الملف: القواعد الحاكمة والراوتر.
2. `references/golden-ratio.md` قبل أي تصميم أو فيديو.
3. `references/brand.md` قبل أي عمل بصري.
4. `references/content-rules.md` قبل أي نص يشوفه العميل أو يُنشر.
5. المرجع المتخصص من جدول الراوتر.

## القواعد الحاكمة

| # | القاعدة | البوابة اللي بتفرضها | الاختبار |
|---|---|---|---|
| ١ | **النسبة الذهبية ١.٦١٨ في كل حاجة** — أهم قاعدة | `golden_check.py` + `config.layout` | `test_rule_1_golden_ratio` |
| ٢ | **الشعار ذهبي على عاجي**، والكحلي خلفية عند الضرورة فقط | `preflight.py` + `build_scene.py` + `brand_lint.py` | `test_rule_2_logo_ink` |
| ٣ | **الصوت ٢٤٥ كيلوبت/ثانية على الأقل** (القالب بيصدّر ٣٢٠) | `run.sh` + `gates.py` (audio bitrate) | `test_rule_3_audio_bitrate` |
| ٤ | **ممنوع تقليل جودة الصوت أو الفيديو لأي سبب، وبالأخص الحجم — ممنوع باتًا** | `run.sh` (بلا نسخة أخف) + `gates.py` | `test_rule_4_no_quality_reduction` |
| ٥ | **النبرة تطلع وتنزل طبيعي، وممنوع قفزة مفاجئة** — البوابة تقيس سرعة التغيّر مش المدى | `tone_check.py` (delta بين المقاطع) | `test_rule_5_tone_no_jumps` |
| ٦ | **مفيش نسخة تتبعت قبل ما تتصلح بالكامل** | `studio/run.sh` بيرفض التسليم بلا `quality-report.json` | `test_rule_6_nothing_sent_unfixed` |
| ٧ | **ممنوع مدينة أو رقم تليفون في التصميم؛ اللينك في الكابشن بس** | `brand_lint.py` | `test_rule_7_no_city_or_phone` |

| ٨ | **التعليق نضيف لوحده؛ الموسيقى والمؤثرات مرحلة ميكس منفصلة** — ممنوع موسيقى أو نويز في ملف التعليق | `preflight.py` (مجلد vo/ نضيف) + `mix.py` | `test_rule_8_clean_voice` |
| ٩ | **الفيلم مش تقطيع ساكت**: مؤثر عند كل انتقال، موسيقى واطية بـducking، وcross-fade بين اللقطات | `preflight.py` (sfx.json) + `mix.py` + `Film.tsx` | `test_rule_9_sound_design` |
| ١٠ | **فيسبوك وإنستجرام بوست واحد** من Meta Business Suite؛ يوتيوب وتيك توك لوحدهم | `references/publishing-gates.md` | `test_rule_10_single_meta_post` |
| ١١ | **الصوت مصدره إتقان**: أي نموذج أو منصة تانية بتشتغل بالمهارة ممنوعة تعمل الصوت أو الرندر — شغلها يقف عند البحث والهوك والسكريبت والستوري بورد | `references/video-pipeline.md` (قسم مصدر الصوت) | `test_rule_11_voice_source_is_itqan` |

**قاعدة المهارة نفسها**: أي حاجة مش متكررة على الأفلام كلها مش قاعدة. القواعد دي إحدى عشرة بس،
وكل واحدة نابعة من تصحيح متكرر أو من كلام المالك المباشر.

### ١١ — مصدر الصوت: إتقان فقط (قاعدة حاكمة)

الصوت في أي شغل إتقان مصدره إتقان، مش أي نموذج أو منصة تانية بتشتغل بالمهارة:

- الصوت بيتعمل عندنا بـTTS إتقان بالصوت المعتمد **Algieba بنبرة ١٠٠–١٣٠ هرتز**؛ أي صوت أو نبرة برة المدى = وقف.
- **الحد الأدنى ٢٤٥ كيلوبت/ثانية** (القالب بيصدّر ٣٢٠)، ومفيش تقليل جودة عشان الحجم — لا فيديو ولا صوت.
- التعليق يتسلّم نضيف لوحده (`vo/voiceover.wav` كلام بس)، والموسيقى والمؤثرات ميكس منفصل في `scripts/video/mix.py` بـducking.
- النموذج أو المنصة التانية تسلّم ملفات نصية وتصميمية بس: البحث، الهوك، السكريبت، `shot-plan.json`، الستوري بورد، سجل الأصول — وتسيب الصوت والرندر لإتقان. ممنوع تعمل صوت أو رندر بنفسها.

## الحكم بين المراحل — تسع مراحل، تسعة أدوار، وبوابة بين كل مرحلة واللي بعدها

البوابات المقاسة (`gates.py`) بتقيس الملف بعد ما يتعمل. الحكم بيقيس **التسليم نفسه** قبل ما الدور اللي
بعده يصرف وقت وفلوس. التسع مراحل في `references/video-pipeline.md` بقت عقودًا: لكل مرحلة دور، مدخلات،
مخرج بنوع معلوم، وبوابة.

| # | المرحلة | الدور | المخرج | البوابة |
|---|---|---|---|---|
| ١ | بحث | الباحث | `RESEARCH.md` | `judge.py --stage 01-research` |
| ٢ | هوك | المخرج الإبداعي | `hook.md` | `judge.py --stage 02-hook` |
| ٣ | سكريبت | الكاتب | `script.md` + `fact-check.md` | `judge.py --stage 03-script` |
| ٤ | ستوري بورد | مخطط اللقطات | `storyboard.json` | `storyboard_check.py --require-approval` |
| ٥ | حركة | منفّذ الموشن | `remotion/config.json` + `timeline.json` | `judge.py --stage 05-motion` |
| ٦ | صوت | مسؤول الصوت | `vo/` + `audio/` | `judge.py --stage 06-audio` |
| ٧ | رندر | مشغّل الرندر | `out/final.mp4` | `judge.py --stage 07-render` |
| ٨ | فحص | مدقّق الجودة | `quality-report.json` + `QA.md` | `judge.py --stage 08-qa` |
| ٩ | نشر | مسؤول النشر | `platform-packs/` + `publish-ledger.jsonl` | `judge.py --stage 09-publish` |

- **الحكم بيفشل مقفول.** مخرج ناقص، JSON مش صالح، أو مكان فاضي لسه = FAIL، مش تحذير.
- **اعتماد المالك في مرحلتين بس:** الستوري بورد قبل الرندر، والملف النهائي قبل النشر. باقي المراحل آلية.
- **قاعدة الفصل مطبقة في الكود:** الدور اللي نفّذ مايقدرش يحكم على نفسه (`--actor`).
- **الستوري بورد بيتعرض ويتترفض لوحده قبل الرندر.** مفيش رندر قبل اعتماد المالك للستوري بورد.
- **بعد النشر سطر في السجل:** إيه اللي طلع، فين، إمتى، بأي اعتماد، وإيه اللي يتفحص بعده.
- العقود الماكينة في `schemas/stage-contracts.json`، والشرح في `references/stage-contracts.md`.

### الحدود — إيه اللي مابيتعملش لوحده

`LIMITS.md` هو القايمة الوحيدة لحدود النظام (١٤ حد)، والنسخة الماكينة في `schemas/limits.json`.
الحكم بيقراها قبل ما يحكم: أي حد «بأمر مالك» بيلمس المرحلة ومفيش اعتماد مسجل = FAIL.

### نص عربي مش مكتوب بآلة

`references/ai-tells-ar.md` فيه ١٨ علامة بتخلي النص يبان آلي في المصري، كل واحدة بمثال وإصلاح.
الفحص: `python3 scripts/ai_tells.py PROJECT/script.md` — بيرجع كود ١ لو لقى حاجة.

### ممارسات (مش قواعد حاكمة)

دي ممارسات جودة في المراجع، ومش بنسميها قواعد ولا بنفرضها كبوابة قبول:
الطول حسب المعلومة (`test_practice_length_follows_information`) · النبرة ١٠٠–١٣٠ هرتز
(`test_practice_voice_profile`) · ممنوع الترجمة الحرفية (`test_practice_no_invented_words`) ·
النشر ٥ مساءً (`test_practice_publishing_time`) · الأوكتاجون بينبض مع الكلام
(`test_practice_octagon_pulse`) · كل لقطة تعرض الموضوع (`test_practice_subject_in_every_shot`) ·
اللوحة تاخد الفريم كله (`test_practice_full_frame_plate`) · الكابشن جملة كاملة
(`test_practice_caption_is_a_sentence`).

## الراوتر

| الشغل المطلوب | المرجع | السكربت |
|---|---|---|
| النسبة الذهبية وأرقام التخطيط | `references/golden-ratio.md` | `scripts/video/golden_check.py` |
| هوية، ألوان، شعار، خط، صور | `references/brand.md` | `scripts/brand_lint.py` |
| مصادر الأرشيف والقواعد (نوشن) | `references/notion-sources.md` | — |
| نقد تصميم وبوابات قبول | `references/design-review.md` | `scripts/brand_lint.py` |
| واجهة أو صفحة أو كاروسيل (RTL) | `references/ui-ux.md` | `scripts/brand_lint.py` |
| نص تسويقي أو حملة | `references/marketing.md` | `scripts/marketing/campaign_brief.py` |
| حلقة فيديو من الفكرة للتسليم | `references/video-pipeline.md` | `scripts/video/run.sh` |
| تجهيز مجلد شغل جديد | `references/video-pipeline.md` | `scripts/scaffold_job.py` |
| حوكمة المشروع والموافقات | `references/studio-system.md` | `scripts/studio/preflight.py` |
| النشر والجدولة ودروس المنصات | `references/publishing-gates.md` + `references/platform-lessons.md` | — |
| سير العمل خطوة بخطوة | `references/production-playbook.md` | — |
| مين يعمل إيه | `references/team-roles.md` | — |
| عرض سعر أو حصر أو مصروفات | `references/spreadsheet.md` | `scripts/xlsx/build_xlsx.py` |
| مشهد ثلاثي الأبعاد | `references/three-scene.md` | `scripts/three/build_scene.py` |
| بحث سوق ومنافسين | `references/research.md` | `scripts/research/yt_meta.py` |
| إيه اللي شغال فعلاً | `references/integration-router.md` | — |
| الحكم بين المراحل والعقود | `references/stage-contracts.md` | `scripts/judge.py` |
| ستوري بورد قبل الرندر | `references/stage-contracts.md` | `scripts/storyboard_check.py` |
| سجل النشر بعد النشر | `references/publishing-gates.md` | `scripts/publish_ledger.py` |
| مراجعة النص من علامات الآلة | `references/ai-tells-ar.md` | `scripts/ai_tells.py` |
| فحص الادعاءات ومصادرها | `references/stage-contracts.md` | `scripts/claims_check.py` |
| الرفض اللي بقى قاعدة | `references/rejections.md` | `scripts/rejection_check.py` |
| المتطلبات التقنية | `references/dependencies.md` | — |

## بوابات التسليم

```bash
python3 scripts/verify_skill.py
python3 scripts/brand_lint.py --scan <المخرجات> --surface public
python3 scripts/brand_lint.py --contrast          # أداة قياس، مش بوابة
```

- مخرجات بصرية: بص على الصور بنفسك على ٣ مقاسات، واتأكد إن اللوحة واخدة الفريم كله.
- مخرجات فيديو: `bash scripts/video/run.sh <job>` لازم يعدي G0–G7 + الصوت + اللوجو + البالتة.
- مخرجات شيت: الملف يتفتح ويتقرأ، وكل صف بعدد أعمدة مطابق، والقيم المحسوبة مقارنة.
- أي بوابة فشلت = التسليم متوقف، مش «ملاحظة».

## قرارات مفتوحة (محتاجة كلمة المالك)

قاعدة الشعار محسومة (قرار المالك، ٢٢ ديسمبر ٢٠٢٦): **ذهبي على عاجي هو الأساس**، والكحلي خلفية عند
الضرورة، ومفيش أصل ناقص — التفاصيل في `references/brand.md`.

1. **الستوك**: ممنوع افتراضياً. لو المالك عايز يسمح بالمرخّص، القرار يتكتب في `DECISIONS.md` بتاريخه.
2. **الخط العربي**: Kufi Bold أساسي وSans Bold احتياطي، حسب صفحة الهوية.
3. **الدعوة لاتخاذ إجراء**: في الكابشن بس، ممنوعة على الفيديو والأوترو.

## خريطة الحزمة

```
SKILL.md                 هذا الملف
references/              مرجع لكل مجال، يُقرأ عند الحاجة فقط
scripts/                 brand_lint, verify_skill, scaffold_job, video/, studio/, xlsx/, three/, marketing/, research/
assets/brand-tokens.json الألوان والكلمات الممنوعة والصوت المعتمد
assets/brand/manifest.json الأصول المعتمدة ببصماتها ولون حبرها
assets/logo/             الشعارات المعتمدة
assets/fonts/            الخطوط
assets/vendor/           مكتبة المشهد ثلاثي الأبعاد بترخيصها
templates/               قوالب الرندر والمشهد
schemas/                 عقود ملفات المشروع (JSON Schema) + أمثلة + stage-contracts.json + limits.json
tests/                   اختبارات القواعد والبوابات والعقود
LIMITS.md                القايمة الوحيدة لحدود النظام (١٤ حد)
MIGRATION.md             سجل الدمج و٥٧ مشكلة + ٦٢ مشكلة المراجعة، كل بند واختباره
SOURCES.md               المصادر والتراخيص
```

