# ارتباط S1 با بقیه‌ی سرویس‌ها

S1 (حساب و مشتری، پورت `8081`) مرجع رسمی مشتری‌ها و حساب‌هاست. شش سرویس LabBank هر کدام پایگاه‌داده‌ی جدا دارند و فقط با REST یا رخداد حرف می‌زنند.

```mermaid
flowchart LR
    FE[Frontend :8080] -->|/api، توکن JWT| S1[S1 حساب و مشتری :8081]
    S3[S3 هماهنگی پرداخت :8083] -->|POST transfer-check + توکن مشتری| S1
    S1 -->|POST accounts و PATCH status| S2
    S1 -. رخداد AccountStatusChanged .-> MQ[(RabbitMQ labbank.events)]
    S6[S6 تطبیق] -. ارتباط مستقیم ندارد .- S1
    S4[S4 ریسک] -. ارتباط مستقیم ندارد .- S1
    S5[S5 تسویه] -. ارتباط مستقیم ندارد .- S1
```

خط‌چین یعنی ناهمگام یا پیاده‌نشده.

## ۱. چیزهایی که S1 به دیگران می‌دهد (S1 = Provider)

| مصرف‌کننده | Endpoint | احراز هویت | قرارداد | کاربرد |
|---|---|---|---|---|
| **S3** (پرداخت) | `POST /api/v1/accounts/transfer-check` | سرآیند `Authorization: Bearer <توکن مشتری>` که S3 فقط عبور می‌دهد | `docs/contracts/s1-transfer-check.openapi.yaml` (نسخه‌ی `1.2.0`) | قبل از جابه‌جایی پول: آیا مبدأ وجود دارد، متعلق به همین مشتری و فعال است، سقفش چقدر است، و مقصد (فقط اگر شبای LabBank با کد `099` باشد) وجود دارد و فعال است؟ |
| هر صداکننده‌ای با توکن کاربر (امروز هیچ سرویسی صدایش نمی‌زند) | `GET /api/v1/accounts/{account_id}` | JWT (فقط مالک و کارکنان؛ بدون توکن `401`، مشتری برای حساب دیگران `404`) | `openapi/account.yaml` | شناسه‌ی مالک، شبا، وضعیت، نوع و ارز حساب |
| فرانت | همه‌ی `/api/v1/*` | JWT | `openapi/account.yaml` | رابط کاربری (از طریق nginx روی `/api`) |
| همه | `GET /health`، `GET /ready` | ندارد | GEN-10 | سلامت و آمادگی (پایگاه‌داده) |

بدنه‌ی درخواست: `{"source_sheba": "IR…", "destination_sheba": "IR…"}`؛ پاسخ: `{source:{account_id, owner_id, active, limit:{amount,currency}}, destination:{found, account_id, active}}`. `owner_id` همیشه شناسه‌ی مالک واقعی حساب مبدأ از دیتابیس S1 است (نسخه‌ی قرارداد ۱٫۱٫۰).

**تماس‌های S1 به S2 در پس‌زمینه‌اند:** پاسخ کاربر منتظر S2 نمی‌ماند ([resilience.md](resilience.md)).

**رخدادهای S1:** `AccountStatusChanged`، `AccountOpened`، `UserRegistered` ([events/](events/)).

**۵۰۳ زیر بار:** وقتی سرویس پر است (بیش از ۴ درخواست هم‌زمان و بیش از ۰٫۵ ثانیه انتظار) هر endpoint، از جمله `transfer-check`، `503 SERVICE_UNAVAILABLE` با `Retry-After: 1` می‌دهد. درخواست اجرا نشده و S3 باید آن را تکرارپذیر بداند.

**ترتیب بررسی در transfer-check (مهم):** توکن نامعتبر ← `401`؛ مبدأ ناموجود یا متعلق به مشتری دیگر ← `404`؛ مقصد ناموجود ← `200` با `destination.found=false` (خطا نیست). `active` یعنی هم حساب و هم مالکش `ACTIVE` باشند.

## ۲. چیزهایی که S1 از دیگران می‌خواهد (S1 = Consumer)

