# دیاگرام‌های توالی S1

## ۱. ثبت‌نام (US1)
```mermaid
sequenceDiagram
    actor U as مهمان
    participant FE as Frontend
    participant S1 as S1 (users router)
    participant DB as PostgreSQL
    U->>FE: پر کردن فرم ثبت‌نام
    FE->>S1: POST /api/v1/users + Idempotency-Key
    S1->>S1: اعتبارسنجی و نرمال‌سازی (Schema)
    S1->>DB: کلید ایدمپوتنسی قبلاً هست؟
    alt کلید هست و بدنه یکی است
        S1-->>FE: 201 همان پاسخ اول + Idempotent-Replay
    else کد ملی تکراری
        S1-->>FE: 409 CONFLICT
    else جدید
        S1->>DB: INSERT users (رمز bcrypt) + idempotency_keys در یک تراکنش
        S1-->>FE: 201 UserResponse
    end
```

## ۲. ورود (US2)
```mermaid
sequenceDiagram
    participant C as Client
    participant S1 as S1 (auth router)
    participant DB as PostgreSQL
    C->>S1: POST /api/v1/auth/login {national_code, password}
    S1->>DB: خواندن کاربر
    alt قفل است (کاربر یا کد ثبت‌نشده)
        S1-->>C: 429 + Retry-After
    else رمز غلط یا کاربر ناموجود
        S1->>DB: شمارنده‌ها +1 (۵ برای نشانی و کد، ۵۰ برای کد؛ قفل ۱۵ دقیقه‌ای)
        S1-->>C: 401 UNAUTHORIZED
    else رمز درست ولی غیر ACTIVE
        S1-->>C: 403 FORBIDDEN
    else موفق
        S1-->>C: 200 access_token + refresh_token
    end
```

## ۳. افتتاح حساب و اطلاع به S2 (US6)
```mermaid
sequenceDiagram
    actor U as مشتری یا کارمند
    participant S1
    participant DB as PostgreSQL
    participant S2 as S2 دفترکل
    U->>S1: POST /api/v1/accounts {user_id, account_type} + توکن
    S1->>DB: قفل ردیف مالک (SELECT FOR UPDATE)
    S1->>DB: مالک ACTIVE است؟ کمتر از ۵ حساب فعال دارد؟
    S1->>DB: INSERT accounts (شبای تولیدشده) + INSERT s2_pending + COMMIT
    S1-->>U: 201 AccountResponse
    Note over S1,S2: درخواست کاربر منتظر S2 نمی‌ماند
    S1->>S1: بیدار کردن Relay
    S1->>S2: (پس‌زمینه) POST /api/v1/accounts {account_id} (Idempotency-Key=account_id)
    alt S2 جواب داد
        S1->>DB: حذف ردیف s2_pending
    else S2 جواب نداد
        S1->>S1: Relay بعداً دوباره می‌فرستد
    else S2 برای همیشه رد کرد
        S1->>DB: failed_at و last_error
    end
```

## ۴. تغییر وضعیت حساب و رخداد (US8)
```mermaid
sequenceDiagram
    actor K as کارمند یا مالک حساب
    participant S1
    participant DB as PostgreSQL
    participant R as Outbox Relay
    participant MQ as RabbitMQ
    participant S2
    K->>S1: PATCH /api/v1/accounts/{id}/status
    S1->>DB: قفل مالک و حساب؛ UPDATE status + INSERT outbox, audit_log, s2_pending (یک تراکنش)
    S1-->>K: 200 AccountResponse
    S1->>S2: (پس‌زمینه) PATCH /api/v1/accounts/{id}/status {active}
    loop هر ۰٫۵ ثانیه
        R->>DB: رخدادهای منتشرنشده
        R->>MQ: publish account.AccountStatusChanged
        MQ-->>R: confirm
        R->>DB: published_at = now
    end
```

## ۵. پیش‌بررسی انتقال برای S3
```mermaid
sequenceDiagram
    participant S3
    participant S1
    participant DB as PostgreSQL
    S3->>S1: POST /api/v1/accounts/transfer-check + Bearer توکن مشتری
    alt توکن نامعتبر
        S1-->>S3: 401
    else توکن درست
        S1->>DB: حساب مبدأ با شبا
        alt مبدأ نیست یا مال دیگری است
            S1-->>S3: 404
        else
            S1->>DB: مقصد (فقط اگر کد بانک 099 باشد)
            S1-->>S3: 200 {source:{account_id, owner_id, active, limit}, destination:{found, account_id, active}}
        end
    end
```
