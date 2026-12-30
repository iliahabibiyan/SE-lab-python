# نقشه‌ی فایل‌های مخزن

رفتار سیستم: [system-reference.md](system-reference.md).

## «فلان کار کجاست؟»

| دنبال چه هستید | فایل |
|---|---|
| قواعد کد ملی، موبایل، کد پستی | `app/validators.py` |
| شکل ورودی و خروجی‌ها | `app/schemas.py`، `app/auth_schemas.py` |
| ورود و تمدید توکن | `app/routers/auth.py` |
| قفل ورود (نشانی و کد ملی) | `app/lockout.py` |
| ساخت و بررسی توکن | `app/tokens.py`؛ پیدا کردن کاربر توکن: `app/dependencies.py` |
| چه کسی چه کاری می‌تواند | `app/permissions.py` |
| ثبت‌نام، پروفایل، وضعیت و نقش کاربر | `app/routers/users.py` |
| حساب، وضعیت حساب، سقف انتقال | `app/routers/accounts.py` |
| سقف ۵ حساب | `count_active_accounts` در `app/routers/accounts.py` |
| ساخت و بررسی شبا | `app/iban.py` |
| `transfer-check` | `app/routers/transfer_check.py` |
| تماس با S2 و توکن سرویس | `app/clients/s2_client.py` |
| ارسال دوباره به S2 و حفظ ترتیب | `app/s2_sync.py` |
| انتشار رخداد | `app/events.py` |
| Idempotency | `app/idempotency.py` |
| قالب خطاها | `app/errors.py` |
| پاسخ 503 زیر بار | `app/admission.py` |
| سقف حجم درخواست (413) | `app/body_limit.py` |
| لاگ و Correlation ID | `app/middleware.py` |
| Audit | `app/audit.py`؛ خواندنش: `app/routers/audit_log.py` |
| خروج، تمدید توکن | `app/routers/auth.py` |
| تغییر رمز | `change_own_password` در `app/routers/users.py` |
| مقدار پیش‌فرض سقف انتقال، ستون‌های جدول‌ها | `app/models.py` |
| کاربرهای دمو | `app/seed.py` |
| سرآیندهای امنیتی فرانت | `frontend/nginx.conf` |

## مسیر یک درخواست

`main.py` (Middleware ها) ← `app/routers/…` ← `app/dependencies.py` (هویت) ← `app/permissions.py` (مجوز) ← `app/schemas.py` (ورودی) ← `app/models.py` (دیتابیس).

## ریشه

| فایل | چیست |
|---|---|
| `main.py` | نقطه‌ی شروع: ساخت برنامه، Middleware ها، مسیرها، `/health` `/ready` `/metrics`، نسخه، شروع مایگریشن و نخ‌های پشت صحنه |
| `requirements.txt` / `requirements-dev.txt` | وابستگی اجرا / وابستگی تست و ابزار |
| `Dockerfile` | Image دو مرحله‌ای سرویس، با کاربر غیر root |
| `.dockerignore` | چیزهایی که داخل Build نمی‌روند |
| `compose.yaml` | اجرای محلی: دیتابیس، RabbitMQ، Stub سرویس S2، S1، فرانت، Prometheus، Grafana، k6 |
| `.env.example` | نمونه‌ی متغیرهای محیطی (`.env` هرگز Commit نمی‌شود) |
| `alembic.ini` | تنظیم دستورهای `alembic` از خط فرمان |
| `pytest.ini` / `.coveragerc` / `ruff.toml` | تنظیم تست / پوشش / Lint و فرمت |
| `.redocly.yaml` | قواعد Lint قرارداد OpenAPI |
| `.gitleaksignore` | شش هشدار اشتباه gitleaks (توکن‌های نمونه) |
| `.gitignore` / `.gitattributes` | فایل‌های نادیده / پایان خط LF |
| `README.md` | معرفی، اجرا، تنظیمات، انتشار |
| `BUG_FIXED_SESSION06.md` | اشاره به گزارش رفع باگ جلسه ۶ |

## `app/` — کد سرویس

