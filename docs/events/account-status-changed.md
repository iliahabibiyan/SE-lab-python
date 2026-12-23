# رخداد `AccountStatusChanged`

| مورد | مقدار |
|---|---|
| منتشرکننده | `S1-ACC` |
| Exchange | `labbank.events` (نوع `topic`، پایدار) |
| Routing key | `account.AccountStatusChanged` |
| نسخه | `event_version: 1` |
| ضمانت تحویل | حداقل یک‌بار — مصرف‌کننده باید با `event_id` تکراری‌ها را نادیده بگیرد |
| پیام | پایدار (`delivery_mode=2`)، `message_id = event_id`، `content_type = application/json` |
| چه زمانی | هر بار وضعیت **یک حساب** واقعاً عوض شود (`PATCH /api/v1/accounts/{id}/status`، توسط مالک یا کارکنان). اگر وضعیت همان قبلی باشد رخدادی نیست |
| کد منتشرکننده | `app/events.py` (`add_event`، `OutboxRelay`) |
| تست | `tests/test_outbox.py` |

## مدل انتشار (Transactional Outbox)
رخداد در **همان تراکنش** تغییر وضعیت در جدول `outbox` نوشته می‌شود؛ یعنی تغییر بدون رخداد یا رخداد بدون تغییر نداریم. یک Relay داخل سرویس هر `OUTBOX_INTERVAL_SECONDS` (پیش‌فرض ۰٫۵ ثانیه) ردیف‌های `published_at IS NULL` را قدیمی‌ترین‌ها اول به RabbitMQ می‌فرستد و بعد از تأیید Broker (`confirm_delivery`) علامت می‌زند. بدون `RABBITMQ_URL` رخدادها در جدول می‌مانند.

## نمونه‌ی پیام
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

## فیلدهای `data`
| فیلد | نوع | توضیح |
|---|---|---|
| `account_id` | UUID | حساب |
| `user_id` | UUID | مالک |
| `old_status` | `ACTIVE` \| `INACTIVE` \| `BLOCKED` | وضعیت قبلی |
| `new_status` | `ACTIVE` \| `INACTIVE` \| `BLOCKED` | وضعیت جدید |

## مصرف‌کننده‌ها
هنوز مصرف‌کننده‌ی مشخصی ثبت نشده. هر تیمی که صف می‌سازد باید نامش را به این جدول اضافه کند (قالب نام صف: `<مصرف‌کننده>.<کاربرد>`).

## رخدادهای دیگر
تیم رخداد دیگری لازم ندیده است: ساخت حساب با تماس REST (تکرارشونده تا پاسخ) به S2 می‌رسد و سقف انتقال را S3 در `transfer-check` لحظه‌ای می‌خواند.
