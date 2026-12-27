# استوری‌ها و تسک‌های S1 (Customer & Account Management)

> **منبع این فایل:** گزارش ۲ (استوری‌های اولیه و تسک‌ها)، گزارش‌های ۳ تا ۱۰، و کد فعلی `main`.
> **وضعیت‌ها:** ✅ انجام شده · 🔄 انجام شده ولی با تغییر نسبت به برنامه‌ی اول · 🟡 ناقص · ❌ انجام نشده
> **توجه:** شناسه‌های `US9` به بعد و `FE-x` پیشنهادی‌اند (در گزارش ۲ فقط US1 تا US8 بودند). آن‌ها را با بُرد Jira (پروژه‌ی `CAM`) هماهنگ کنید.

اولویت‌ها طبق MoSCoW هستند: **M** = Must، **S** = Should، **C** = Could.

---

## بخش ۱ — استوری‌های اولیه (گزارش ۲)

### US1 — ثبت‌نام کاربر جدید
*به‌عنوان اپراتور شعبه یا مهمان، می‌خواهم کاربر جدید را با اطلاعات هویتی ثبت کنم تا یک هویت یکتا در بانک ساخته شود.*

| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 1.1 | M | مایگریشن جدول `users` | ✅ | `alembic/versions/0001_create_users.py`؛ بعدها ستون‌های رمز، قفل ورود، نقش و `token_version` اضافه شد (۰۰۰۲ تا ۰۰۰۶) |
| 1.2 | M | DTO و ولیدیشن (کد ملی ۱۰ رقمی با الگوریتم، کد پستی…) | ✅ | `app/schemas.py` (`UserCreate`) و `app/validators.py` |
| 1.3 | M | `POST /api/v1/users` و خطای ۴۰۹ برای کد ملی تکراری | ✅ | `app/routers/users.py` |
| 1.4 | S | تست واحد | ✅ | `tests/test_register_user.py`، `tests/test_validators.py` |
| 1.5 | C | نرمال‌سازی (ارقام فارسی، فاصله‌ها، پیش‌شماره‌ی تلفن، قواعد کد پستی) | ✅ | `tests/test_normalization.py` |

**تغییر نسبت به برنامه:** فیلد `password` (حداقل ۸ کاراکتر، حداکثر ۷۲ بایت) به فرم ثبت‌نام اضافه شد تا ورود ممکن شود؛ خطای اعتبارسنجی طبق استاندارد پروژه `400 VALIDATION_ERROR` است نه `422`؛ `status` و `role` را کاربر نمی‌تواند در ثبت‌نام تعیین کند؛ `Idempotency-Key` پذیرفته می‌شود.

### US2 — احراز هویت و ورود
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 2.1 | M | هش رمز با bcrypt | ✅ | `app/security.py` (هزینه‌ی ۱۲) |
| 2.2 | M | `POST /api/v1/auth/login` و توکن JWT (فقط کاربر ACTIVE) | ✅ | `app/routers/auth.py` |
| 2.3 | M | Dependency اعتبارسنجی JWT | ✅ | `app/dependencies.py` (`get_current_user`) |
| 2.4 | S | قفل موقت بعد از ۵ تلاش ناموفق | ✅ | ۱۵ دقیقه، پاسخ `429` با `Retry-After`؛ باگ ۱۵ثانیه در جلسه‌ی ۶ رفع شد |
| 2.5 | C | Refresh Token | ✅ | `POST /api/v1/auth/refresh` |

**افزوده‌ها:** `GET /api/v1/auth/me`؛ ابطال توکن‌ها با `token_version` وقتی کاربر `INACTIVE` یا `BLOCKED` می‌شود؛ پاسخ یکسان برای «کاربر ناموجود» و «رمز غلط»؛ نقش از دیتابیس خوانده می‌شود نه از توکن.