| فایل | کار |
|---|---|
| `__init__.py` و `clients/__init__.py` و `routers/__init__.py` | پوشه را Package پایتون می‌کنند |
| `admission.py` | حداکثر ۴ درخواست هم‌زمان؛ بقیه منتظر یا `503` |
| `routers/audit_log.py` | خواندن Audit برای ADMIN |
| `audit.py` | ثبت «چه کسی، چه چیزی، چرا» در همان تراکنش |
| `auth_schemas.py` | ورودی و خروجی ورود و تمدید |
| `body_limit.py` | `413` برای بدنه‌ی بزرگ |
| `cleanup.py` | هر ساعت کلیدهای Idempotency، تلاش‌های ورود و رخدادهای منتشرشده‌ی قدیمی را پاک می‌کند |
| `clients/s2_client.py` | تماس HTTP با S2 با Timeout، Retry و توکن |
| `database.py` | اتصال دیتابیس، Pool پانزده‌تایی، اجرای مایگریشن |
| `dependencies.py` | کاربر توکن، `401` یکسان، بررسی نقش |
| `errors.py` | خطای Problem Details و مدیریت همه‌ی استثناها |
| `events.py` | Outbox و Relay به RabbitMQ |
| `iban.py` | شبا: ساخت، رقم کنترل، کد بانک |
| `idempotency.py` | ذخیره و تکرار پاسخ با `Idempotency-Key` |
| `lockout.py` | قفل ورود |
| `metrics.py` | Histogram و شمارنده برای Prometheus |
| `middleware.py` | Correlation ID و لاگ JSON |
| `models.py` | جدول‌ها (SQLAlchemy) |
| `permissions.py` | نقش‌ها و قواعد دسترسی و وضعیت |
| `routers/auth.py` | `login`، `refresh`، `me` |
| `routers/users.py` | ثبت‌نام، جستجو، پروفایل، وضعیت، نقش، غیرفعال‌سازی |
| `routers/accounts.py` | حساب، وضعیت، سقف |
| `routers/transfer_check.py` | پیش‌بررسی انتقال برای S3 |
| `s2_sync.py` | هیچ اطلاعی به S2 گم یا جابه‌جا نشود |
| `schemas.py` | ورودی‌ها و خروجی‌ها و اعتبارسنجی |
| `security.py` | هش و بررسی رمز (bcrypt) |
| `seed.py` | داده‌ی دمو |
| `tokens.py` | ساخت و باز کردن JWT |
| `utils.py` | UUID v7 و زمان UTC |
| `validators.py` | نرمال‌سازی و قواعد ایرانی |

## `alembic/` — مایگریشن‌ها
`env.py` اتصال Alembic، `script.py.mako` قالب فایل تازه. در `versions/`:

| فایل | تغییر |
|---|---|
| `0001` تا `0004` | جدول کاربر؛ رمز؛ قفل ورود؛ نقش |
| `0005` | جدول حساب |
| `0006` | `token_version` برای ابطال توکن |
| `0007` | Index مالک حساب |
| `0008`، `0009` | نوع حساب؛ سقف انتقال |
| `0010` | کلیدهای Idempotency |
| `0011` | ارز حساب |
| `0012` | `outbox` |
| `0013` | سه نقش، تنها یک ADMIN، `audit_log` |
| `0014` | `login_attempts` |
| `0015`، `0016` | `s2_pending`؛ یک فرستنده برای هر حساب |
| `0018` | چرخش Refresh Token؛ موبایل یکتا |
| `0017` | ردشده‌ها در `s2_pending`؛ `claimed_until` در `outbox` |

فایل مرج‌شده هرگز ویرایش نمی‌شود؛ `tests/test_migrations.py` هش‌ها را نگه می‌دارد.

## `frontend/`

| فایل | کار |
|---|---|
| `Dockerfile`، `nginx.conf` | Build و سرو با nginx؛ پروکسی `/api`، سرآیندها، لاگ |
| `package.json`، `package-lock.json` | وابستگی و دستورها |
| `vite.config.ts`، `tsconfig*.json`، `eslint.config.js`، `index.html`، `public/`، `README.md` | تنظیم ابزارها و صفحه‌ی پایه |
| `src/main.tsx`، `src/App.tsx` | شروع؛ صفحه‌ی اصلی، نشست و تب‌ها |
| `src/styles.css`، `src/index.css` | ظاهر |
| `src/api/client.ts` | تنها راه صدا زدن بک‌اند |
| `src/api/schema.d.ts` | Type ها، **تولیدشده** از قرارداد (`npm run gen:api`)؛ دستی ویرایش نمی‌شود |
| `src/api/auth.ts`، `users.ts`، `accounts.ts`، `management.ts` | تماس‌های ورود، کاربر، حساب، کارهای کارکنان |
| `src/api/session.ts` | خواندن شناسه و انقضا از توکن |
| `src/api/result.ts`، `problem.ts` | تبدیل پاسخ و خطا به حالت‌های صفحه |
| `src/api/idempotency.ts`، `money.ts` | کلید تکرار امن؛ نمایش مبلغ |
| `src/hooks/useCursorList.ts` | فهرست صفحه‌به‌صفحه |
| `src/test/setup.ts` | آماده‌سازی تست‌ها |
| `*.test.ts(x)` | تست همان فایل هم‌نام |

