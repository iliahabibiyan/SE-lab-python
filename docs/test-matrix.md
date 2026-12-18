# ماتریس تست‌ها (Test Matrix)

> هر ردیف یا به تست واقعی وصل است یا در بخش «پوشش‌نیافته‌ها» دلیلش آمده. تعداد کل تست‌های بک‌اند حدود ۳۰۰ تابع است؛ این جدول سناریوها را گروه‌بندی می‌کند.

| ردیف | فیچر / ماژول | شرح سناریو | نوع | وضعیت | تست مرتبط |
|---|---|---|---|---|---|
| 1 | ثبت‌نام | ثبت‌نام موفق با داده‌ی معتبر | سناریو اصلی | پوشش داده شده | `tests/test_register_user.py::test_register_success` |
| 2 | ثبت‌نام | خطای ۴۰۹ برای کد ملی تکراری | Edge Case | پوشش داده شده | `tests/test_register_user.py::test_register_duplicate_national_code` |
| 3 | ثبت‌نام | کد ملی، موبایل و کد پستی نامعتبر رد می‌شوند | Edge Case | پوشش داده شده | `tests/test_validators.py، tests/test_register_user.py::test_register_invalid_values` |
| 4 | ثبت‌نام | ارقام فارسی و فاصله‌ی اضافه نرمال می‌شوند و تکراری بعد از نرمال‌سازی پیدا می‌شود | Edge Case | پوشش داده شده | `tests/test_normalization.py` |
| 5 | ثبت‌نام | رمز با bcrypt ذخیره می‌شود و در پاسخ و خطا برنمی‌گردد | Edge Case | پوشش داده شده | `tests/test_register_user.py::test_password_is_stored_as_bcrypt_hash` |
| 6 | ثبت‌نام | کاربر نمی‌تواند `status` یا `role` را تعیین کند | Edge Case | پوشش داده شده | `tests/test_register_user.py::test_register_cannot_set_status، tests/test_access_control.py::test_role_can_not_be_chosen_at_registration` |
| 7 | ورود | ورود موفق و دریافت توکن‌ها | سناریو اصلی | پوشش داده شده | `tests/test_login.py::test_login_success_returns_jwt` |
| 8 | ورود | رمز اشتباه و کاربر ناموجود پاسخ یکسان ۴۰۱ می‌گیرند | Edge Case | پوشش داده شده | `tests/test_login.py` |
| 9 | ورود | کاربر BLOCKED/INACTIVE ورود ندارد (۴۰۳) | Edge Case | پوشش داده شده | `tests/test_login.py::test_blocked_user_gets_403` |
| 10 | ورود | قفل ۱۵ دقیقه‌ای بعد از ۵ رمز اشتباه | Edge Case | پوشش داده شده | `tests/test_login_lockout.py` |
| 11 | احراز هویت | Refresh موفق و رد شدن توکن اشتباه نوع | سناریو اصلی | پوشش داده شده | `tests/test_refresh_token.py` |
| 12 | احراز هویت | توکن منقضی، دستکاری‌شده یا امضای دیگر رد می‌شود | Edge Case | پوشش داده شده | `tests/test_tokens.py، tests/test_auth_dependency.py` |
| 13 | احراز هویت | توکن با بلاک شدن کاربر باطل می‌شود | Edge Case | پوشش داده شده | `tests/test_token_revocation.py` |
| 14 | پروفایل | دیدن پروفایل خودم بدون فیلد حساس | سناریو اصلی | پوشش داده شده | `tests/test_get_user.py` |
| 15 | پروفایل | ویرایش تلفن، آدرس و کد پستی | سناریو اصلی | پوشش داده شده | `tests/test_update_user.py::test_update_own_profile` |
| 16 | پروفایل | ویرایش فیلد غیرمجاز یا مقدار نامعتبر رد می‌شود | Edge Case | پوشش داده شده | `tests/test_update_user.py` |
| 17 | کنترل دسترسی | کاربر عادی پروفایل دیگری را نمی‌بیند و برای شناسه‌ی ناموجود هم ۴۰۳ می‌گیرد | Edge Case | پوشش داده شده | `tests/test_access_control.py` |
| 18 | کنترل دسترسی | کارکنان پروفایل‌ها را می‌بینند ولی فقط ADMIN ویرایش می‌کند | سناریو اصلی | پوشش داده شده | `tests/test_staff_view_users.py` |
| 19 | جستجوی کاربران | جستجو با کد ملی و صفحه‌بندی cursor | سناریو اصلی | پوشش داده شده | `tests/test_search_users.py` |
| 20 | وضعیت کاربر | ADMIN/MANAGER/OFFICER وضعیت را عوض می‌کنند و توکن‌ها باطل می‌شود | سناریو اصلی | پوشش داده شده | `tests/test_user_status.py` |
| 21 | وضعیت کاربر | کاربر عادی ۴۰۳ می‌گیرد؛ تغییر وضعیت خود ممنوع (۴۰۹)؛ حساب‌های کاربر دست‌نخورده | Edge Case | پوشش داده شده | `tests/test_user_status.py` |
| 22 | افتتاح حساب | افتتاح موفق با شبای معتبر و نوع حساب | سناریو اصلی | پوشش داده شده | `tests/test_create_account.py، tests/test_account_type.py، tests/test_iban.py` |
| 23 | افتتاح حساب | کاربر غیر ACTIVE یا ناموجود نمی‌تواند حساب بگیرد | Edge Case | پوشش داده شده | `tests/test_create_account.py` |
| 24 | افتتاح حساب | مشتری برای دیگری حساب نمی‌گشاید؛ کارمند می‌گشاید | Edge Case | پوشش داده شده | `tests/test_create_account.py` |
| 25 | افتتاح حساب | حداکثر ۵ حساب فعال (فقط ACTIVEها شمرده می‌شوند، فعال‌سازی مجدد هم سقف را رعایت می‌کند) | Edge Case | پوشش داده شده | `tests/test_account_limit.py، tests/test_account_cap.py` |
| 26 | استعلام حساب | دیدن حساب با شناسه و جستجو با شبا | سناریو اصلی | پوشش داده شده | `tests/test_get_account.py، tests/test_account_inquiry.py` |
| 27 | استعلام حساب | شبای نامعتبر ۴۰۰؛ مشتری حساب دیگران را نمی‌بیند (۴۰۴)؛ `GET /accounts/{id}` بدون توکن ۴۰۱ | Edge Case | پوشش داده شده | `tests/test_account_inquiry.py، tests/test_get_account.py` |
| 28 | وضعیت حساب | کارمند حساب را بلاک/فعال می‌کند و بقیه‌ی حساب‌ها دست نمی‌خورند | سناریو اصلی | پوشش داده شده | `tests/test_account_status.py` |
| 29 | وضعیت حساب | مشتری حتی برای حساب خودش ۴۰۳ می‌گیرد؛ وضعیت نامعتبر رد می‌شود | Edge Case | پوشش داده شده | `tests/test_account_status.py` |
| 30 | سقف انتقال | خواندن و تغییر سقف؛ مقدار نامعتبر رد می‌شود | سناریو اصلی | پوشش داده شده | `tests/test_transfer_limit.py` |
| 31 | پیش‌بررسی انتقال (S3) | مبدأ و مقصد پیدا می‌شوند؛ سقف مبدأ برمی‌گردد | سناریو اصلی | پوشش داده شده | `tests/test_transfer_check.py` |
| 32 | پیش‌بررسی انتقال (S3) | مبدأ ناموجود ۴۰۴؛ توکن مالک دیگر ۴۰۱؛ مقصد بانک دیگر پیدا نمی‌شود | Edge Case | پوشش داده شده | `tests/test_transfer_check.py` |
| 33 | قرارداد | پاسخ‌های API با `openapi/account.yaml` مطابقت دارند | سناریو اصلی | پوشش داده شده | `tests/test_contract_conformance.py` |
| 34 | S2 | اطلاع ساخت حساب و تغییر وضعیت طبق قرارداد؛ Retry و Timeout | سناریو اصلی | پوشش داده شده | `tests/test_s2_client.py، tests/test_s2_resilience.py، tests/test_account_created_notification.py` |
| 35 | S2 | وقتی S2 خاموش است حساب ساخته می‌شود و تغییر وضعیت ذخیره می‌ماند | Edge Case | پوشش داده شده | `tests/test_account_created_notification.py، tests/test_account_status.py` |
| 36 | رخداد | رخداد و تغییر وضعیت با هم ذخیره می‌شوند یا هیچ‌کدام | سناریو اصلی | پوشش داده شده | `tests/test_outbox.py` |
| 37 | رخداد | Broker خاموش ← رخداد گم نمی‌شود | Edge Case | پوشش داده شده | `tests/test_outbox.py::test_a_broker_that_is_down_loses_nothing` |
| 38 | Idempotency | همان کلید و بدنه همان پاسخ؛ بدنه‌ی دیگر ۴۰۹ | Edge Case | پوشش داده شده | `tests/test_idempotency.py` |
| 39 | هم‌زمانی (PostgreSQL) | ۱۰ درخواست هم‌زمان فقط یک حساب پنجم می‌سازند | Edge Case | پوشش داده شده | `tests/postgres/test_concurrency.py` |
| 40 | هم‌زمانی (PostgreSQL) | ۱۰ ثبت‌نام هم‌زمان با یک کد ملی ← یک کاربر | Edge Case | پوشش داده شده | `tests/postgres/test_concurrency.py` |
| 41 | مایگریشن | یک head؛ بالا و پایین رفتن؛ دیتابیس قدیمی علامت می‌خورد | سناریو اصلی | پوشش داده شده | `tests/test_migrations.py، tests/postgres/test_postgres_database.py` |
| 42 | امنیت | هیچ فیلد حساسی (هش رمز) در خروجی نیست؛ خطای ۵۰۰ پیام داخلی را لو نمی‌دهد | Edge Case | پوشش داده شده | `tests/test_users_integration.py، tests/test_unexpected_errors.py` |
| 43 | فرانت — خطای Problem Details | نمایش کد، متن و پیام هر فیلد خطادار | Edge Case | پوشش داده شده | `frontend/src/components/ProblemNotice.test.tsx` |
| 44 | فرانت — ثبت‌نام | رمز بعد از موفقیت در صفحه نمی‌ماند؛ فیلد خطادار نشان داده می‌شود؛ بعد از نتیجه‌ی نامعلوم همان کلید | Edge Case | پوشش داده شده | `frontend/src/components/RegisterForm.test.tsx` |
| 45 | فرانت — افتتاح حساب | دکمه تا پاسخ غیرفعال است؛ کلید جدید بعد از پاسخ نهایی؛ پاسخ تکراری مشخص می‌شود | Edge Case | پوشش داده شده | `frontend/src/components/OpenAccountForm.test.tsx` |
| 46 | فرانت — لیست حساب‌ها | نمایش شبا و نشان وضعیت | سناریو اصلی | پوشش داده شده | `frontend/src/components/AccountRows.test.tsx` |
| 47 | فرانت — ورود | پیام خطا هنگام ورود ناموفق | Edge Case | پوشش داده شده | `frontend/src/components/LoginForm.test.tsx` |
| 48 | فرانت — پروفایل | ویرایش و ذخیره‌ی اطلاعات تماس | سناریو اصلی | پوشش داده شده | `frontend/src/components/ProfileView.test.tsx` |
| 49 | فرانت — جستجوی شبا | نتیجه‌ی خالی و خطا | Edge Case | پوشش داده شده | `frontend/src/components/ShebaSearch.test.tsx` |
| 50 | فرانت — کنسول کارکنان | یافتن مشتری، تغییر وضعیت کاربر، افتتاح حساب برای مشتری ACTIVE، وضعیت خود کارمند (سقف حساب: ردیف 52) | سناریو اصلی | پوشش داده شده | `frontend/src/components/StaffConsole.test.tsx` |
| 51 | فرانت — بارگذاری کاربر | خطای شبکه یا 5xx کاربر را بیرون نمی‌اندازد؛ فقط 401 نشست را تمام می‌کند | Edge Case | پوشش داده شده | `frontend/src/api/auth.test.ts` |
| 52 | فرانت — سقف حساب | فیلد خالی یا نامعتبر صفر نمی‌شود و درخواست نمی‌رود؛ صفر معتبر است | Edge Case | پوشش داده شده | `frontend/src/components/AccountAdminRow.test.tsx` |
| 53 | فرانت — پایان نشست | هشدار یک دقیقه قبل، پایان نشست یک‌بار؛ توکن بدون exp چیزی نمی‌کند | Edge Case | پوشش داده شده | `frontend/src/components/SessionWatch.test.tsx` |
| 54 | فرانت — افتتاح حساب توسط کارمند | حساب برای کاربر داده‌شده باز می‌شود و عنوان خودش را دارد | سناریو اصلی | پوشش داده شده | `frontend/src/components/OpenAccountForm.test.tsx` |

**جمع:** 54 ردیف — 21 سناریوی اصلی، 33 Edge Case، 12 ردیف فرانت‌اند.

## پوشش‌نیافته‌ها و دلیل
| ردیف‌ها | دلیل | برنامه |
|---|---|---|
| فرانت: تغییر وضعیت حساب در `AccountAdminRow`، `AccountList`، `ProfileView` در حالت refused برای هر فیلد | تست‌ها روی رفتارهای مهم نوشته شد، نه روی همه‌ی مسیرها | در صورت نیاز ردیف جدا اضافه شود |
| رخداد `AccountOpened` و `LimitsChanged` و حساب `CLOSED` | هنوز پیاده نشده‌اند | بعد از پیاده‌سازی ردیف اضافه شود |
