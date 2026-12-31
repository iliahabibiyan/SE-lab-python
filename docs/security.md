# امنیت سرویس S1

تهدیدها و دلیل دفاع‌ها: [threat-model.md](threat-model.md). در این فایل مقدار هیچ Secretی نوشته نمی‌شود.

## ۱. خروجی gitleaks

| زمان | تعداد یافته | توضیح |
|---|---|---|
| پیش از این تمرین | 6 | همه مقدار نمونه‌ی توکن در `openapi/account.yaml` و `frontend/src/api/schema.d.ts` (هشدار اشتباه) |
| بعد از این تمرین | 0 | `no leaks found` (۱۲۰ کامیت، ~۱٫۷۳ MB) با `.gitleaksignore`؛ دستور: `gitleaks git . --redact -v` |

## ۲. Secretهای عوض‌شده

هیچ Secret واقعی پیدا نشد، پس چیزی عوض نشده است. فایل `.env` در Git نیست (`.gitignore`) و `.env.example` فقط مقدار توسعه دارد.

## ۳. اسکن وابستگی

| بسته | نسخه‌ی قبلی | نسخه‌ی تازه | شناسه‌ها |
|---|---|---|---|
| `pyjwt` | 2.10.1 | 2.15.0 | ۲۲ یافته‌ی `pip-audit` (از جمله PYSEC-2026-120، 175 تا 179، 4140 تا 4183 و GHSA-pxh4-856f-4h89) |
| وابستگی‌های فرانت | بدون یافته | — | `npm audit --audit-level=high`: صفر |

نتیجه‌ی `pip-audit -r requirements.txt` بعد از به‌روزرسانی: `No known vulnerabilities found` (0 یافته)

## ۴. موارد نادیده‌گرفته

| شناسه یا اثر انگشت | دلیل | تا کی |
|---|---|---|
| نُه اثر انگشت در `.gitleaksignore` | مقدار نمونه‌ی مستندات OpenAPI و فایل تولیدشده از آن؛ هیچ‌وقت صادر نشده‌اند | دائمی (در تاریخچه‌اند) |

## ۵. کلیدهای مشترک با سرویس‌های دیگر

| نام در `.env.example` مخزن `labbank-platform` | صداکننده | مقصد | مقصد چه نگه می‌دارد |
|---|---|---|---|
| `S1_TO_S2_SERVICE_TOKEN` | S1 | S2 | هش توکن (S2 ساختن آن از همین متغیر را اضافه می‌کند). کلید در PR استقرار `0.12.0` به پلتفرم اضافه می‌شود |

`JWT_SECRET` مشترک نیست: فقط S1 توکن می‌سازد و بررسی می‌کند.

## ۶. لاگ و سرآیندها

- جستجوی لاگ بعد از یک ورود و یک درخواست با توکن: `docker compose logs s1 | grep -iE "password|bearer|eyJ"` — نتیجه: خالی (بدون خروجی)
- سرآیندهای فرانت (`curl -sI http://localhost:8080/`): `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`، `X-Content-Type-Options: nosniff`، `Referrer-Policy: no-referrer` (همین سه سرآیند روی `/assets/*.js` هم تایید شد؛ در بررسی CORS برای `https://evil.example` سرآیند `Access-Control-Allow-Origin` برنگشت)
- CORS: فقط مبدأهای `CORS_ORIGINS` (پیش‌فرض `http://localhost:5173`، سرور توسعه‌ی Vite). فرانت Build‌شده از Reverse Proxy همان مبدأ استفاده می‌کند. آزمون: `test_another_website_gets_no_cors_permission`.
- فرانت: توکن فقط در حافظه‌ی React (بعد از Refresh صفحه دوباره باید وارد شد)؛ متغیر `VITE_` با مقدار محرمانه و `dangerouslySetInnerHTML` نداریم؛ بررسی `grep` روی `dist/` مقدار محرمانه‌ای نشان نداد.