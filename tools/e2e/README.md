# Browser smoke tests

End-to-end checks that drive the real UIs in Chrome against a running API with the demo seed
(`SEED_DEMO=true DEMO_PASSWORD=DemoPass123!`). Requires `pip install playwright` and Chrome/Chromium.

```bash
# portal: build with NEXT_PUBLIC_API_URL pointing at the API, serve portal/out on :3077
E2E_BASE=http://localhost:3077 python tools/e2e/portal_smoke.py
# mobile (web build): EXPO_PUBLIC_API_URL=... npx expo export --platform web, serve with SPA fallback on :3078
E2E_BASE=http://localhost:3078 python tools/e2e/mobile_smoke.py
```
Add both origins to the API's `CORS_ORIGINS`. Screenshots go to `$E2E_OUT` (default /tmp).
Optional `CHROME_PATH` to use a system Chrome.