### US3 — مشاهده و جستجوی پروفایل
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 3.1 | M | `GET /api/v1/users/{user_id}` بدون فیلد حساس | ✅ | |
| 3.2 | M | جستجو با کد ملی | 🔄 | `GET /api/v1/users?national_code=` (نه `national_id`)؛ با صفحه‌بندی cursor |
| 3.3 | S | کنترل دسترسی بر اساس نقش | ✅ | مشتری فقط خودش؛ OFFICER مشتریان را؛ ADMIN همه را (`docs/access-control.md`) |
| 3.4 | S | تست یکپارچگی | ✅ | `tests/test_users_integration.py` و… |
| 3.5 | C | کش پاسخ پروفایل | ➖ | با تصمیم تیم پیاده نمی‌شود: خواندن کاربر با کلید اصلی حدود ۰٫۰۱۵ms است (`performance.md`) |

### US4 — ویرایش اطلاعات تماس
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 4.1 | M | `PUT /api/v1/users/{user_id}` برای `phone_number`، `address`، `postal_code` | ✅ | فیلد دیگری پذیرفته نمی‌شود |
| 4.2 | M | اعتبارسنجی ورودی | ✅ | `UserUpdate` |
| 4.3 | S | کاربر عادی فقط پروفایل خودش؛ ویرایش دیگران فقط ADMIN | ✅ | `app/permissions.py` |
| 4.4 | S | تست واحد و یکپارچگی | ✅ | `tests/test_update_user.py` |
| 4.5 | C | جدول Audit Log تغییرات تماس | ✅ | `audit_log`، مایگریشن `0013` |

**تغییر:** پاسخ اعتبارسنجی `400` است (در معیار پذیرش گزارش ۲ اشتباهاً `422` نوشته شده بود).

### US5 — تغییر وضعیت کاربر
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 5.1 | M | `PATCH /api/v1/users/{user_id}/status` | ✅ | |
| 5.2 | M | فقط `ACTIVE`، `INACTIVE`، `BLOCKED` | ✅ | |
| 5.3 | M | فقط کارکنان | ✅ | ADMIN؛ OFFICER فقط برای مشتری |
| 5.4 | S | ابطال توکن‌ها با `INACTIVE`/`BLOCKED` | ✅ | `token_version` |
| 5.5 | S | تست‌های جامع (حساب‌های کاربر دست‌نخورده می‌مانند) | ✅ | `tests/test_user_status.py` |
| 5.6 | C | ثبت `reason` در جدول مدیریتی | ✅ | در `audit_log` و لاگ |

**قاعده‌ی افزوده‌شده:** کارکنان وضعیت خودشان را تغییر نمی‌دهند (`409`)؛ مشتری فقط می‌تواند خودش را `INACTIVE` کند (US18).

### US6 — افتتاح حساب
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 6.1 | M | مایگریشن جدول `accounts` | ✅ | `0005` (+ `0007` ایندکس، `0008` نوع حساب، `0011` ارز) |
| 6.2 | M | الگوریتم شبا (ISO 13616، کد بانک `099`) | ✅ | `app/iban.py` |
| 6.3 | M | `POST /api/v1/accounts` فقط برای کاربر ACTIVE | ✅ | در غیر این صورت `400 USER_NOT_ACTIVE` |
| 6.4 | S | قفل/محدودیت هم‌زمان (حداکثر ۵ حساب فعال) | ✅ | `SELECT ... FOR UPDATE` روی ردیف مالک (ADR-0002) |
| 6.5 | S | تست یکپارچگی | ✅ | |
| 6.6 | C | نوع حساب (جاری/پس‌انداز/سپرده) | ✅ | `CURRENT`، `SAVINGS`، `DEPOSIT` |

**افزوده‌ها:** مشتری فقط برای خودش حساب باز می‌کند، کارکنان برای هر مشتری؛ `Idempotency-Key`؛ اطلاع به S2 بعد از ساخت حساب.

### US7 — استعلام حساب
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 7.1 | M | `GET /api/v1/accounts/{account_id}` | ✅ | با توکن: مالک و کارکنان؛ مشتری برای حساب دیگران `404` می‌گیرد |
| 7.2 | M | استعلام با شبا | 🔄 | به‌جای `/by-sheba/{sheba}` شد `GET /api/v1/accounts?sheba_number=` |
| 7.3 | M | endpoint سبک `GET /accounts/{id}/status` | 🔄 | جدا ساخته نشد؛ `GET /accounts/{id}` وضعیت را در همان پاسخ می‌دهد و هیچ سرویسی جداگانه نیاز ندارد (تسک Jira با توضیح بسته شود) |
| 7.4 | S | تست | ✅ | `tests/test_get_account.py`، `tests/test_account_inquiry.py` |
| 7.5 | C | ایندکس روی `sheba_number` | ✅ | قید `UNIQUE` ایندکس هم می‌سازد |

