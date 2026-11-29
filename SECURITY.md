# Security policy

## Reporting a vulnerability

Please do not open a public issue. Report it privately through GitHub's *Report a vulnerability* (Security Advisories) on
this repository. Include steps to reproduce and the affected version or commit. We will acknowledge the report and agree on a
disclosure date with you.

## What is in place

- **Sessions**: JWT in `httponly` cookies (`Secure` in production, `SameSite=Lax` by default), revocable sessions
  (`token_version`, session id), `JWT_SECRET` of at least 32 characters required in production (`backend/core/security.py`).
- **CSRF**: origin check for cookie-authenticated requests (`backend/core/csrf.py`).
- **Brute force**: per-IP rate limiting (`backend/core/ratelimit.py`) and login lockout per e-mail + IP. Behind Cloud Run the
  client IP is taken from the last `X-Forwarded-For` entry (`backend/core/proxy.py`, `TRUSTED_PROXY_HOPS`), never from the
  first one, which the client controls.
- **Headers**: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `no-store` on JSON, HSTS in production; API docs are
  disabled in production (`backend/core/headers.py`).
- **Uploads**: type detected from the bytes (PNG, JPEG, WebP, GIF, PDF); SVG/HTML rejected; served with `nosniff` and a CSP;
  per-plan storage quota and 6 MB request body limit (`backend/core/files.py`, `backend/core/limits.py`).
- **Data isolation**: every query filters by the authenticated user's `company_id`; the client portal never exposes costs,
  margins or other companies' data.
- **Documents**: user text is escaped in PDFs; CSV cells that start with `= + - @` are neutralised.
- **Public sign-up, Google sign-in and password recovery are disabled by default** (`REGISTRATION_ENABLED`,
  `GOOGLE_LOGIN_ENABLED`, `EMAIL_DELIVERY_ENABLED`).
- **Browser AI**: Firebase AI Logic is protected by App Check with reCAPTCHA Enterprise; App Check debug mode only works on
  `localhost`. AI diagnostics never log prompts, answers, images, keys or tokens.

## Secrets

No secret belongs in this repository. Configuration lives in `.env` files (ignored by Git) or in a secret manager;
`.env.example` files contain names only. The Firebase web configuration is public by design; it is protected by App Check
and API key restrictions, not by secrecy.
