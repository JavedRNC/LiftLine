# Google Play — listing kit for LiftLine

Everything the Play Console asks for, in one place. Website: `https://javedrnc.github.io/LiftLine/`.

## URLs
| Play Console field | Value |
|---|---|
| Privacy policy | https://javedrnc.github.io/LiftLine/privacy.html |
| Delete account URL (Data safety → Data deletion) | https://javedrnc.github.io/LiftLine/delete-account.html |
| Website | https://javedrnc.github.io/LiftLine/ |
| Support email | javedansarirnc@gmail.com |
| Package name | `in.liftline.app` |

When the app is live, put its Play URL in `website/app.js` (`PLAY_URL`) — every download button on the site switches to Google Play.

## Graphics (in `website/assets/`)
- App icon 512×512: `play-icon-512.png`
- Feature graphic 1024×500: `feature-graphic.png`
- Phone screenshots: use the 9:19.5 shots in `website/assets/shot-*.webp` (convert to PNG/JPEG), or take fresh ones on a phone. Play needs 2–8, at least 320 px on the short side.

## Store listing
**App name:** LiftLine — Gym Management

**Short description (≤80):** Run your gym from your phone: check-ins, renewals, UPI payments and workouts.

**Full description:**
LiftLine is a gym management app built for Indian gyms — for owners, front desk staff, trainers and members.

FOR GYM OWNERS
• Today's check-ins, revenue, dues and renewals due this week at a glance
• Membership plans, joining fees, discounts, freezes and GST invoices
• Staff roles and permissions, staff attendance, salaries and payroll
• Excel import and reports, plus an activity log of every important change

FOR THE FRONT DESK
• QR check-in: scan the member's app pass or printed ID card
• Take cash, card or UPI payments straight to the gym's own UPI ID
• One-tap WhatsApp reminders for expiring plans, dues and birthdays

FOR TRAINERS
• Workout and diet plans for each member
• Body measurements and progress charts
• Personal-training packages: tick off sessions, see what's left
• Class rosters and attendance

FOR MEMBERS
• A digital gym pass with a QR code that changes daily
• Today's workout: tick each set, the rest timer starts by itself
• Streaks, badges, weight chart and days left on your plan
• Book classes, see PT sessions, refer friends for free days

Hindi and English. Seven themes, dark and light. Your gym gives you your login.

**Category:** Health & Fitness (or Business) · **Tags:** gym management, fitness, membership

## App content answers
- **Ads:** No ads.
- **App access:** Login required. Give reviewers the demo: gym code `demo`, login `owner`, password = your DEMO_PASSWORD (and member `9990000001`). Note: "Demo server may take a minute to wake up."
- **Target audience:** 18 and over.
- **Content rating:** questionnaire → no violence/sexual content/gambling; users can't chat with each other → expect "Everyone"/"3+".
- **Government app / financial features / health:** not a government app; no financial services (it records payments made to the gym, it doesn't move money); not a medical app.
- **Camera permission:** used only to scan member QR codes for check-in.

## Data safety form
Data is **encrypted in transit**: Yes. Users **can request deletion**: Yes (delete-account URL). Data is **not sold** and **not used for ads**.

| Data type | Collected | Shared | Purpose | Optional? |
|---|---|---|---|---|
| Personal info → Name | Yes | No | App functionality, Account management | Required |
| Personal info → Phone number | Yes | No | App functionality, Account management | Required |
| Personal info → Email address | Yes | No | App functionality | Optional |
| Personal info → Other info (date of birth, gender, emergency contact) | Yes | No | App functionality | Optional |
| Health and fitness → Fitness info (weight, body measurements, workouts) | Yes | No | App functionality | Optional |
| Health and fitness → Health info (injury notes entered by the gym) | Yes | No | App functionality | Optional |
| Financial info → Purchase history (membership payments, invoices) | Yes | No | App functionality | Required |
| Photos | Yes, only if the gym uploads a member photo | No | App functionality | Optional |
| App activity → Other user-generated content (check-ins, class bookings) | Yes | No | App functionality | Required |

Not collected: location, contacts, messages, audio, files, calendar, web browsing, device IDs, crash logs/diagnostics.
"Shared" = No: service providers (Render, Neon) processing data for us don't count as sharing under Play's definition.

## Release build
The APK from GitHub (`android-latest`) is for direct install only. Play needs an **AAB signed with your upload key**:
`npx eas-cli build -p android --profile production` (needs a free Expo account — EAS creates and stores the keystore), then upload the `.aab` to a closed testing track (Play requires 12+ testers for 14 days on new personal accounts before production).