### US8 — تغییر وضعیت حساب
| تسک | اولویت | شرح | وضعیت | یادداشت |
|---|---|---|---|---|
| 8.1 | M | `PATCH /api/v1/accounts/{account_id}/status` | ✅ | |
| 8.2 | M | فقط کارکنان بانک | 🔄 | مالک هم حساب خودش را بین `ACTIVE` و `INACTIVE` جابه‌جا می‌کند؛ `BLOCKED` فقط کار بانک |
| 8.3 | S | ایزوله بودن (بلاک یک حساب روی بقیه اثر ندارد) | ✅ | |
| 8.4 | S | تست هم‌زمانی و فعال‌سازی مجدد | ✅ | `tests/postgres/test_concurrency.py` |
| 8.5 | C | انتشار رخداد تغییر وضعیت | ✅ | `AccountStatusChanged` با Outbox (`docs/events/account-status-changed.md`) |

---

## بخش ۲ — استوری‌هایی که در طول پروژه اضافه شدند (بک‌اند)

| شناسه (پیشنهادی) | استوری | جلسه | وضعیت | کجا در کد |
|---|---|---|---|---|
| US9 | سقف انتقال هر حساب: مالک می‌بیند، کارکنان تعیین می‌کنند (پیش‌فرض ۵۰٬۰۰۰٬۰۰۰ ریال، بازه‌ی ۰ تا ۱٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰) | ۹ | ✅ | `GET/PUT /accounts/{id}/transfer-limit`، مایگریشن `0009` |
| US10 | پیش‌بررسی انتقال برای S3: وجود و فعال بودن مبدأ/مقصد، مالکیت مبدأ با توکن، شناسه‌ی مالک مبدأ در پاسخ (`source.owner_id`، قرارداد 1.1.0)، سقف مبدأ، تشخیص شبای بانک دیگر | ۴–۵ | ✅ | `POST /accounts/transfer-check`، `docs/contracts/s1-transfer-check.openapi.yaml` |
| US11 | تکرار امن درخواست‌ها (`Idempotency-Key`) روی ثبت‌نام و افتتاح حساب | ۹–۱۰ | ✅ | `app/idempotency.py`، مایگریشن `0010` |
| US12 | اطلاع به S2 هنگام ساخت حساب و تغییر وضعیت، با Timeout و Retry | ۸–۹ | ✅ | `app/clients/s2_client.py`، `app/s2_sync.py`؛ اگر S2 خاموش باشد بعداً دوباره فرستاده می‌شود (مایگریشن `0015`) |
| US13 | انتشار `AccountStatusChanged` با Transactional Outbox روی RabbitMQ | ۹ | ✅ | `app/events.py`، مایگریشن `0012` |
| US14 | درستی در هم‌زمانی: سقف ۵ حساب فعال و یکتایی کد ملی با چند نمونه‌ی سرویس | ۱۰ | ✅ | `docs/concurrency.md` |
| US15 | ارز حساب (`IRR`) و مبلغ صحیح به ریال | ۹ | ✅ | مایگریشن `0011` |
| US16 | خودکارسازی کیفیت: CI، Release، Image در GHCR، استقرار در `labbank-platform` | ۷–۸ | ✅ | `.github/workflows/` |

| US17 | سه نقش (مشتری، مسئول بانک، تنها ADMIN) و دادن نقش توسط ADMIN | پس از ۱۱ | ✅ | `app/permissions.py`، `PATCH /users/{id}/role`، مایگریشن `0013` |
| US18 | مشتری پروفایل خودش را غیرفعال و حسابش را غیرفعال/فعال می‌کند | پس از ۱۱ | ✅ | `POST /users/me/deactivate`، `PATCH /accounts/{id}/status` |
| US19 | ثبت «چه کسی، کی، چرا» برای تغییرها | پس از ۱۱ | ✅ | `app/audit.py` |
| US21 | امنیت: `iss`/`aud`، `404` یکسان، ورودی و لاگ امن، توکن در حافظه، اسکن Secret و وابستگی، آزمون حمله | ۱۲ | ✅ | `docs/threat-model.md`، `tests/test_attacks.py` |
| US20 | پاک‌سازی کلیدهای Idempotency و قفل ورودی که وجود کد ملی را از راه ورود لو ندهد | پس از ۱۱ | ✅ | `app/cleanup.py`، `app/lockout.py`، مایگریشن `0014` |

