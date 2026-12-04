# دليل نشر منصة ATHAR على Render (PostgreSQL + Backend + Frontend)

يوضح هذا الدليل الإعدادات المطلوبة لنشر منصة **ATHAR** بصورة مستقرة ودائمة على Render، مع توضيح متطلبات قاعدة البيانات، الكوكيز عبر النطاقات، وتخزين ملفات PDF.

---

## 1. قاعدة البيانات: Render PostgreSQL

1. أنشئ خدمة **PostgreSQL** جديدة على Render.
2. انسخ رابط الاتصال الداخلي **Internal Database URL** (يستخدم لنفس منطقة Render بدون رسوم إضافية) أو **External Database URL** (يتضمن عادةً `?sslmode=require`).
3. يقرأ التطبيق متغير `ATHAR_DATABASE_URL` أو يعود تلقائيًا إلى `DATABASE_URL` عند غياب `ATHAR_DATABASE_URL`، ويحوّل الروابط بصيغة `postgres://` و`postgresql://` تلقائيًا إلى `postgresql+asyncpg://` مع الحفاظ على رموز كلمات المرور المشفّرة (`%`) ومعالجة `sslmode` لـ `asyncpg`.

---

## 2. خدمة Backend (Render Web Service)

- **Root Directory:** `backend`
- **Build Command:**
  ```bash
  pip install -r requirements.txt
  ```
- **Start Command:**
  ```bash
  alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```

### متغيرات البيئة المطلوبة لـ Backend

| المتغير | القيمة الموصى بها في Render | الملاحظة |
| --- | --- | --- |
| `ATHAR_ENV` | `production` | يفعّل `ATHAR_COOKIE_SECURE=true` افتراضيًا |
| `ATHAR_SECRET_KEY` | مفتاح عشوائي طويل وآمن (64+ حرف) | يُنشأ من Render Generate Value ولا يُنشر في Git |
| `ATHAR_DATABASE_URL` أو `DATABASE_URL` | رابط PostgreSQL من Render | يُفضّل Internal URL؛ أو External URL مع `?sslmode=require` |
| `ATHAR_DATABASE_SSL` | *(اختياري)* `true` | يُستخدم إذا لم يحتوِ رابط PostgreSQL على `sslmode` وتطلب الاتصال SSL |
| `ATHAR_ALLOWED_ORIGINS` | `https://<frontend-service>.onrender.com` | يدعم صيغة JSON أو قائمة مفصولة بفواصل؛ تُزال `/` الختامية تلقائيًا |
| `ATHAR_COOKIE_SECURE` | `true` | إلزامي مع HTTPS ومع `SameSite=none` |
| `ATHAR_COOKIE_SAMESITE` | `none` | مطلوب عندما يكون Frontend وBackend على نطاقين مختلفين (`*.onrender.com`) حتى تعمل كوكيز `refresh` و`csrf` |
| `ATHAR_STORAGE_LOCAL_DIR` | `/var/data/athar_uploads` | مسار Persistent Disk (راجع القسم 4 أدناه) |
| `ATHAR_AI_ENABLED` | `true` | لتفعيل مساعد أثَر الذكي عبر الخادم الخلفي فقط |
| `ATHAR_AI_PROVIDER` | `gemini` أو `openai` | يحدد مزود النموذج اللغوي |
| `ATHAR_AI_MODEL` | `gemini-3.5-flash-lite` أو `gpt-4o-mini` | اسم النموذج المدعوم لدى المزود المختار |
| `GEMINI_API_KEY` أو `OPENAI_API_KEY` | مفتاح سري على الخادم فقط | يُضاف مفتاح المزود المختار فقط في Render Environment (لا يُضاف في Frontend/Vite أبدًا) |

### بذر البيانات المرجعية وإنشاء حساب المدير (Admin)
بعد أول تشغيل وتنفيذ `alembic upgrade head`، يمكن من Render Shell داخل مجلد `backend`:
```bash
python -m app.cli create-admin --email admin@example.com --name "مدير المنصة"
# اختياري للعرض التجريبي فقط:
python -m app.cli seed-demo
```

---

## 3. خدمة Frontend (Render Static Site)

- **Root Directory:** `frontend`
- **Build Command:** `npm install && npm run build`
- **Publish Directory:** `dist`

