# مدل تهدید S1 (مشتری و حساب)

جلسه‌ی ۱۲. فقط سرویس خودمان؛ همسایه‌ها بازیگر بیرونی‌اند. جزئیات Secretها و اسکن‌ها در [security.md](security.md).

## ۱. نمودار جریان داده

```mermaid
flowchart LR
  C([مرورگر مشتری و کارکنان])
  S3([S3 پرداخت])
  S2([S2 دفتر کل])
  subgraph net["شبکه‌ی LabBank (Compose)"]
    N[nginx فرانت‌اند]
    S1[سرویس S1]
    DB[(PostgreSQL)]
    Q[(RabbitMQ)]
    P[Prometheus]
  end
  C -- "۱: HTTP + رمز یا توکن کاربر" --> N
  N -- "۲: /api/ پروکسی" --> S1
  S3 -- "۳: transfer-check + توکن مشتری" --> S1
  S1 -- "۴: ساخت و وضعیت حساب + توکن سرویس" --> S2
  S1 -- "۵: SQL" --> DB
  S1 -- "۶: رخداد AccountStatusChanged" --> Q
  P -- "۷: /metrics" --> S1
```

مرزهای اعتماد: مرورگر ↔ شبکه‌ی LabBank (جریان ۱)، و سرویس‌های تیم‌های دیگر ↔ S1 (جریان‌های ۳ و ۴).

## ۲. داده‌های حساس

| داده | کجا | چرا حساس است | چه کسی می‌بیند یا تغییر می‌دهد |
|---|---|---|---|
| رمز کاربر | جریان ۱ و ۲؛ در DB فقط هش bcrypt | ورود به جای کاربر | هیچ‌کس؛ فقط بررسی می‌شود |
| توکن کاربر | جریان ۱ تا ۳؛ در مرورگر فقط در حافظه‌ی صفحه | هر کاری که کاربر می‌تواند | صاحبش؛ S3 فقط عبور می‌دهد |
| کد ملی، نام، تاریخ تولد، تماس | DB و پاسخ‌های S1 | هویت شخص | خودش؛ OFFICER برای مشتریان؛ ADMIN |
| شبا، وضعیت و سقف حساب | DB؛ جریان ۳ و ۴ | پول از همین حساب جابه‌جا می‌شود | مالک (سقف: فقط دیدن) و کارکنان |
| `JWT_SECRET` | متغیر محیطی S1 | ساختن توکن هر کاربر | فقط S1 |
| `S1_TO_S2_SERVICE_TOKEN` | متغیر محیطی S1؛ جریان ۴ | تغییر حساب‌ها در S2 | S1 (S2 فقط هش را لازم دارد) |

## ۳. STRIDE

| # | جریان / جزء | دسته | تهدید | راهکار | محل در کد | آزمون |
|---|---|---|---|---|---|---|
| 1 | ۱، ۳ | Spoofing | توکن جعلی: `alg: none`، کلید یا الگوریتم دیگر، `iss`/`aud` غلط، منقضی | فقط HS256؛ `exp`، `sub`، `iss`، `aud` اجباری؛ پاسخ `401` یکسان | `app/tokens.py`، `app/dependencies.py` | `test_attacks.py::test_forged_and_expired_tokens_all_get_the_same_401` |
| 2 | ۱ | Spoofing | حدس زدن رمز | قفل ۱۵ دقیقه: ۵ خطا برای (نشانی، کد) و ۵۰ برای کد | `app/lockout.py` | `test_attacks.py::test_guessing_a_password_locks_the_login`، `test_login_lockout.py::test_guessing_from_many_addresses_locks_the_code` |
| 3 | ۱، ۳ | Information disclosure | خواندن یا تغییر حساب یا پروفایل دیگری با دانستن شناسه (BOLA) | بررسی مالکیت؛ `404` مثل شیء ناموجود | `app/routers/accounts.py` (`visible_account`)، `app/permissions.py` | `test_attacks.py::test_a_customer_can_not_touch_the_account_of_another_one` و `…_read_or_edit_the_profile_of_another_one` |
| 4 | ۳ | Elevation of privilege | انتقال از حساب دیگری با توکن خودم | مبدأ باید مال صاحب توکن باشد | `app/routers/transfer_check.py` | `test_attacks.py::test_a_customer_can_not_pay_from_the_account_of_another_one` |
| 5 | ۳ | Information disclosure | فهمیدن اینکه کدام شبا وجود دارد، بدون توکن | اول هویت، بعد حساب | `app/routers/transfer_check.py` | `test_attacks.py::test_without_a_token_nobody_learns_which_sheba_exists` |
| 6 | ۲ | Elevation of privilege | مشتری Endpoint کارکنان را صدا می‌زند (وضعیت، نقش، سقف) | نقش در هر درخواست از DB (`403`) | `app/dependencies.py` (`require_roles`) | `test_attacks.py::test_a_customer_can_not_use_the_staff_endpoints` |
| 7 | ۲ | Tampering | فیلد اضافه (`role`، `status`) یا مبلغ منفی و اعشاری | `extra="forbid"`، `StrictInt` با بازه | `app/schemas.py` | `test_attacks.py::test_fields_that_are_not_allowed_are_not_applied`، `…test_a_bad_amount_is_refused_and_the_limit_stays` |
| 8 | ۲ | Tampering | مالک، مسدودی بانک را برمی‌دارد | حساب `BLOCKED` را فقط کارکنان تغییر می‌دهند | `app/permissions.py` | `test_account_status.py::test_the_owner_can_not_move_a_blocked_account_anywhere` |
| 9 | S1 | Repudiation | کارمند تغییر وضعیت یا سقف را انکار می‌کند | `audit_log` در همان تراکنش: چه کسی، کی، چرا | `app/audit.py` | `test_roles_and_audit.py::test_status_changes_keep_who_and_why` |
| 10 | لاگ‌ها | Information disclosure | کد ملی، رمز یا توکن در لاگ (جستجوی کارمند کد ملی را در URL دارد) | لاگ خود سرویس فقط مسیر را می‌نویسد؛ Access Log uvicorn خاموش؛ لاگ nginx بدون Query؛ `hide_parameters` | `Dockerfile`، `frontend/nginx.conf`، `app/database.py` | `test_attacks.py::test_the_log_of_the_service_has_no_national_code_password_or_token` |
| 11 | ۲، ۳ | Information disclosure | خطا ورودی یا ساختار داخلی را برمی‌گرداند | Problem Details بدون مقدار ورودی و Stack Trace | `app/errors.py` | `test_attacks.py::test_an_error_answer_does_not_repeat_the_input_or_show_the_inside` |
| 12 | ۲ | Denial of service | بدنه‌ی بسیار بزرگ؛ سیل درخواست | سقف ۶۴ کیلوبایت (`413`)؛ حداکثر ۴ درخواست هم‌زمان و صف جدا برای ورود (`503`) | `app/body_limit.py`، `app/admission.py` | `test_attacks.py::test_a_huge_body_is_refused_before_it_is_used`، `tests/test_admission.py` |
| 13 | ۱ | Information disclosure | اسکریپت تزریق‌شده توکن را از Storage می‌خواند | توکن فقط در حافظه‌ی React؛ CSP | `frontend/src/App.tsx`، `frontend/nginx.conf` | `frontend/src/App.test.tsx` |

