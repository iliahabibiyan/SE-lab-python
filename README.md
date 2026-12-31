# S1 — Customer & Account Management (LabBank)

سرویس **S1 (ACC1-S)** پروژه‌ی LabBank: ثبت‌نام و ورود مشتری (JWT)، پروفایل، حساب بانکی با شبا، وضعیت و سقف انتقال هر حساب، و پیش‌بررسی انتقال برای S3.
**Python 3.12 · FastAPI · PostgreSQL · Alembic · RabbitMQ · React + Vite.** قرارداد API: [`openapi/account.yaml`](openapi/account.yaml).

| عضو تیم | شماره‌ی دانشجویی | GitHub |
|---|---|---|
| مسیح مهدوی‌نیا | ۴۰۳۳۱۴۲۸ | `masih-mn` |
| محمدرضا رضویان | ۴۰۳۳۱۰۶۵ | `mreza127` |
| ایلیا حبیبیان‌فرد | ۴۰۳۳۱۴۱۰ | `iliahabibiyan` |

برای فهمیدن سرویس از [`docs/system-reference.md`](docs/system-reference.md) (همه‌ی قاعده‌ها و حالت‌های خاص) و برای پیدا کردن فایل‌ها از [`docs/file-map.md`](docs/file-map.md) شروع کنید.

## اجرای سریع (Docker)
```bash
cp .env.example .env
docker compose up --build
```
`.env.example` یک `JWT_SECRET` مخصوص توسعه دارد؛ بیرون از توسعه مقدار تصادفی خودتان را بگذارید:
`python -c "import secrets; print(secrets.token_urlsafe(48))"`

| چه | آدرس |
|---|---|
| API | http://localhost:8081 |
| Swagger UI | http://localhost:8081/docs |
| فرانت‌اند (nginx) | http://localhost:8080 |
| RabbitMQ (رابط مدیریت؛ کاربر و رمز `labbank`) | http://localhost:15672 |
| Prometheus (فقط از همین دستگاه؛ `/targets` باید `s1` را UP نشان بدهد) | http://localhost:9090 |
| Grafana (بدون ورود؛ فقط از همین دستگاه؛ داشبورد «S1 (accounts and customers): RED») | http://localhost:3000 |
| PostgreSQL (فقط از همین دستگاه) | 127.0.0.1:5432 |

همراه S1، یک **Stub از S2** (Prism، ساخته‌شده از `docs/contracts/s2-ledger.openapi.yaml`) بالا می‌آید تا S1 تنها هم کار کند.
`docker compose down` داده را نگه می‌دارد؛ `docker compose down -v` پاک می‌کند. برای تست دو نمونه از سرویس: `docker compose --profile two-instances up -d` (نمونه‌ی دوم روی `9081`).

## داده‌ی دمو (`SEED_DATA=1`، پیش‌فرض Compose)
| چه | مقدار |
|---|---|
| ADMIN | کد ملی `1000000001` |
| OFFICER | کد ملی `1000000028` |
| کاربر ۱ (Ali) | `3740681241` |
| کاربر ۲ (Sara) | `6907366258` |
| رمز همه (فقط توسعه) | `Str0ng-pass1` |
| حساب ACTIVE | `0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11` — شبا `IR740990000000000000000001` |
| حساب BLOCKED | `0192a7e5-1c2d-7a90-8b33-4d6e9f0a1b22` — شبا `IR470990000000000000000002` |
| حساب ACTIVE دوم (Sara) | `0192a7e5-3e4f-7b12-9c55-6f8a1b2c3d33` — شبا `IR200990000000000000000003` |

سه نقش داریم: مشتری (`USER`)، مسئول بانک (`OFFICER`) و تنها یک `ADMIN`. ADMIN نقش `OFFICER` را از API یا تب Staff می‌دهد. قاعده‌ها: [`docs/access-control.md`](docs/access-control.md).

## برای تیم همسایه (S3)
| مورد | مقدار |
|---|---|
| Endpoint | `POST /api/v1/accounts/transfer-check` با `Authorization: Bearer <توکن مشتری>` |
| قرارداد | [`docs/contracts/s1-transfer-check.openapi.yaml`](docs/contracts/s1-transfer-check.openapi.yaml) (نسخه‌ی `1.2.0`) |
| پورت | `8081` بعد از `docker compose up --build -d` |
| شناسه‌های Seed | جدول داده‌ی دمو بالا؛ توکن با `POST /api/v1/auth/login` گرفته می‌شود |
| تست‌ها | `tests/test_transfer_check.py` (موفق و خطا) |