| مقصد | Endpoint | زمان | رفتار در خرابی | قرارداد |
|---|---|---|---|---|
| **S2** | `POST /api/v1/accounts` با بدنه‌ی `{account_id}` و `Idempotency-Key = شناسه‌ی حساب`، پاسخ `204` | بعد از Commit افتتاح حساب | حداکثر ۳ تلاش؛ Timeout هر تلاش ۱ ثانیه، کل ۴ ثانیه (`LEDGER_TIMEOUT_MS`، `LEDGER_TOTAL_MS`)؛ فقط برای Timeout، خطای اتصال، `429/502/503/504`. اگر شکست بخورد لاگ `s2_unavailable` می‌نویسد، باز هم `201` می‌دهد و بعداً دوباره می‌فرستد (`s2_pending`) | `docs/contracts/s2-account-created.openapi.yaml` |
| **S2** | `PATCH /api/v1/accounts/{id}/status` با بدنه‌ی `{"active": true/false}` | بعد از Commit تغییر وضعیت حساب | مثل بالا؛ مقدار مطلق است پس تکرارش بی‌خطر است و تا جواب S2 تکرار می‌شود | `docs/contracts/s2-account-status-changed.openapi.yaml` |
| **RabbitMQ** | Exchange پایدار `labbank.events` (topic)، کلید `account.AccountStatusChanged` | رخداد در همان تراکنش تغییر وضعیت در جدول `outbox` نوشته می‌شود و Relay هر ۰٫۵ ثانیه می‌فرستد | رخداد در `outbox` می‌ماند تا Broker برگردد؛ تحویل «حداقل یک‌بار» است | `docs/events/account-status-changed.md` |

`docs/contracts/s2-ledger.openapi.yaml` فقط ترکیب دو قرارداد بالا در یک فایل است تا Stub (Prism) در Docker Compose هر دو را جواب دهد.

## ۳. سرویس‌هایی که ارتباط مستقیم ندارند
- **S4 (ریسک):** مستقیم با S1 حرف نمی‌زند؛ اطلاعات حساب را از S3 می‌گیرد.
- **S5 (تسویه):** ندارد.
- **S6 (تطبیق):** در `env/reconciliation.env` پلتفرم هیچ آدرسی برای S1 نیست (فقط S2، S3 و S5).

## ۴. مسیر یک انتقال از دید S1
۱) مشتری لاگین می‌کند و از S1 توکن می‌گیرد ← ۲) درخواست انتقال را به S3 می‌دهد ← ۳) S3 با همان توکن `transfer-check` را روی S1 صدا می‌زند ← ۴) S1 جواب «مبدأ/مقصد/سقف» می‌دهد ← ۵) S3 با S4، S2 و S5 ادامه می‌دهد؛ S1 دیگر نقشی ندارد.

## ۵. تنظیمات مربوط (پلتفرم و سرویس)
| کجا | متغیر | مقدار / توضیح |
|---|---|---|
| S1 | `S2_BASE_URL` | `http://s2:8082` (Stub) در Compose؛ `http://ledger:8082` روی Staging؛ خالی یعنی S2 خبر نمی‌شود |
| S1 | `RABBITMQ_URL` | در Compose خودمان و در `env/common.env` پلتفرم تنظیم است |
| S1 و S2 | `S1_TO_S2_SERVICE_TOKEN` | احراز سرویس در دو تماس S1 به S2 (`Authorization: Bearer`)؛ مقدارش فقط در تنظیمات امن محیط. S2 بدون آن `401` می‌دهد |
| پلتفرم `env/payment.env` | `ACCOUNT_URL`، `NEIGHBOR_BASE_URL` | `http://account:8081/api/v1` و `http://account:8081` ← S3 از همین‌ها S1 را صدا می‌زند |
| پلتفرم `env/account.env` | `S2_BASE_URL`، `JWT_SECRET`، `SEED_DATA=1` | تنظیمات S1 روی Staging |
| پلتفرم `versions.env` | `ACCOUNT_IMAGE` | نسخه‌ی مستقر؛ عقب‌تر از `main` (کد `main`: `0.12.0`) |

## ۶. ریسک‌های ارتباطی
1. **تحویل به S2 «حداقل یک‌بار» است:** اطلاع ساخت و وضعیت حساب گم نمی‌شود، ولی ممکن است دیر برسد (وقتی S2 خاموش بوده، تا چند دقیقه) یا تکرار شود. در آن فاصله S2 حساب را نمی‌شناسد یا وضعیت قبلی را دارد.
2. **رخداد فقط برای حساب است:** تغییر وضعیت *کاربر* و تغییر سقف رخدادی ندارند. S3 هر دو را در `transfer-check` لحظه‌ای می‌بیند، پس تیم رخداد دیگری لازم ندیده است.
3. **توکن روی Staging:** تا وقتی S2 هش توکن S1 را از `S1_TO_S2_SERVICE_TOKEN` نسازد، تماس‌ها `401` می‌گیرند و در `s2_pending` می‌مانند.
4. **تست سرتاسری M7 پلتفرم** (ورود در S1 و انتقال در S3) فعلاً فقط هشدار می‌دهد و مرج را متوقف نمی‌کند.
