# بخش‌های بحرانی — S1 (Customer & Account Management)

## بخش بحرانی ۱: سقف پنج حساب فعال

**قاعده‌ی سند پروژه:** ACC-BR-03: هر مشتری حداکثر پنج حساب فعال دارد.

**منبع مشترک:** همه‌ی ردیف‌های `accounts` یک مشتری (`user_id`)، و ردیف همان مشتری در `users` (برای قفل).

**Invariant به زبان پایگاه‌داده:** `SELECT count(*) FROM accounts WHERE user_id = X AND status = 'ACTIVE'` هرگز بیشتر از ۵ نیست.

**سناریوی Race:**

| زمان | درخواست A | درخواست B |
|---|---|---|
| t1 | تعداد حساب‌های فعال را می‌شمارد: ۴ | |
| t2 | | تعداد حساب‌های فعال را می‌شمارد: ۴ |
| t3 | حساب پنجم را می‌سازد | |
| t4 | | حساب ششم را می‌سازد (Invariant شکسته) |

**تست:** `tests/postgres/test_concurrency.py::test_ten_parallel_requests_open_only_one_more_account` (۱۰ درخواست هم‌زمان با ۱۰ کلید، ۲۰ تکرار؛ مورد انتظار: ۱ × 201 و ۹ × 409 و دقیقاً ۵ حساب فعال). همان قاعده از در دیگر: `test_two_parallel_reactivations_do_not_pass_the_cap` (۱ × 200 و ۱ × 409).

**اجرای قرمز پیش از رفع:** https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49244045785

**سازوکار رفع:** قفل بدبینانه‌ی ردیف مالک: `db.get(User, owner_id, with_for_update=True)` در `create_account` و در `set_account_status` (فایل `app/routers/accounts.py`)؛ شمارش و ساخت یا فعال‌سازی زیر همین قفل انجام می‌شود.

**قید پایگاه‌داده (خط آخر دفاع):** ندارد؛ «حداکثر ۵ ردیف» با `UNIQUE` یا `CHECK` ساده بیان نمی‌شود (فقط با Trigger)، پس قفل ردیف مالک تنها دفاع است.

**رفتار در Conflict:** درخواست ششم `409 CONFLICT` («A user can have at most 5 active accounts») می‌گیرد؛ تکرار خودکار نداریم.

**ترتیب قفل‌ها:** همیشه اول ردیف مالک در `users`، بعد (فقط در تغییر وضعیت) ردیف حساب؛ `create_account` فقط مالک را قفل می‌کند، پس چرخه‌ی انتظار نیست.

**تماس بیرونی داخل تراکنش:** ندارد؛ اعلان به S2 و رخداد بعد از `commit` است (رخداد در Outbox و در همان تراکنش نوشته می‌شود).

**اجرای سبز پس از رفع:** https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49240028559

**نتیجه با دو نمونه از سرویس:** [گزارش](reports/session-10.md)

## بخش بحرانی ۲: کد ملی یکتا

**قاعده‌ی سند پروژه:** ACC-FR-01: کد ملی تکراری پذیرفته نمی‌شود.

**منبع مشترک:** جدول `users`، ستون `national_code`.

**Invariant به زبان پایگاه‌داده:** `SELECT count(*) FROM users WHERE national_code = X` هرگز بیشتر از ۱ نیست.

**سناریوی Race:**

| زمان | درخواست A | درخواست B |
|---|---|---|
| t1 | وجود کد ملی را می‌پرسد: نیست | |
| t2 | | وجود کد ملی را می‌پرسد: نیست |
| t3 | کاربر را ثبت می‌کند | |
| t4 | | کاربر را ثبت می‌کند (کد ملی دو‌بار) |

**تست:** `tests/postgres/test_concurrency.py::test_ten_parallel_registrations_with_one_national_code_create_one_user` (۱۰ درخواست هم‌زمان، ۲۰ تکرار؛ مورد انتظار ۱ × 201 و ۹ × 409 و یک ردیف).

**اجرای قرمز پیش از رفع:** https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49242140074

**سازوکار رفع:** قید `UNIQUE` روی `users.national_code` (مایگریشن `0001`) و تبدیل خطای آن به `409 CONFLICT` در `register_user` (`app/routers/users.py`)؛ بررسی «وجود دارد؟» قبل از ثبت فقط برای جواب سریع‌تر است.

**قید پایگاه‌داده (خط آخر دفاع):** `UNIQUE (national_code)`؛ این خودِ سازوکار است.

**رفتار در Conflict:** خطای PostgreSQL `23505` (unique_violation) ← `409 CONFLICT` (پیام کلی؛ نمی‌گوید چه چیزی تکراری است)؛ با `Idempotency-Key` تکراری جواب اول برمی‌گردد.

**ترتیب قفل‌ها:** یک ردیف (ایندکس یکتا)؛ تراکنش دوم منتظر Commit اولی می‌ماند.

**تماس بیرونی داخل تراکنش:** ندارد.

**اجرای سبز پس از رفع:** https://github.com/iliahabibiyan/SE-lab-python/actions/runs/49240028559

**نتیجه با دو نمونه از سرویس:** [گزارش](reports/session-10.md)

## بخش بحرانی ۳: تنها یک ADMIN
Index یکتای جزئی `uq_users_one_admin` (مایگریشن `0013`) دومین ADMIN را در خود دیتابیس رد می‌کند. تست: `tests/test_roles_and_audit.py::test_the_database_allows_only_one_admin`.

## بخش بحرانی ۴: مسدود کردن در برابر تغییر مالک
قاعده‌ی «مالک حساب مسدود را تغییر نمی‌دهد» روی ردیفِ قفل‌شده‌ی حساب بررسی می‌شود (`set_account_status`)، پس اگر بانک هم‌زمان مسدود کند، درخواست مالک وضعیت تازه را می‌بیند. غیرفعال‌سازی پروفایل هم ردیف کاربر را قفل می‌کند.
