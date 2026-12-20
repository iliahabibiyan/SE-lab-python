# گزارش جلسه ۱۱ — S1 (مشتری و حساب)

> یک صفحه؛ جزئیات و همه‌ی عددها در [`../performance.md`](../performance.md).

## ۱. نتیجه در یک جدول

<!-- compare:begin -->
| الزام | نرخ و حجم داده | p95 پیش | p95 پس | Throughput پیش و پس | وضعیت الزام |
|---|---|---|---|---|---|
| ACC-NFR-01: p95 زیر 100ms در 50 req/s | 600 req/s (12 برابر الزام)، 100٬000 کاربر و 200٬000 حساب | 60000.1 ms | 11.8 ms | 422.4 به 600 req/s | برآورده شد |
<!-- compare:end -->

عددها میانه‌ی سه اجرا با ری‌استارت `s1` قبل از هر اجرا هستند (پیش: 2 از 3 اجرا فروپاشید). در نرخ الزام (۵۰ req/s) p95 همیشه حدود ۷ms بود. Endpoint سنجیده‌شده `POST /api/v1/accounts/transfer-check` است، چون S3 در هر انتقال همین را با توکن مشتری مبدأ صدا می‌زند (دلیلش در `docs/performance.md` بخش ۱).

## ۲. گلوگاه و بهبود در سه جمله

فرضیه این بود که زمان در CPU یا پایگاه‌داده نمی‌رود، در انتظار می‌رود: ۴۰ Thread منتظر ۱۵ اتصال Pool می‌ماندند که دست درخواست‌های منتظر Thread بود (hold-and-wait). شاهد: `py-spy dump` از سرویس فروپاشیده (۴۱ از ۴۸ Thread در `QueuePool._do_get`، هیچ Thread فعالی)، ۱۵ اتصال `idle in transaction` با آخرین پرس‌وجوی احراز هویت، شمارنده‌ی ۵۰۰ که هر ۳۰ ثانیه دقیقاً ۴۰ تا بالا می‌رفت، و EXPLAIN زیر ۰٫۲ms (پایگاه‌داده کند نبود). عوض کردیم: حداکثر ۴ درخواست هم‌زمان درون برنامه با ۵۰۳ برای اضافه‌ها (`app/admission.py`، پس از آزمایش ۱۲ و ۶ و ۴) و Pool با ۱۵ اتصال دائمی بدون اتصال اضافی (۳۳ نشست تازه در یک دقیقه به‌جای ۳۳۰۳).

لینک Commit فرضیه: https://github.com/iliahabibiyan/SE-lab-python/commit/3940816   لینک Pull Request بهبود: https://github.com/iliahabibiyan/SE-lab-python/pull/90 و https://github.com/iliahabibiyan/SE-lab-python/pull/91

## ۳. داشبورد

Grafana حین آزمون: پیش (سه اجرا در ۶۰۰ req/s، دو فروپاشی): `docs/perf/dashboard-before.png`؛ پس: `docs/perf/dashboard-after.png`؛ نرخ الزام (۵۰ req/s): `docs/perf/dashboard-50rps.png`. شاهد فروپاشی: `docs/perf/profile-before.svg` و `docs/perf/pyspy-dump-before.txt`. تلاش اول (فقط محدودیت هم‌زمانی) و ناکافی بودنش در `docs/performance.md` بخش ۵ ثبت شده است.

## ۴. نگهبان CI

اجرای سبز `perf-smoke` (۵ req/s، ۳۰ ثانیه، آستانه‌ی ۳۰۰ms): https://github.com/iliahabibiyan/SE-lab-python/actions/runs/50662769170/job/156329450066

## ۵. فرانت‌اند

| مورد | پیش | پس |
|---|---|---|
| حجم Bundle اصلی (gzip، کیلوبایت) | 76.98 | 77.09 (به‌علاوه‌ی 1.89 برای بخش کارکنان که جدا بار می‌شود) |
| امتیاز Performance در Lighthouse (Mobile، صفحه‌ی ورود) | 96 | 96 (بدون تغییر) |
| فهرست طولانی با Cursor | — | «My accounts» (صفحه‌ی ۲۰تایی، دکمه‌ی More) |
| درخواست زنجیره‌ای حذف‌شده | — | صفحه‌ی اصلی: `/accounts` دیگر منتظر `/auth/me` نمی‌ماند (۱ درخواست) |

صادقانه: بارگذاری تنبل بخش کارکنان بسته‌ی اول را کوچک نکرد (کد کوچک است) و روی localhost زمان کل هم عوض نشد (هر درخواست ۵ تا ۱۱ms)؛ فقط شروع هم‌زمان دو درخواست در Waterfall تأیید شد (`docs/perf/waterfall-before.png` و `waterfall-after.png`).
