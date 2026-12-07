# گزارش جلسه ۹ — S1 (Customer & Account Management)

## ۱. سیاست ارتباط

لینک: [docs/resilience.md](../resilience.md)

## ۲. دو سناریوی خرابی

### سناریو ۱: S2 خاموش است
- **اجرا:**
  ```powershell
  docker compose stop s2
  Invoke-RestMethod -Method Get -Uri "http://localhost:8081/api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11" -Headers @{"X-Correlation-ID"="lab9-s2-down-read-01"}
  Invoke-RestMethod -Method Patch -Uri "http://localhost:8081/api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11/status" -Headers @{Authorization="Bearer <TOKEN>"; "X-Correlation-ID"="lab9-s2-down-patch-01"} -ContentType "application/json" -Body '{"status":"ACTIVE"}'
  ```
- **انتظار:** طبق جدول بخش ۵، خواندن حساب باید بدون وابستگی به S2 کار کند. برای تغییر وضعیت، در سند تمرین سناریوی «بستن حساب (`CLOSED`) با پاسخ `503`» مطرح شده است؛ اما در پیاده‌سازی فعلی S1 وضعیت‌های پشتیبانی‌شده `ACTIVE`، `INACTIVE` و `BLOCKED` هستند (بستن حساب و وضعیت `CLOSED` هنوز پیاده نشده است) و طبق `docs/resilience.md`، هنگام در دسترس نبودن S2 تغییر وضعیت ذخیره‌شده برگردانده نمی‌شود، هشدار `s2_unavailable` ثبت می‌شود و پاسخ `200 OK` برمی‌گردد.
- **مشاهده:**
  - درخواست `GET` با `200 OK` اطلاعات حساب (`status: BLOCKED`) را برگرداند.
  - درخواست `PATCH` وضعیت را به `ACTIVE` تغییر داد، رخداد را در `outbox` ثبت کرد، با `200 OK` پاسخ داد و لاگ‌های زیر ثبت شد (چون با خاموش شدن `s2` خطای DNS/اتصال در تلاش اول نزدیک به بودجه‌ی کل `LEDGER_TOTAL_MS=4000ms` طول کشید، حلقه پس از ۱ تلاش متوقف شد):
  ```json
  {"level": "INFO", "time": "2026-12-06T19:09:07.615176+00:00", "service": "S1-ACC", "correlation_id": "lab9-s2-down-read-01", "method": "GET", "path": "/api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11", "status": 200}
  {"level": "INFO", "service": "S1-ACC", "event": "account_status_changed", "account_id": "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11", "old_status": "BLOCKED", "new_status": "ACTIVE", "changed_by": "0192a7e4-0000-7000-8000-000000000003", "correlation_id": "lab9-s2-down-patch-01"}
  {"level": "INFO", "service": "S1-ACC", "event": "outbound_call", "target": "S2 PATCH /api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11/status", "attempt": 1, "result": "connection_error", "correlation_id": "lab9-s2-down-patch-01"}
  {"level": "WARNING", "service": "S1-ACC", "event": "s2_unavailable", "correlation_id": "lab9-s2-down-patch-01", "account_id": "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11", "error": "S2 PATCH /api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11/status failed after 1 attempt(s): connection_error"}
  {"level": "INFO", "time": "2026-12-06T19:09:23.465038+00:00", "service": "S1-ACC", "correlation_id": "lab9-s2-down-patch-01", "method": "PATCH", "path": "/api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11/status", "status": 200}
  ```
- **اصلاح:** لازم نشد (رفتار دقیقاً مطابق سیاست ثبت‌شده در `docs/resilience.md` بود).

### سناریو ۲: RabbitMQ خاموش است
- **اجرا:**
  ```powershell
  docker compose stop rabbitmq
  # ارسال PATCH /api/v1/accounts/0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11/status با بدنه {"status":"BLOCKED"}
  # بررسی جدول outbox در PostgreSQL (published_at IS NULL)
  docker compose start rabbitmq
  # بررسی مجدد جدول outbox و دریافت پیام در صف RabbitMQ (Get messages)
  ```
- **انتظار:** مسدودسازی حساب بدون خطا انجام شود، رخداد `AccountStatusChanged` در همان تراکنش در جدول `outbox` بماند (`published_at = NULL`) و پس از روشن شدن RabbitMQ توسط `OutboxRelay` منتشر شده و به صف برسد.
- **مشاهده:** درخواست `PATCH` در زمان خاموش بودن RabbitMQ با `200 OK` موفق شد و ردیف رخداد با `published_at = NULL` در `outbox` منتظر ماند (در لاگ `s1` هشدار `outbox_publish_failed` ثبت شد). بلافاصله پس از `docker compose start rabbitmq`، ردیف توسط `OutboxRelay` ارسال شد، `published_at` پر شد و پیام در صف متصل به `labbank.events` با کلید `account.AccountStatusChanged` مشاهده شد.
- **اصلاح:** لازم نشد.

## ۳. رخداد

- **نام رخداد و Routing key:** `AccountStatusChanged` روی Exchange پایدار `labbank.events` (از نوع `topic`) با Routing key برابر `account.AccountStatusChanged`.
- **یک پیام واقعی:**

