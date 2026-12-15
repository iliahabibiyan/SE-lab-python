# گزارش جلسه ۱۰ — S1

## ۱. بخش‌های بحرانی

جزئیات: [docs/concurrency.md](../concurrency.md) · تصمیم: [ADR-0002](../adr/0002-concurrency-account-cap-and-national-code.md)

| بخش بحرانی | قاعده | تست | اجرای قرمز | اجرای سبز | سازوکار |
|---|---|---|---|---|---|
| ۱. سقف پنج حساب فعال | ACC-BR-03 | `test_ten_parallel_requests_open_only_one_more_account` (+ فعال‌سازی هم‌زمان) | [اجرا](https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49244045785) | [اجرا، ۲۰ تکرار](https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49240028559) | `SELECT ... FOR UPDATE` روی ردیف مالک |
| ۲. کد ملی یکتا | ACC-FR-01 | `test_ten_parallel_registrations_with_one_national_code_create_one_user` | [اجرا](https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49242140074) | [اجرا، ۲۰ تکرار](https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49240028559) | `UNIQUE` و `23505` ← `409` |

قرمز را با برداشتن قفل و قید `UNIQUE` روی شاخه‌ی موقت گرفتیم. دو اشکال کد هم رفع شد و برایشان تست نوشته شد: سقف همه‌ی حساب‌ها را می‌شمرد (باید فقط فعال‌ها)، و فعال‌سازی دوباره‌ی حساب سقف را چک نمی‌کرد.

## ۲. دو نمونه از سرویس

دستور: `bash fire.sh -n 20 -p 8081,9081 -u <endpoint> -d <body> -H <header>`

| بخش | درخواست | پاسخ‌ها | پرس‌وجو | نتیجه | درست؟ |
|---|---|---|---|---|---|
| ۱ | ۲۰ (۱۰ به هر نمونه) | ۱ × 201، ۱۹ × 409 | `SELECT count(*) ... status='ACTIVE'` | ۵ | بله |
| ۲ | ۲۰ (۱۰ به هر نمونه) | ۱ × 201، ۱۹ × 409 | `SELECT count(*) FROM users WHERE national_code=...` | ۱ | بله |

## ۳. خطاهایی که دیدید

در این اجراها هیچ ۵۰۰ یا Deadlock ندیدیم.

## ۴. Idempotency-Key هم‌زمان

- Endpoint: `POST /api/v1/users` (و `/api/v1/accounts`)
- تست: `tests/postgres/test_postgres_idempotency.py`
- نتیجه: ۲۰ درخواست با یک کلید (۱۰ به هر نمونه): همه 201 با یک `id`؛ یک ردیف.
- خطی که اثر دوم را می‌گیرد: `find_saved_answer` (`app/idempotency.py`) و کلید اصلی `(scope, idempotency_key)`.

## ۵. فرانت‌اند

فرم‌های «Open an account» و «Create an account» کلید را موقع باز شدن فرم می‌سازند، دکمه تا پاسخ غیرفعال است، `409` با متن «A user can have at most 5 active accounts» نشان داده می‌شود و ۵xx «نتیجه هنوز معلوم نیست» است (تست‌ها: `OpenAccountForm.test.tsx`).

| آزمون | فرم | چه دیدید | چند اثر در پایگاه‌داده |
|---|---|---|---|
| دوبار کلیک سریع | Open an account | دکمه بعد از کلیک اول غیرفعال شد و دقیقاً یک حساب ساخته شد | ۱ (تعداد فعال‌ها از ۲ به ۳) |
| دو تب مرورگر | Open an account | یک تب موفق شد (حساب فعال پنجم) و تب دیگر خطای «The account was not opened (CONFLICT): A user can have at most 5 active accounts» گرفت | ۱ (تعداد فعال‌ها از ۴ به ۵) |
| پیام ۴۰۹ | Open an account | متن پیام: «The account was not opened (CONFLICT): A user can have at most 5 active accounts» | ۰ |