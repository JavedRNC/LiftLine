# LiftLine mobile app

One Expo (React Native) app for **members**, **front desk / managers / owners** and **trainers**.
The tabs shown depend on the role of whoever logs in.

| Role | Tabs |
|---|---|
| Member | Home (days left, balance, pay/renew, check-in QR) · Classes (book / waitlist) · Plans (workout & diet) · Progress (measurements, weight chart) · Profile (receipts, language) |
| Owner / manager / front desk | Dashboard · Members (search, add, sell plan, take payment, share pay link, freeze, receipts) · Check-in (QR scanner or search) · Reminders (one-tap WhatsApp) · More (class rosters, staff check-in) |
| Trainer | My members (plans, measurements, quick plan builder) · Classes (roster + attendance) · Profile |

English and Hindi (switch on the login or profile screen).

## Run it
```bash
cd mobile
npm install
cp .env.example .env          # set EXPO_PUBLIC_API_URL to your API (use your PC's LAN IP on a phone)
npx expo start                # scan the QR with Expo Go (SDK 58)
```
The camera QR scanner and secure storage are Expo modules included in Expo Go.

## Checks
```bash
npm run typecheck
npm run lint
```

## Builds (EAS)
`eas.json` has `development`, `preview` (installable APK) and `production` profiles; set each
profile's `EXPO_PUBLIC_API_URL`. Then `npx eas-cli@latest build -p android --profile preview`.

Online payments open the hosted LiftLine payment page in the browser (Razorpay checkout), so no
native payment SDK is needed.