ترتیب بررسی: توکن نامعتبر ← `401`؛ مبدأ ناموجود یا مال دیگری ← `404`؛ مقصد ناموجود ← `200` با `destination.found=false`.

## اجرا بدون Docker
```bash
docker compose up -d db
python -m venv .venv && . .venv/bin/activate        # ویندوز: .venv\Scripts\activate
pip install -r requirements-dev.txt
JWT_SECRET=<حداقل-۱۶-کاراکتر> python -m uvicorn main:app --port 8081
```

## فرانت‌اند
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 ؛ /api، /health و /ready به 8081 فرستاده می‌شوند
npm run gen:api    # بعد از تغییر قرارداد، src/api/schema.d.ts را دوباره بسازید
npm test           # تست کامپوننت (Vitest + Testing Library)
```

## تست
```bash
pip install -r requirements-dev.txt
pytest                                   # همه‌ی تست‌ها
pytest tests/test_login.py::test_login_success_returns_jwt -v   # یک تست
pytest --cov --cov-report=term-missing   # پوشش (خط و شاخه)
pytest -m postgres                       # فقط تست‌های روی PostgreSQL واقعی (Testcontainers؛ Docker لازم است)
pytest -m "not postgres"                 # بقیه (روی SQLite موقت)
```
`tests/test_contract_conformance.py` پاسخ‌ها را با `openapi/account.yaml` می‌سنجد. درخواست‌های Bruno در `tests-api/` هستند (پوشه را در Bruno باز کنید، محیط `local`، Run Collection).

## تنظیمات (متغیرهای محیطی)
| متغیر | پیش‌فرض | معنی |
|---|---|---|
| `DATABASE_URL` | PostgreSQL محلی | اتصال دیتابیس |
| `JWT_SECRET` | مقدار توسعه در `.env.example` | کلید امضا، حداقل ۳۲ کاراکتر |
| `MIN_CUSTOMER_AGE` | 18 | حداقل سن مشتری |
| `MAX_BODY_BYTES` | 65536 | سقف بدنه‌ی درخواست (`413`) |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | 15 / 7 | عمر توکن‌ها |
| `MAX_FAILED_LOGIN_ATTEMPTS` / `LOGIN_LOCK_MINUTES` | 5 / 15 | قفل ورود |
| `MAX_ACCOUNTS_PER_USER` | 5 | حداکثر حساب **فعال** هر کاربر |
| `MAX_PASSWORD_IN_FLIGHT` | 2 | درخواست‌های هم‌زمان ورود و ثبت‌نام (صف جدا) |
| `TRUSTED_PROXIES` | خالی | پروکسی‌هایی که `X-Real-IP` آن‌ها پذیرفته می‌شود |
| `IDEMPOTENCY_KEY_HOURS` | 24 | عمر کلیدهای `Idempotency-Key` |
| `S2_RETRY_INTERVAL_SECONDS` | 5 | فاصله‌ی دور ارسال دوباره به S2 |
| `BCRYPT_ROUNDS` | 12 | هزینه‌ی هش رمز |
| `CORS_ORIGINS` | سرور توسعه‌ی Vite | مبدأهای مجاز مرورگر |
| `SEED_DATA` | 1 در Compose | ساخت داده‌ی دمو |
| `S2_BASE_URL` | `http://s2:8082` (Stub) | آدرس S2؛ خالی یعنی S2 خبر نمی‌شود |
| `S1_TO_S2_SERVICE_TOKEN` | مقدار آزمایشی برای Stub | توکن سرویس S1 برای S2؛ روی Staging لازم است و مقدارش در Git نمی‌آید |
| `LEDGER_TIMEOUT_MS` / `LEDGER_TOTAL_MS` | 1000 / 4000 | زمان یک تلاش و کل تلاش‌ها برای S2 |
| `RABBITMQ_URL` | در Compose تنظیم است | آدرس RabbitMQ؛ خالی یعنی رخدادها در `outbox` می‌مانند |
| `RABBITMQ_TIMEOUT_MS` / `OUTBOX_INTERVAL_SECONDS` | 2000 / 0.5 | Timeout Broker و فاصله‌ی دور Relay |
| `LOG_LEVEL` | INFO | سطح لاگ |
| `S1_PORT`، `FRONTEND_PORT`، `DB_HOST_PORT`، `RABBITMQ_PORT`، `RABBITMQ_UI_PORT` | 8081، 8080، 5432، 5672، 15672 | پورت‌های منتشرشده (فقط Compose) |