کامپوننت‌ها (`src/components/`): `LoginForm`، `RegisterForm`، `ProfileView`، `DeactivateProfile`، `ChangePassword`، `OpenAccountForm`، `AccountList`، `AccountRows`، `AccountDetails`، `OwnAccountStatus`، `ShebaSearch`، `StaffConsole` (جستجوی کارمند)، `UserPanel` (کاربر پیداشده)، `AdminUserTools` (نقش و تماس)، `AccountAdminRow` (وضعیت و سقف)، `SessionWatch` (هشدار پایان نشست)، `ServiceStatus`، `StatusBadge`، `ProblemNotice`، `Field`.

## `tests/`

| فایل | چه چیزی را می‌سنجد |
|---|---|
| `conftest.py`، `helpers.py`، `fake_s2.py`، `contract_helpers.py` | دیتابیس تست؛ کمک‌ها؛ S2 جعلی؛ مقایسه با قرارداد |
| `test_register_user`، `test_validators`، `test_normalization`، `test_security` | ثبت‌نام، قواعد، نرمال‌سازی، هش |
| `test_login`، `test_login_lockout`، `test_refresh_token`، `test_tokens`، `test_token_contract`، `test_token_revocation`، `test_auth_dependency` | ورود، قفل، توکن و ابطال |
| `test_get_user`، `test_search_users`، `test_update_user`، `test_user_update_schema`، `test_users_integration`، `test_staff_view_users`، `test_access_control` | پروفایل، جستجو، دسترسی |
| `test_user_status`، `test_deactivate`، `test_roles_and_audit`، `test_account_security` | وضعیت کاربر، غیرفعال‌سازی، نقش و Audit |
| `test_create_account`، `test_account_type`، `test_accounts_schema`، `test_account_limit`، `test_account_cap` | افتتاح، نوع، جدول، سقف ۵ |
| `test_get_account`، `test_account_inquiry`، `test_account_status`، `test_transfer_limit`، `test_transfer_check`، `test_iban` | دیدن، وضعیت، سقف، انتقال، شبا |
| `test_s2_client`، `test_s2_resilience`، `test_s2_sync`، `test_account_created_notification`، `test_outbox` | S2 و رخداد |
| `test_idempotency`، `test_cleanup`، `test_migrations`، `test_contract_conformance` | تکرار امن، پاک‌سازی، مایگریشن، قرارداد |
| `test_creation_events`، `test_health`، `test_unexpected_errors`، `test_metrics`، `test_admission` | سلامت، خطای 500، متریک، سقف هم‌زمانی |
| `test_attacks` | آزمون‌های حمله (جلسه ۱۲) |
| `postgres/` | هم‌زمانی و دیتابیس روی PostgreSQL واقعی (Docker لازم) |

## بقیه‌ی پوشه‌ها

| مسیر | چیست |
|---|---|
| `openapi/account.yaml` | قرارداد رسمی API خود S1 |
| `tests-api/` | درخواست‌های Bruno به تفکیک موضوع؛ `environments/local.bru` آدرس محلی |
| `monitoring/prometheus.yml`، `monitoring/grafana/provisioning/` | خواندن متریک و معرفی داشبورد به Grafana |
| `perf/seed.sql`، `seed-ci.sql`، `make_pairs.py` | داده‌ی آزمون بار (**seed جدول‌ها را خالی می‌کند**) |
| `perf/k6/`، `run.sh`، `compare.py`، `results/` | اسکریپت k6، اجرا، جدول پیش و پس، نتیجه‌ها |
| `scripts/verify_health.py` | بررسی سلامت سرویس در حال اجرا |
| `.github/workflows/ci.yml` | backend، frontend، contract، perf-smoke |
| `.github/workflows/security.yml` | gitleaks و اسکن وابستگی |
| `.github/workflows/release.yml` | با تگ `vX.Y.Z` Image را روی GHCR می‌گذارد |
| `.github/CODEOWNERS`، `pull_request_template.md` | مالک Review؛ قالب PR |

## `docs/`

| مسیر | چیست |
|---|---|
| `system-reference.md`، `file-map.md`، `system-overview.md` | مرجع کامل؛ همین نقشه؛ معرفی کوتاه |
| `user-stories.md`، `test-matrix.md` | استوری‌ها و وضعیتشان؛ ماتریس تست |
| `service-communications.md`، `contracts/`، `events/`، `diagrams/` | ارتباط‌ها، قراردادهای همسایه‌ها، رخداد، دیاگرام |
| `access-control.md`، `concurrency.md`، `resilience.md`، `adr/` | دسترسی، هم‌زمانی، Timeout و Retry، تصمیم‌های معماری |
| `threat-model.md`، `security.md` | جلسه ۱۲ |
| `performance.md`، `perf/`، `dashboards/` | جلسه ۱۱: سند، عکس‌ها و شاهدها، داشبورد |
| `reports/` | گزارش جلسه‌ها (PDF های تمرین در `reports/pdf/`) |
