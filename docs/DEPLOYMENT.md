# Deployment overview

Reference setup (Google Cloud). Replace every `<placeholder>` with your own values; keep secrets in a secret manager.

| Part | Service |
|---|---|
| Web | Firebase Hosting (`firebase.json`, `frontend/build`) |
| API | Cloud Run, image built from `backend/Dockerfile` |
| Database | MongoDB Atlas, network access restricted to the API's fixed egress IP (Cloud NAT) |
| Secrets | Secret Manager: `MONGO_URL`, `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `GEMINI_API_KEY` |

## Backend (Cloud Run)

The image installs only `backend/requirements-prod.txt` (binary wheels, pinned, `pip check`), runs as an unprivileged user and
listens on `0.0.0.0:$PORT`. `.dockerignore` and `.gcloudignore` are allow-lists: only application code is uploaded.

```bash
gcloud builds submit backend --region=<region> --tag=<region>-docker.pkg.dev/<project>/<repo>/backend:<tag>
gcloud run deploy <service> --image=<region>-docker.pkg.dev/<project>/<repo>/backend@<digest> --region=<region> \
  --service-account=<service-account> --network=<network> --subnet=<subnet> --vpc-egress=all-traffic \
  --set-secrets=MONGO_URL=MONGO_URL:latest,JWT_SECRET=JWT_SECRET:latest,ADMIN_EMAIL=ADMIN_EMAIL:latest,ADMIN_PASSWORD=ADMIN_PASSWORD:latest,GEMINI_API_KEY=GEMINI_API_KEY:latest \
  --set-env-vars=DB_NAME=<db>,COOKIE_SECURE=true,COOKIE_SAMESITE=lax,CORS_ORIGINS=https://<web-domain>,REGISTRATION_ENABLED=false,GOOGLE_LOGIN_ENABLED=false,EMAIL_DELIVERY_ENABLED=false,RATE_LIMIT_ENABLED=true,TRUSTED_PROXY_HOPS=1 \
  --max-instances=1 --allow-unauthenticated
```

- `--vpc-egress=all-traffic` sends all outbound traffic (MongoDB, Gemini) through Cloud NAT and its fixed IP.
- One instance: the rate limiter is in memory and the startup seed is not designed for concurrent first starts.
- `TRUSTED_PROXY_HOPS=1` takes the client IP from the last `X-Forwarded-For` entry added by Cloud Run; check it after the
  first deployment (a fake header must not bypass the login limit).
- The API is served on its own subdomain (`api.<domain>`) because the Firebase Hosting → Cloud Run rewrite only forwards the
  `__session` cookie.

## Accounts

Public sign-up is closed. `backend/scripts/create_accounts.py` creates invited accounts as a one-off Cloud Run Job with the
same image, network and service account: dry run by default (`--apply` to write), checks the main admin first, never
duplicates accounts, rolls back partial attempts and reads passwords only from secrets. Never run two executions at once.

## Frontend (Firebase Hosting)

Build with the variables listed in [HYBRID_AI.md](HYBRID_AI.md), `REACT_APP_BACKEND_URL=https://api.<domain>`,
`REACT_APP_APPCHECK_DEBUG=false` and `GENERATE_SOURCEMAP=false`, then `firebase deploy --only hosting`.
Register the web app in App Check with reCAPTCHA Enterprise (website, score-based, your domain) and restrict the browser API
key to your domains and to the Firebase AI Logic, App Check and Installations APIs.
