# NovaTrade — Deployment Notes

- Python: 3.11.9 (see `runtime.txt`)
- DB: Use your Render Postgres; keep the same `DATABASE_URL` to keep users
- Admin seeding from `ADMIN_EMAIL` / `ADMIN_PASSWORD` envs
- Daily accrual triggers on `/dashboard` and `/investments`
- Admin can settle matured plans to credit balance in `/admin/user/<id>`
