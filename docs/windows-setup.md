# ATHAR (أثَر) — بيئة التشغيل والاختبار على Windows

## المتطلبات المثبتة والمُتحقق منها
- Python 3.12 (`C:\Users\ali-m\AppData\Local\Programs\Python\Python312\python.exe`)
- Node.js & `npm.cmd`

## 1. إعداد وتشغيل الواجهة الخلفية (Backend)

```powershell
cd backend
C:\Users\ali-m\AppData\Local\Programs\Python\Python312\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
```

### إنشاء حساب مدير (Admin) عبر CLI الآمن (بدون كلمة مرور ثابتة)
```powershell
.\.venv\Scripts\python.exe -m app.cli create-admin --email admin@athar.app --name "مدير المنصة"
```
سيطلب منك الأمر إدخال كلمة المرور بشكل تفاعلي آمن (أو تمريرها عبر متغير البيئة `ATHAR_ADMIN_PASSWORD` في الاختبارات الآلية فقط).

### بذر البيانات التجريبية المعلّمة بوضوح لتخصص تقنية المعلومات (اختياري للعرض التجريبي)
```powershell
.\.venv\Scripts\python.exe -m app.cli seed-demo
```
> تنبيه: جميع البيانات المبذورة عبر `seed-demo` موسومة بوضوح كـ `[بيانات تجريبية غير رسمية للعرض التجريبي فقط]` ولا تمثل خطة جامعة حقيقية.

### تشغيل الخادم الخلفي
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

## 2. إعداد وتشغيل الواجهة الأمامية (Frontend)

> ملاحظة Windows: استخدم `npm.cmd` بدل `npm` في PowerShell إذا كانت سياسة تنفيذ السكربتات مقيدة.

```powershell
cd frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

## 3. تشغيل الاختبارات

### اختبارات Backend
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### اختبارات وبناء Frontend
```powershell
cd frontend
npm.cmd test
npm.cmd run build
```