## بخش ۳ — استوری‌های فرانت‌اند (اضافه‌شده بعد از جلسه‌ی ۵)

در گزارش ۵ نوشته شده فرانت هنوز نبود و بعداً اضافه شد. فرانت فعلی (React + Vite + TypeScript، تایپ‌ها از `openapi/account.yaml` تولید می‌شوند) این استوری‌ها را دارد:

| شناسه (پیشنهادی) | استوری | کامپوننت‌ها | تست |
|---|---|---|---|
| FE-0 | اتصال فرانت به قرارداد: کلاینت تایپ‌دار، پروکسی `/api`، مدیریت پاسخ‌های `ok / refused / unknown / expired` | `src/api/*` | `helpers.test.ts` |
| FE-1 | ورود با کد ملی و رمز | `LoginForm` | `LoginForm.test.tsx` |
| FE-2 | ثبت‌نام با تکرار امن (یک کلید برای هر فرم؛ پیام «نتیجه هنوز معلوم نیست») | `RegisterForm` | `RegisterForm.test.tsx` |
| FE-3 | مشاهده و ویرایش پروفایل | `ProfileView`، `Field` | `ProfileView.test.tsx` |
| FE-4 | افتتاح حساب، لیست «حساب‌های من» و جزئیات حساب (شامل سقف انتقال) | `OpenAccountForm`، `AccountList`، `AccountRows`، `AccountDetails`، `StatusBadge` | `OpenAccountForm.test.tsx`، `AccountRows.test.tsx` |
| FE-5 | جستجوی حساب با شبا | `ShebaSearch` | `ShebaSearch.test.tsx` |
| FE-6 | کنسول کارکنان: یافتن کاربر با کد ملی، تغییر وضعیت، افتتاح حساب برای مشتری ACTIVE، وضعیت (با دلیل) و سقف هر حساب؛ برای ADMIN: نقش و اطلاعات تماس | `StaffConsole`، `UserPanel`، `AdminUserTools`، `AccountAdminRow`، `OpenAccountForm` | `StaffConsole.test.tsx`، `AccountAdminRow.test.tsx`، `OpenAccountForm.test.tsx` |
| FE-7 | نمایش خطاهای Problem Details و وضعیت سرویس | `ProblemNotice`، `ServiceStatus` | `ProblemNotice.test.tsx` |
| FE-8 | پایان نشست: هشدار یک دقیقه قبل از پایان توکن و پیام روشن بعد از آن؛ قطعی موقت سرور کاربر را بیرون نمی‌اندازد | `SessionWatch`، `App`، `api/auth.ts` | `SessionWatch.test.tsx`، `auth.test.ts` |
| FE-9 | مشتری: غیرفعال/فعال کردن حساب خودش و غیرفعال کردن پروفایل | `OwnAccountStatus`، `DeactivateProfile` | `OwnAccountStatus.test.tsx`، `DeactivateProfile.test.tsx` |

## بخش ۴ — کارهایی که عمداً انجام نمی‌شوند

| مورد | منبع | دلیل |
|---|---|---|
| وضعیت `CLOSED` و بستن حساب | سقف‌ها و چرخه‌ی عمر حساب در سند پروژه | `INACTIVE` و `BLOCKED` برگشت‌پذیرند و حسابی حذف نمی‌شود |
| رخدادهای `AccountOpened` و `LimitsChanged`، پرس‌وجوی مغایرت‌های S6 | تمرین جلسه‌ی ۹ و `resilience.md` | ارتباط‌های فعلی کافی‌اند |
| کش پروفایل (تسک 3.5) | گزارش ۲ | اندازه‌گیری نیازی نشان نداد |
