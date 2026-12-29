# رخدادهای `AccountOpened` و `UserRegistered`

Exchange `labbank.events` (topic). قالب پاکت، ضمانت تحویل (حداقل یک‌بار، تکراری‌ها با `event_id`) و Outbox همان [account-status-changed.md](account-status-changed.md) است.

| رخداد | Routing key | چه زمانی | `data` | `aggregate_id` |
|---|---|---|---|---|
| `AccountOpened` | `account.AccountOpened` | افتتاح حساب | `account_id`، `user_id`، `account_type`، `currency`، `status` | حساب |
| `UserRegistered` | `account.UserRegistered` | ثبت‌نام | `user_id`، `status` | کاربر |

داده‌ی شخصی (نام، کد ملی، تماس) در هیچ رخدادی نیست. مصرف‌کننده‌ای که فقط تغییر وضعیت می‌خواهد به `account.AccountStatusChanged` Bind کند، نه `account.*`.