### متغيرات البيئة المطلوبة لـ Frontend
- `VITE_API_BASE_URL=https://<backend-service>.onrender.com`
- ملاحظة: متغيرات `VITE_*` تُدمج وقت البناء، لذا يجب تنفيذ **Clear build cache & deploy** عند إضافتها أو تعديلها.

### قواعد Redirects / Rewrites في Render Static Site
1. لدعم التوجيه الأمامي المباشر (مثل تحديث صفحة `/login` أو `/career-paths`):
   - Source: `/*`
   - Destination: `/index.html`
   - Action: `Rewrite`
2. **خيار بديل لتوحيد النطاق (Same-Origin):**
   - يمكن إضافة Rewrite على Static Site: `Source: /api/*` → `Destination: https://<backend-service>.onrender.com/api/*` (قبل قاعدة `/*` إن أمكن) وترك `VITE_API_BASE_URL` فارغًا؛ في هذه الحالة تعمل الكوكيز كـ Same-Origin حتى مع `ATHAR_COOKIE_SAMESITE=lax`.

---

## 4. تخزين ملفات PDF المرفوعة وديمومتها

- يعتمد التطبيق حاليًا على [LocalDiskStorageAdapter](file:///C:/Users/ali-m/Documents/GitHub/ATHAR/backend/app/adapters/storage_local.py) الذي يحفظ ملفات PDF المرفوعة على القرص المحلي في المسار المحدد عبر `ATHAR_STORAGE_LOCAL_DIR`.
- **ماذا يُحفظ في PostgreSQL مقابل القرص:**
  - **يُحفظ بصورة دائمة في PostgreSQL:** حسابات الطلاب والمدراء، الملفات الشخصية، جلسات التحديث، الخطط المستخرجة ومقرراتها (`uploaded_plans`, `extracted_courses`)، تقارير التحليل والتوصيات (`analysis_reports` وما يتبعها)، والأدلة العملية.
  - **يُحفظ على القرص المحلي:** ملفات الـ PDF الخام نفسها (`plans/<student_id>/<plan_id>.pdf`).
- **أثر النشر بدون Persistent Disk على Render:**
  - نظام الملفات الافتراضي في Render Web Service **مؤقت (Ephemeral)**؛ عند إعادة تشغيل الخدمة أو إعادة نشرها تُحذف ملفات PDF الخام من القرص (بينما تبقى المقررات المستخرجة والتقارير محفوظة في PostgreSQL إذا اكتمل الاستخراج).
- **الحل الموصى به للإنتاج:**
  1. ربط **Render Persistent Disk** بخدمة Backend (مثلاً نقطة التثبيت Mount Path: `/var/data`) وضبط:
     ```dotenv
     ATHAR_STORAGE_LOCAL_DIR=/var/data/athar_uploads
     ```
  2. *(بديل مستقبلي عند التوسع لعدة خوادم)*: استبدال `LocalDiskStorageAdapter` بمحول Object Storage (مثل S3 أو Cloudflare R2) عبر واجهة `ports/storage.py`.
- **ملاحظة حول المهام الخلفية:** يستخدم `DBTaskQueueAdapter` مهام `asyncio.create_task` داخل نفس العملية؛ إذا أُعيد تشغيل الخادم أثناء رفع ملف بوضع غير متزامن (`sync_extract=false`) قبل انتهاء الاستخراج، سيبقى سجل الخطة في قاعدة البيانات ويمكن إعادة رفعه أو استخدام `sync_extract=true`.

---

## 5. اختبار التوافق مع PostgreSQL فعلي قبل/بعد النشر

يتضمن المستودع اختبار تكامل اختياريًا ([test_postgres_live.py](file:///C:/Users/ali-m/Documents/GitHub/ATHAR/backend/tests/integration/test_postgres_live.py)) لا يعمل إلا عند تزويد رابط قاعدة PostgreSQL فعلية (مع تثبيت `asyncpg`):

```powershell
$env:ATHAR_TEST_POSTGRES_URL = "postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require"
pytest tests/integration/test_postgres_live.py -v
```
> تحذير: شغّل هذا الاختبار على قاعدة بيانات اختبارية مخصصة، لأنه ينفّذ `alembic upgrade head` ويكتب سجلات اختبارية.
