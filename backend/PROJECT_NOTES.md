# مبادرة النخبة: ملاحظات المشروع

موقع مكتبة رقمية لطلاب الشهادة السودانية (كتب، امتحانات، حلول، مذكرات).
الواجهة: HTML وCSS وJS بلا إطار. الخادم: FastAPI. القاعدة: SQLite (PostgreSQL عند النشر).

## التشغيل (Windows، نافذة cmd وليس طرفية VS Code)
cd /d E:\elite-platfrom\backend
venv\Scripts\activate
uvicorn main:app --reload
افتح http://localhost:8000 (وليس 127.0.0.1). بايثون يُشغَّل بـ python داخل venv.
لا تكتب في نافذة الخادم، وافتح غيرها للأوامر.

## الملفات
backend/
- main.py: واجهات API (دخول جوجل، ملفات، بحث، facets، pdf)
- auth.py: التحقق من جوجل والجلسات. models.py. database.py. db_schema.py
- classifier.py: تصنيف الأسماء (مادة، نوع، سنة) وتحليل نص البحث
- telegram_sync.py: سحب الملفات من القناة الخاصة (sync / discover / reclassify)
- telegram_files.py: تحميل PDF وتخزينه في cache
- import_local.py: ملفات فوق 20MB من مجلد library
- check_library.py: تقرير الجودة. manual_fixes.json وrules_extra.json: تصحيحات وكلمات إضافية
- .env: BOT_TOKEN وALLOWED_CHAT_IDS (سري، لا يُرفع إلى GitHub)
frontend/
- الصفحات: index, books, exams, solutions, summaries, admins, about, contact, welcome (الدخول), viewer, saved, search
- sw.js: خدمة العمل بدون إنترنت
- assets/: style.css, app.js (الحارس والقوائم والبحث), offline.js, viewer.js, saved.js, welcome.js, vendor/ (pdf.js)

## قرارات ثابتة
- الدخول بحساب جوجل فقط الآن، والملفات مقفلة لمن لم يسجّل.
- عرض PDF داخل الموقع بلا زر تحميل، مع زر «حفظ للعمل بدون إنترنت».
- المصدر: قناة تيليجرام خاصة والبوت مشرف فيها. تيليجرام يحتفظ بالتحديثات 24 ساعة فقط، فيُشغَّل telegram_sync.py في اليوم نفسه.
- التصنيف: الكتاب فقط إن وُجدت كلمة «كتاب»، وما لا نوع له مذكرة، والمذكرات بلا سنة، وما لا مادة له «عام».
- الألوان: #F7F6F2 و#15171A و#8C6A35 و#E5E2DB، والخط Alexandria، واتجاه RTL.
- لا بيانات وهمية، ولا روابط وهمية. صفحة التواصل فيها أربع قنوات فقط. لا زر خروج.
- أسرار البوت والجلسة والقاعدة لا تُرفع إلى GitHub (.env, elite.db, .session_secret, cache, library).

## الحالة (4 ديسمبر)
- تم: واجهة الصفحات، الدخول بجوجل وبالبريد، 473 ملفًا مصنَّفة، البحث، العارض، الحفظ بدون إنترنت، PWA، الملفات فوق 20MB.
- تم: لوحة الإدارة (admin.html و backend/admin.py): تعديل الملفات، الإخفاء والإظهار، العدّادات. المدير يحدد بـ ADMIN_EMAILS في .env (حساب جوجل).
- ملغاة: صفحة الأخبار.
- تنبيه: reclassify قد يمسح تعديلات اللوحة، فلا يُشغَّل قبل معالجة ذلك.

## المتبقي
## المتبقي
1. النشر (دومين مدفوع، PostgreSQL، https_only=True، ضبط proxy-headers لحدّ المحاولات).
2. بعد النشر: التحقق من البريد.
3. مراجعة نهائية بقائمة فحص.
4. 4. تم (6 ديسمبر): صفحة الإداريين، 45 مشرفًا من ملف assets/admins-data.js، بأسماء قابلة للضغط بلا يوزرات.
## قرار التصميم
زجاجي بنمط iOS مع حركات تفاعلية، والأزرق الغامق #1C2B4A لون ثانوي. الكود في آخر style.css. لا يُعدَّل.

## أسلوب العمل مع Claude
مستخدم مبتدئ، يعمل على Windows، يفضّل العربية وخطوة واحدة في الرسالة، وحدّ استخدامه ضيق:
ردود قصيرة وتعديلات موضعية، وملف كامل فقط للملفات الجديدة.
## النشر (5 ديسمبر) - تم
الموقع: https://elite-platfrom.onrender.com (Render مجاني) والقاعدة Neon.
متغيرات Render: DATABASE_URL, HTTPS_ONLY=true, SESSION_SECRET, BOT_TOKEN, ALLOWED_CHAT_IDS, ADMIN_EMAILS, PYTHON_VERSION.
مجلد library مرفوع للمستودع الخاص. نسخة قديمة من elite.db باقية في سجل git.
المتبقي: حد المحاولات خلف البروكسي، مزامنة تيليجرام مع Neon، التحقق من البريد، مراجعة نهائية.
## المراجعة النهائية (6 ديسمبر) - تمت
7 فحوص نجحت: الدخول، الموبايل، البحث، الحفظ بدون إنترنت، التثبيت PWA، الأسرار، لوحة الإدارة.
# اكتمل المشروع 