## مایگریشن دیتابیس
مایگریشن‌ها در `alembic/versions` هستند (`0001` تا `0017`) و سرویس هنگام شروع `alembic upgrade head` را اجرا می‌کند.
```bash
alembic upgrade head
alembic revision -m "add something" --rev-id 0018     # نسخه‌ی بعدی؛ upgrade() و downgrade() را بنویسید
alembic downgrade -1
```
مایگریشن مرج‌شده هرگز ویرایش نمی‌شود. بعد از مرج، هش فایل جدید را به `FROZEN` در `tests/test_migrations.py` اضافه کنید:
`python -c "import hashlib,pathlib; p=pathlib.Path('alembic/versions/0018_<name>.py'); print(hashlib.sha256(p.read_text(encoding='utf-8').replace('\r\n','\n').strip().encode()).hexdigest())"`

## متریک و داشبورد (جلسه ۱۱)
`GET /metrics` (روی پورت سرویس، نه از راه nginx) یک Histogram به نام `http_request_duration_seconds` با برچسب‌های `method`، `route` (الگوی مسیر، مثل `/api/v1/accounts/{account_id}`) و `status` می‌دهد؛ نرخ، خطا و زمان پاسخ از همین یکی به دست می‌آیند. Prometheus آن را هر ۵ ثانیه می‌خواند و Grafana داشبورد `docs/dashboards/s1-red-dashboard.json` را نشان می‌دهد. سرویس با یک Worker اجرا می‌شود؛ با چند Worker باید `PROMETHEUS_MULTIPROC_DIR` را روشن کرد. نتیجه‌ی اندازه‌گیری‌ها: [`docs/performance.md`](docs/performance.md).

**محدودیت هم‌زمانی:** بیش از `MAX_IN_FLIGHT` درخواست (پیش‌فرض ۴؛ اندازه‌گیری شده، `docs/performance.md`) هم‌زمان وارد برنامه نمی‌شود. درخواست اضافه تا `MAX_QUEUE_WAIT_SECONDS` (پیش‌فرض ۰٫۵) منتظر می‌ماند و بعد `503` با `Retry-After: 1` می‌گیرد (`http_requests_rejected_total`). `/health`، `/ready` و `/metrics` شمرده نمی‌شوند. دلیلش در `docs/performance.md` است؛ مقداری که از ظرفیت Pool بیشتر باشد در شروع سرویس رد می‌شود.

## رخدادها
S1 رخداد `AccountStatusChanged` را وقتی وضعیت یک حساب عوض می‌شود با الگوی Transactional Outbox روی Exchange پایدار `labbank.events` (کلید `account.AccountStatusChanged`) منتشر می‌کند. جزئیات: [`docs/events/account-status-changed.md`](docs/events/account-status-changed.md).

## CI و انتشار
- `.github/workflows/ci.yml` روی هر PR: `backend` (ruff، تست روی SQLite و PostgreSQL واقعی، پوشش، ساخت Image)، `frontend` (eslint، تست، build، به‌روز بودن تایپ‌های API) و `contract` (redocly lint)؛ و `perf-smoke` (آزمون بار کوچک).
- `.github/workflows/security.yml`: `secrets` (gitleaks روی کل تاریخچه) و `dependencies` (`pip-audit` و `npm audit`). جزئیات: [`docs/security.md`](docs/security.md).
- پیش از PR: `ruff check . && ruff format --check . && pytest`.
- انتشار: `version` را در `main.py` عوض کنید، مرج کنید، سپس `git tag vX.Y.Z && git push origin vX.Y.Z`. `release.yml` Image را یک‌بار می‌سازد و روی `ghcr.io/<owner>/labbank-account:X.Y.Z` می‌گذارد؛ Digest در خلاصه‌ی اجرا است. سپس خط `ACCOUNT_IMAGE` را با PR در `labbank-platform` عوض کنید.

## ساختار مخزن
```
app/               کد سرویس (routers، clients، events، models، schemas، …)
alembic/           مایگریشن‌ها
openapi/           قرارداد API خود S1 (account.yaml)
docs/              مستندات (system-overview، user-stories، ADR، رخدادها، گزارش‌ها، قراردادهای همسایه)
tests/             تست‌های pytest (tests/postgres روی PostgreSQL واقعی)
tests-api/         درخواست‌های Bruno
frontend/          React + Vite + TypeScript (+ Dockerfile و nginx.conf)
monitoring/        تنظیم Prometheus و Grafana (جلسه ۱۱)
perf/              داده و اسکریپت‌های تست بار با k6 (جلسه ۱۱)
scripts/           ابزار کمکی (verify_health.py)
.github/           CI، Release، قالب PR، CODEOWNERS
```
مستندات: [`docs/README.md`](docs/README.md).
