# ATHAR \| أثَر

### منصة الإرشاد الأكاديمي والمهني الذكية

**ATHAR** منصة ويب تجريبية تهدف إلى مساعدة الطلاب على استكشاف التخصصات
الأكاديمية والمسارات المهنية، وتنظيم خططهم الدراسية، والاستفادة من مساعد
ذكي للإرشاد الأكاديمي والتعلم.

> **حالة المشروع:** نموذج أولي قابل للتجربة ضمن هاكاثون شِراع 2026. بعض
> البيانات والخطط المعروضة تجريبية وليست خططًا جامعية رسمية معتمدة.

-   **المنصة:** https://athar-7mx5.onrender.com
-   **توثيق API:** https://athar-backend-fdsn.onrender.com/docs
-   **المستودع:** https://github.com/am3741249-dotcom/ATHAR

------------------------------------------------------------------------

## 1. المشكلة التي يعالجها المشروع

قد يواجه الطالب صعوبة في فهم متطلبات تخصصه، ومتابعة مقرراته، وتحديد
المهارات التي يحتاجها للمسار المهني الذي يطمح إليه. كما قد تكون الخطط
الدراسية بصيغة PDF ويصعب تحويلها إلى بيانات منظمة قابلة للمراجعة.

## 2. الحل

يوفر ATHAR واجهة موحدة تجمع خدمات أكاديمية ومهنية، منها: - استكشاف
التخصصات الأكاديمية والمسارات المهنية. - رفع خطة دراسية بصيغة PDF
واستخراج بيانات المقررات. - مراجعة المقررات المستخرجة ومقارنتها ببيانات
الخطة المرجعية المتاحة. - عرض حالة المقررات والساعات والبيانات المرتبطة
بها. - مساعد ATHAR AI للمحادثة والإرشاد الدراسي وتحليل فجوات المهارات
واقتراح خرائط تعلم وشرح الخطط الدراسية.

## 3. أين وكيف استُخدم الذكاء الاصطناعي؟

يتضمن المشروع وحدة خلفية مستقلة باسم **ATHAR AI**، صُممت للتكامل مع مزودي
نماذج الذكاء الاصطناعي: - **Google Gemini** عبر Gemini API. - **OpenAI**
عبر واجهة Chat Completions.

تشمل وظائف المساعد: - محادثة وإرشاد أكاديمي باللغة العربية. - نصائح
دراسية مرتبطة بالتخصص والسياق الأكاديمي المتاح. - تحليل فجوات
المهارات. - اقتراح خارطة تعلم. - شرح الخطة الدراسية.

يعتمد توفر الردود الفعلية على تفعيل الخدمة وإعداد مفتاح المزود الصحيح في
الخادم. لا تُعد الواجهة وحدها دليلًا على نجاح اتصال المزود؛ يجب التحقق من
حالة الخدمة وإجراء اختبار حي.

## 4. الخصوصية والأمان

-   تحفظ مفاتيح مزودي الذكاء الاصطناعي في متغيرات بيئة الخادم الخلفي
    فقط، ولا توضع في متغيرات الواجهة الأمامية أو في Git.
-   صُممت معالجة السياق الشخصي بحيث تتطلب موافقة صريحة من الطالب قبل
    استخدام بياناته الشخصية.
-   لا يُفترض إرسال ملفات PDF الخام إلى مزود الذكاء الاصطناعي.
-   تتضمن واجهات المساعد ضوابط للمصادقة والصلاحيات وحدود الاستخدام.
-   يجب استخدام بيانات تجريبية غير حساسة عند العرض والاختبار، خصوصًا عند
    استخدام خطط المزود المجانية.

## 5. التقنيات المستخدمة

**Backend** - Python 3.12 - FastAPI - SQLAlchemy - Pydantic -
PostgreSQL - HTTPX للتواصل مع واجهات مزودي الذكاء الاصطناعي

**Frontend** - React - TypeScript - Vite - Tailwind CSS

**التشغيل والاستضافة** - Render لاستضافة خدمات الويب. - Neon PostgreSQL
لاستضافة قاعدة البيانات.

> تعكس هذه القائمة التقنيات المعروفة في نسخة المشروع الحالية؛ راجع ملفات
> الاعتماد والإعدادات في المستودع عند تحديث الإصدارات.

## 6. تشغيل المشروع محليًا

### المتطلبات

-   Python 3.12
-   Node.js و npm
-   PostgreSQL أو قاعدة بيانات متوافقة مع إعدادات المشروع

### Backend

من مجلد المشروع:

``` powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3.12 -m pip install -r requirements.txt
```

أنشئ ملف `.env` محليًا بالاستناد إلى `backend/.env.example`، ثم أدخل
إعدادات قاعدة البيانات ومفتاحًا سريًا محليًا. لا ترفع ملف `.env` إلى Git.

شغّل ترحيلات قاعدة البيانات وفق إعدادات المشروع، ثم شغّل الخادم:

``` powershell
py -3.12 -m uvicorn app.main:app --reload
```

توثيق API المحلي يكون عادةً على:

``` text
http://127.0.0.1:8000/docs
```

### Frontend

في نافذة طرفية أخرى:

``` powershell
cd frontend
npm install
npm run dev
```

إذا احتاجت الواجهة إلى عنوان API مختلف، اضبط متغير الواجهة المخصص لذلك
وفق إعدادات Vite الموجودة في المشروع، ولا تضع أي مفتاح API سري في
متغيرات `VITE_*`.

> ملاحظة: أسماء ملفات الاعتماد وأوامر الترحيل قد تختلف باختلاف نسخة
> المستودع. اتبع ملفات المشروع الفعلية وملف `docs/render-deployment.md`
> عند إعداد بيئة التشغيل.

## 7. إعداد ATHAR AI

تُضبط متغيرات الذكاء الاصطناعي في الخادم الخلفي فقط:

``` env
ATHAR_AI_ENABLED=false
ATHAR_AI_PROVIDER=gemini
ATHAR_AI_MODEL=gemini-3.5-flash-lite
# GEMINI_API_KEY=ضع_المفتاح_محليًا_ولا_تشاركه
# OPENAI_API_KEY=ضع_المفتاح_محليًا_ولا_تشاركه
```

للتفعيل، غيّر `ATHAR_AI_ENABLED` إلى `true` وأضف مفتاح المزود المختار في
بيئة الخادم. لا تضع المفاتيح الحقيقية في هذا الملف أو في GitHub.

## 8. الاختبارات

شغّل اختبارات Backend من مجلد `backend`:

``` powershell
py -3.12 -m pytest -v
```

وشغّل اختبارات وبناء Frontend من مجلد `frontend`:

``` powershell
npm.cmd test
npm.cmd run build
```

نتائج الاختبارات تتغير مع كل تعديل؛ لذلك يجب إعادة تشغيلها على النسخة
المراد تسليمها وعدم اعتبار نتائج سابقة ضمانًا للنسخة الحالية.

## 9. بيانات العرض التجريبية

قد تتضمن النسخة بيانات أكاديمية تجريبية لاختبار استخراج المقررات وعرض
وظائف المنصة. هذه البيانات ليست بديلًا عن الخطط الرسمية الصادرة عن
الجامعات، ويجب توضيح ذلك أثناء العرض.

## 10. حدود النموذج الأولي

-   دقة استخراج PDF تعتمد على وضوح الملف وتنسيقه.
-   المقارنة الأكاديمية تعتمد على توفر خطة مرجعية مناسبة وموثوقة.
-   جودة إرشادات الذكاء الاصطناعي تعتمد على المزود وإعداداته والسياق
    المتاح.
-   يجب مراجعة مخرجات المساعد والبيانات المستخرجة بشريًا قبل اعتمادها
    أكاديميًا.

## 11. المساهمة والتواصل

هذا المستودع هو مستودع مشروع ATHAR المشارك في هاكاثون شِراع 2026. تُوثّق
مساهمات أعضاء الفريق وأدوارهم في ملف وصف المشروع المرفق بالتسليم.

------------------------------------------------------------------------

# ATHAR \| Smart Academic & Career Guidance Platform

ATHAR is a prototype web platform designed to help students explore
academic majors and career paths, organize study plans, review courses
extracted from PDF files, and access an AI-powered academic guidance
assistant.

**Live platform:** https://athar-7mx5.onrender.com\
**API documentation:** https://athar-backend-fdsn.onrender.com/docs

The prototype includes academic catalog browsing, PDF study-plan
extraction and review, reference-plan comparison where data is
available, and ATHAR AI capabilities for study advice, skill-gap
analysis, learning roadmaps, and study-plan explanations.

The AI module is designed to connect to Google Gemini or OpenAI through
backend-only API credentials. Live AI responses require a valid provider
key and enabled server configuration. Never commit API keys, passwords,
private student data, or `.env` files.

See the Arabic sections above for architecture, setup, testing, privacy
notes, and prototype limitations. Demo academic data is illustrative and
must not be represented as an officially approved university curriculum.