```json
{
  "event_id": "01a24cc2-b83d-747c-85d3-623d40108293",
  "event_type": "AccountStatusChanged",
  "event_version": 1,
  "occurred_at": "2026-12-06T19:09:19.293Z",
  "producer": "S1-ACC",
  "correlation_id": "lab9-s2-down-patch-01",
  "aggregate_id": "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11",
  "data": {
    "account_id": "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11",
    "user_id": "0192a7e4-0000-7000-8000-000000000001",
    "old_status": "BLOCKED",
    "new_status": "ACTIVE"
  }
}
```

- **آزمون مخصوص تیم S1:** ابتدا یک صف آزمایشی در RabbitMQ به Exchange `labbank.events` با الگوی `account.AccountStatusChanged` متصل کردیم و سپس کانتینر `rabbitmq` را متوقف کردیم. با ارسال درخواست `PATCH /api/v1/accounts/{id}/status`، وضعیت حساب با `200 OK` تغییر کرد و رکورد رخداد در جدول `outbox` با `published_at = NULL` ثبت شد. پس از روشن کردن مجدد `rabbitmq`، رله‌ی پس‌زمینه (`OutboxRelay` با بازه‌ی `0.5s`) پیام را با `delivery_mode=2` و `message_id=event_id` منتشر کرد، `published_at` را پر کرد و پیام کامل در صف دریافت شد. همچنین اتمیک بودن ذخیره و Rollback در تست خودکار `tests/test_outbox.py` تأیید شده است.

## ۴. طراحی Idempotency

- **کدام Endpointها `Idempotency-Key` می‌پذیرند:** `POST /api/v1/accounts` (افتتاح حساب) و `POST /api/v1/users` (ثبت‌نام کاربر).
- **کلید کجا و تا کی ذخیره می‌شود:** در جدول `idempotency_keys` در پایگاه‌داده PostgreSQL با کلید اصلی مرکب `(scope, idempotency_key)` و ستون‌های `request_hash` (هش کلیددار HMAC-SHA256 از بدنه‌ی مرتب‌شده‌ی JSON با کلید امضا)، `status_code` و `response_body`. در نسخه‌ی فعلی پاک‌سازی خودکار (TTL) تعریف نشده و رکوردها به‌صورت پایدار (بیش از حداقل ۲۴ ساعتِ الزامی) نگهداری می‌شوند.
- **برخورد با دو درخواست هم‌زمان با یک کلید:**
  1. در `POST /api/v1/accounts` (`app/routers/accounts.py` خط `103`) ابتدا ردیف مالک حساب با `db.get(User, owner_id, with_for_update=True)` قفل می‌شود؛ بنابراین درخواست دوم منتظر اتمام تراکنش اول می‌ماند و بلافاصله بعد از آن در خط `108` (`find_saved_answer`) پاسخ اول را با هدر `Idempotent-Replay: true` دریافت می‌کند.
  2. علاوه بر قفل، ثبت رکورد حساب/کاربر و ردیف `IdempotencyKey` (`remember_answer`) در یک تراکنش واحد انجام می‌شود (`db.commit()`). اگر دو درخواست به‌طور هم‌زمان به مرحله‌ی ثبت برسند، قید یکتایی Primary Key مرکب `(scope, idempotency_key)` باعث بروز `IntegrityError` در درخواست دوم می‌شود؛ در بلوک `except IntegrityError` (`app/routers/accounts.py` خطوط `129-132` و `app/routers/users.py` خطوط `56-59`) تراکنش `rollback` شده و با فراخوانی مجدد `find_saved_answer` همان پاسخ اول برگردانده می‌شود (و اگر بدنه متفاوت باشد خطای `409` با کد `IDEMPOTENCY_KEY_REUSED` برمی‌گردد).

## ۵. جایی که Timeout یعنی «نمی‌دانم»

- **کدام فراخوانی:** فراخوانی همگام S1 به S2 در `HttpS2Client.account_created` (`POST /api/v1/accounts`) و `HttpS2Client.account_status_changed` (`PATCH /api/v1/accounts/{id}/status`) در `app/clients/s2_client.py`.
- **بعد از Timeout چه وضعیتی ذخیره می‌کنید:** تغییر اصلی (ایجاد حساب یا وضعیت جدید حساب) پیش از تماس با S2 در پایگاه‌داده S1 قطعی (`commit`) شده است و به دلیل Timeout برگردانده نمی‌شود. S1 تنها یک لاگ `WARNING` با `event: "s2_unavailable"` ثبت می‌کند (و در تغییر وضعیت، رخداد `AccountStatusChanged` نیز در همان تراکنش در جدول `outbox` ذخیره شده است).
- **چه کسی یا چه چیزی بعداً تکلیف را روشن می‌کند:** در `POST /api/v1/accounts` تکرار فراخوانی با همان `Idempotency-Key` (برابر `account.id`) ایمن است و در `PATCH .../status` بدنه مقدار مطلق (`{"active": true/false}`) است؛ بنابراین تلاش‌های بعدی (Retry در محدوده‌ی بودجه‌ی زمانی یا فراخوانی بعدی) و همچنین تحویل حداقل‌یک‌بار رخداد `AccountStatusChanged` توسط `OutboxRelay` وضعیت S2 و سایر مصرف‌کنندگان را همگام می‌کند.

## ۶. M8 (فقط S3 و S5)

این بخش مختص سرویس‌های S3 و S5 است و برای S1 کاربرد ندارد.
