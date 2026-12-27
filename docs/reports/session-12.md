# گزارش جلسه ۱۲ — S1 (مشتری و حساب)

جزئیات: [مدل تهدید](../threat-model.md) و [امنیت](../security.md).

## ۱. پنج تهدید اصلی

| تهدید | دسته‌ی STRIDE | راهکار | آزمون حمله |
|---|---|---|---|
| توکن جعلی یا منقضی | Spoofing | HS256 ثابت؛ `exp`/`sub`/`iss`/`aud` اجباری؛ `401` یکسان | `test_forged_and_expired_tokens_all_get_the_same_401` |
| دسترسی به حساب و پروفایل دیگری (BOLA) | Information disclosure | مالکیت؛ `404` | `test_a_customer_can_not_touch_the_account_of_another_one` |
| انتقال از حساب دیگری | Elevation of privilege | مبدأ باید مال صاحب توکن باشد | `test_a_customer_can_not_pay_from_the_account_of_another_one` |
| حدس رمز | Spoofing | قفل بعد از ۵ خطا | `test_guessing_a_password_locks_the_login` |
| کد ملی و توکن در لاگ | Information disclosure | Access Log بدون Query؛ `hide_parameters` | `test_the_log_of_the_service_has_no_national_code_password_or_token` |

## ۲. آزمون‌های حمله

همه در `tests/test_attacks.py`: توکن جعلی و منقضی، BOLA حساب و پروفایل، انتقال از حساب دیگری، لو رفتن وجود شبا، Endpoint کارکنان، حدس رمز، بدنه‌ی بزرگ، مبلغ نامعتبر، رقم کنترل شبا، فیلد غیرمجاز، نشت در خطا و لاگ، CORS. فرانت: `frontend/src/App.test.tsx` (توکن ذخیره نمی‌شود).

اجرای سبز CI: https://github.com/iliahabibiyan/SE-lab-python/actions/runs/52059701526

## ۳. gitleaks و اسکن وابستگی

| | پیش | پس |
|---|---|---|
| یافته‌های gitleaks | 6 | 0 (`no leaks found`) |
| یافته‌ی وابستگی‌های سرویس (`pip-audit`، بدون درجه‌ی شدت) | 22 (همه `pyjwt`) | 0 (`No known vulnerabilities found`) |
| آسیب‌پذیری بالا یا بحرانی در فرانت‌اند | 0 | 0 |

Secret واقعی پیدا نشد؛ `pyjwt` به 2.15.0 رفت؛ شش مقدار نمونه‌ی OpenAPI با دلیل در `.gitleaksignore` آمد.

## ۴. دو تصمیم

- شیء دیگران: `404` مثل شیء ناموجود، تا وجود آن لو نرود؛ `403` فقط برای کاری که نقش اجازه نمی‌دهد.
- هویت صداکننده‌ها: توکن مشتری را خود S1 بررسی می‌کند (S3 فقط عبورش می‌دهد)؛ سرویسی با کلید S1 را صدا نمی‌زند و S1 برای S2 توکن سرویس می‌فرستد.

## ۵. ریسک‌های پذیرفته‌شده

HTTP داخل Compose و نبود HSTS؛ امکان قفل کردن ورود دیگران؛ `409` ثبت‌نام وجود کد ملی را نشان می‌دهد؛ خروج توکن را باطل نمی‌کند؛ `/metrics` و `/docs` داخل شبکه باز است؛ محدودیت نرخ برای هر کاربر نداریم؛ قرارداد S2 `version` ندارد.