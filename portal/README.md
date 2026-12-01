# LiftLine web portal

Admin portal for gym **owners, managers and front desk**, plus the **platform admin** (onboard
gyms, suspend, switch plan). Members use the mobile app.

Pages: Dashboard · Members (search, add, profile, sell/renew with discount, part payments, online
payment link, freeze/cancel, receipts, refunds, trainer) · Payments & dues · Plans · Reminders
(one-click WhatsApp) · Classes · Enquiries · Excel import · Staff & payroll · Reports (Excel) ·
Activity log · Settings (GST, rules, reminder templates, Razorpay) · Gyms (platform admin).
Menu items appear only for the permissions the logged-in user has.

## Run
```bash
cd portal
npm install
cp .env.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                    # http://localhost:3000 — add it to the API's CORS_ORIGINS
```

## Build & host
`npm run build` produces a static site in `out/` (no server needed). Host it on Vercel, Netlify,
Cloudflare Pages or a Render static site, and set `NEXT_PUBLIC_API_URL` at build time. Put the
portal's URL in the API's `CORS_ORIGINS`.

Sessions: the login token is kept in sessionStorage (cleared when the tab closes) unless
"Keep me signed in" is ticked.
