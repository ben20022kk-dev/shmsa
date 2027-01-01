# shmsa

يسحب منشورات قناة `@aljnoubvoice` ويرسل طلب مشاهدة لكل رابط جديد عبر الحسابات الثلاثة بالتوازي عبر GitHub Actions وPlaywright. يتولى Supabase تشغيل الـworkflow دوريًا.

## الإعداد
أضف أسرار الحسابات الثلاثة من Settings > Secrets and variables > Actions:
- الحساب 1: `SITE_USERNAME_1` و`SITE_PASSWORD_1`
- الحساب 2: `SITE_USERNAME_2` و`SITE_PASSWORD_2`
- الحساب 3: `SITE_USERNAME_3` و`SITE_PASSWORD_3`

التشغيل الرئيسي يتم دوريًا من Supabase فقط عبر `workflow_dispatch`؛ لا توجد جدولة `cron` داخل GitHub Actions. إعادة محاولة رابط محدد متاحة من Actions > shmsa - Manual Link Retry > Run workflow، ولا تدخل ضمن التشغيل المجدول.

## آلية التشغيل
- يستدعي Supabase workflow الرئيسي في GitHub Actions كل 30 دقيقة.
- القناة الحالية `@aljnoubvoice` (كانت `@shmsannews`)؛ يبدأ الجمع من المنشور الأول (`START_AFTER_POST_ID = 0`)، فتُعالج كل المنشورات الظاهرة حاليًا في أول تشغيل، ثم الجديدة فقط بعد ذلك.
- يعالج كل تشغيل أحدث 5 روابط جديدة فقط (`MAX_LINKS_PER_RUN = 5`)، مرتبة من أحدث رقم منشور إلى أقدم رقم في الدفعة. أي روابط إضافية تبقى غير مُعالجة ويلتقطها التشغيل التالي دون فقدان.
- إذا لم تظهر روابط جديدة، ينتهي التشغيل دون إرسال طلبات مشاهدة ودون إعادة معالجة روابط سابقة.
- لكل رابط جديد محاولة واحدة لكل حساب؛ ولا يعاد الرابط تلقائيًا إذا فشلت المحاولة. التشغيل التالي يلتقط المنشورات الأحدث فقط.
- تُحفظ الروابط التي اكتُشفت سابقًا في `state/processed_links.txt`، وتُحفظ روابط دفعة التشغيل في `state/telegram_links.txt` أثناء العمل.
- يستخدم كل تشغيل الحسابات الثلاثة معًا بالتوازي: لكل رابط تُفتح ثلاث جلسات متصفح في وقت واحد (حساب لكل جلسة)، وبعد اكتمال الرابط ينتقل للرابط التالي — أي 3 طلبات لكل رابط. لا تُحفظ بيانات الدخول في ملفات الحالة.
- يتطلب الاستدعاء المجدول أن يكون سر GitHub ذو صلاحية تشغيل workflow محفوظًا في Supabase Vault باسم `github_actions_token`.

## جدولة Supabase (مفعّلة)
- مشروع Supabase: `unjgxlzybkvxlazraajt` (`db.unjgxlzybkvxlazraajt.supabase.co`)
- وظيفة `pg_cron`: `shmsa-every-30-min` (jobid 59) — الجدول `*/30 * * * *`، نشطة.
- تنفذ `net.http_post` إلى `POST /repos/ben20022kk-dev/shmsa/actions/workflows/run.yml/dispatches` ببيانات `{"ref":"main"}`، وتقرأ التوكن من Vault باسم `github_actions_token`.
- تعريف الوظيفة محفوظ في `supabase/migrations/20270101130000_shmsa_every_30_minutes.sql` لإعادة التطبيق.
- لإضافة التوكن: Supabase Dashboard > Project Settings > Vault > New secret باسم `github_actions_token` بقيمة Personal Access Token بصلاحية Actions. التوكن المؤقت للجلسة الحالية لا يصلح للجدولة الدائمة.

## تصفير الحالة
لا تُحذف ملفات الحالة إلا عند الرغبة في إعادة اكتشاف الروابط عمدًا. إبقاء `processed_links.txt` يمنع تكرار معالجة المنشورات.
