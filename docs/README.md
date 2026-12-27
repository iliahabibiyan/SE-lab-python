# مستندات S1 (Customer & Account Management)

| فایل / پوشه | چیست |
|---|---|
| [system-reference.md](system-reference.md) | مرجع کامل رفتار سرویس: قاعده‌ها، محدودیت‌ها، خطاها و حالت‌های خاص |
| [file-map.md](file-map.md) | هر فایل مخزن چیست و هر کار کجاست |
| [system-overview.md](system-overview.md) | معرفی کامل: نقش‌ها، انواع حساب، قابلیت‌ها و روند کار |
| [user-stories.md](user-stories.md) | استوری‌ها و تسک‌ها و وضعیت هر کدام |
| [service-communications.md](service-communications.md) | ارتباط S1 با S2، S3، RabbitMQ و بقیه |
| [access-control.md](access-control.md) | قواعد دسترسی و دلیلشان |
| [threat-model.md](threat-model.md) | مدل تهدید: جریان داده، STRIDE، تصمیم‌ها و ریسک‌ها (جلسه ۱۲) |
| [security.md](security.md) | Secretها، اسکن وابستگی، لاگ و سرآیندها |
| [test-matrix.md](test-matrix.md) | ماتریس تست |
| [resilience.md](resilience.md) | سیاست Timeout و Retry و رخدادها |
| [concurrency.md](concurrency.md) | بخش‌های بحرانی و هم‌زمانی |
| [adr/](adr/) | تصمیم‌های معماری (ADR) |
| [events/](events/) | مستند رخدادهای منتشرشده |
| [diagrams/](diagrams/) | دیاگرام‌های توالی |
| [contracts/](contracts/) | قراردادهای OpenAPI بین S1 و همسایه‌ها |
| [performance.md](performance.md) | کارایی: الزام، خط مبنا، فرضیه، شاهد، بهبود و نتیجه (جلسه ۱۱) |
| [dashboards/](dashboards/) | داشبورد Grafana (JSON) |
| [perf/](perf/) | عکس‌ها و Flame Graph شاهدهای کارایی |
| [reports/](reports/) | گزارش جلسات |

قرارداد اصلی API خود S1 در `../openapi/account.yaml` است.