## ۴. تصمیم‌ها

- **شیء دیگران: `404`، نه `403`.** در همه‌ی Endpointها همان پاسخ شیء ناموجود، تا شناسه یا شبا حدس‌زدنی نشود. `403` فقط برای کاری است که **نقش** اجازه‌اش را ندارد (مثلاً مشتری روی Endpoint کارکنان، یا OFFICER که مشتری را می‌بیند ولی ویرایش نمی‌کند).
- **توکن کاربر:** S1 صادرکننده و بررسی‌کننده است (HS256 با `JWT_SECRET`، `iss=labbank-s1`، `aud=labbank`). S3 توکن را بدون باز کردن به `transfer-check` می‌دهد.
- **صداکننده‌ها:** هیچ سرویسی با کلید خودش S1 را صدا نمی‌زند؛ S3 با توکن مشتری می‌آید. S1 خودش برای S2 `Authorization: Bearer <S1_TO_S2_SERVICE_TOKEN>` می‌فرستد.
- **سقف انتقال `0` مجاز است:** این سقف است، نه مبلغ انتقال؛ صفر یعنی «از این حساب انتقالی نشود».

## ۵. ریسک‌های پذیرفته‌شده

- ارتباط داخل Compose رمزنگاری نشده و HSTS نداریم (روی HTTP بی‌اثر است).
- **قفل ورود علیه دیگران:** با یک نشانی ممکن نیست؛ کسی با ۱۰ نشانی یا بیشتر هنوز می‌تواند کدی را ۱۵ دقیقه قفل کند. پشت یک Gateway مشترک، شمارنده‌ی نشانی مشترک می‌شود.
- ثبت‌نام تکراری `409` می‌دهد (ACC-FR-01)؛ پیام کلی است و بعد از ۱۰ بار از یک نشانی متوقف می‌شود، ولی وجود کد ملی کاملاً پنهان نیست.
- خروج و تغییر رمز همه‌ی نشست‌ها را می‌بندد (همه‌ی دستگاه‌ها با هم؛ بستن تک‌نشست نداریم). چرخش `JWT_SECRET` نداریم.
- `/metrics`، `/docs` و `/openapi.json` داخل شبکه و روی پورت ۸۰۸۱ بدون هویت‌اند؛ nginx آن‌ها را عبور نمی‌دهد.
- محدودیت نرخ برای هر کاربر یا IP نداریم (جز قفل ورود و سقف درخواست هم‌زمان).
- قرارداد S2 `version` ندارد: درخواستی که Timeout شده و S2 خیلی دیرتر اعمالش کند، ترتیب را به هم می‌زند.
- `audit_log` را فقط ADMIN (از API) یا کسی که به DB دسترسی دارد می‌خواند؛ در برابر دومی محافظت‌شده نیست. ردیف‌های تماسِ قبل از این تغییر پوشیده نشده‌اند.
- خطای بحرانی nginx ممکن است خط کامل درخواست (با Query) را در error log بنویسد.
