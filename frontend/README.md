# فرانت‌اند S1

React + TypeScript + Vite. تایپ‌های API از `../openapi/account.yaml` تولید می‌شوند.

- `npm run dev` — سرور توسعه روی 5173 (درخواست‌های `/api` به `localhost:8081`)
- `npm test` — تست کامپوننت (Vitest)
- `npm run build` — بررسی تایپ و ساخت
- `npm run gen:api` — ساخت `src/api/schema.d.ts` بعد از تغییر قرارداد

ساختار: `src/api` (کلاینت و منطق صدا زدن سرویس)، `src/components` (صفحه‌ها و فرم‌ها).