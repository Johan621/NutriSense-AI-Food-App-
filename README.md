# NutriSense — Smart Food Intelligence Assistant

> AMD Slingshot Promptathon · **Healthy Eating vertical**

## Vertical

**Healthy Eating** — context-aware meal logging and AI-driven food recommendations.  
NutriSense answers the question nobody else does: *"What should I eat **next**, based on what I've already had today?"*

## What makes it different

Unlike generic calorie trackers, NutriSense uses Gemini to analyze each meal in real-time and then reasons across your **entire day's intake** to recommend the perfect next meal — filling your protein gap, staying within your calorie budget, and respecting your dietary restrictions, all at once.

## Architecture

```
┌──────────────┐      JWT       ┌─────────────────────┐
│  Vanilla JS  │ ─────────────► │  FastAPI (Cloud Run) │
│  PWA / SWA   │                │  Python 3.11         │
│  Chart.js    │ ◄───────────── │  Pydantic v2         │
│  IndexedDB   │    JSON REST   │  structlog           │
└──────────────┘                └────────┬────────────┘
                                         │
                          ┌──────────────┼──────────────┐
                          ▼              ▼              ▼
                    Firestore         Redis         Gemini 1.5 Flash
                  (users/meals)   (rate limit     (meal analysis +
                  (food_cache)     sessions)       recommendations)
```

## Google Services Used

| Service | Role |
|---|---|
| **Gemini 1.5 Flash** | Meal nutrition analysis + contextual meal recommendations |
| **Firestore** | Persistent NoSQL database for users, meals, goals, food cache |
| **Google Identity Services** | OAuth2 sign-in — no passwords stored |
| **Cloud Run** | Serverless container deployment, auto-scales to zero |

## Database Design

### Collections

| Collection | Purpose |
|---|---|
| `users/{uid}` | Profile + subcollection `goals/{uid}` for nutrition targets |
| `meal_logs/{doc_id}` | Every logged meal with full macro breakdown from Gemini |
| `food_cache/{normalized_name}` | Avoids re-calling Gemini for the same food (~60% hit rate) |

### food_cache optimization

Every time Gemini analyzes a food, the result is stored under a normalized key  
(e.g. `"2 cups brown rice"` → `"brown rice"`). Subsequent requests for the same food  
return instantly from Firestore with zero Gemini tokens used.

### Firestore indexes required

```
meal_logs: (user_id ASC, logged_at DESC)
meal_logs: (user_id ASC, meal_type ASC, logged_at DESC)
```

## How it works (user flow)

1. **Sign in with Google** — one tap, no password
2. **Set your goal + restriction** (once) — Lose Weight / Build Muscle / Maintain / Eat Healthier
3. **Type what you ate** → Gemini analyzes nutrition in under 2s, checks cache first
4. **Dashboard** shows real-time macro progress bars + nutrition wheel toward daily targets
5. **Hit "Suggest"** → AI reads your full day's intake, computes remaining calories/protein, recommends exactly 3 meals for this time of day
6. **History** shows 7-day bar chart with goal adherence stats and streak counter
7. **Works offline** — meals queue in IndexedDB, auto-sync on reconnect

## Setup

### Prerequisites

- Python 3.11+
- Google Cloud project with **Firestore** enabled
- **Gemini API key** from Google AI Studio
- **Google OAuth 2.0 Client ID** (Web application type)
- Redis (local via Docker or [Upstash](https://upstash.com) free tier)

### Local Development

```bash
# 1. Clone and set up environment
cp .env.example .env
# Fill in: GEMINI_API_KEY, GOOGLE_CLIENT_ID, JWT_SECRET, FIRESTORE_PROJECT_ID

# 2. Start Redis
docker-compose up -d redis

# 3. Install Python deps
cd backend
pip install -r requirements.txt

# 4. Run backend
uvicorn main:app --reload --port 8080

# 5. Serve frontend (new terminal)
cd frontend
python -m http.server 3000
# Open http://localhost:3000
```

### Running tests

```bash
cd backend
pytest ../tests/ -v
```

All 5 test modules cover: Gemini service (mocked), nutrition math, auth JWT, meal router (TestClient), rate limiter.

### Deploy to Cloud Run

```bash
gcloud run deploy nutrisense \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars \
    GEMINI_API_KEY=...,\
    GOOGLE_CLIENT_ID=...,\
    JWT_SECRET=...,\
    FIRESTORE_PROJECT_ID=...,\
    REDIS_URL=...,\
    ENVIRONMENT=production,\
    ALLOWED_ORIGINS=https://your-cloudrun-url.run.app
```

### Add Firestore indexes

In Firebase Console → Firestore → Indexes → Composite:

```
Collection: meal_logs
Fields: user_id (Ascending), logged_at (Descending)

Collection: meal_logs  
Fields: user_id (Ascending), meal_type (Ascending), logged_at (Descending)
```

### Configure Google OAuth

1. Go to [Google Cloud Console](https://console.cloud.google.com) → APIs & Services → Credentials
2. Create an **OAuth 2.0 Client ID** (Web application)
3. Add authorized origins: `http://localhost:3000`, `https://your-cloudrun-url.run.app`
4. Copy the Client ID to `GOOGLE_CLIENT_ID` in `.env`
5. In `frontend/index.html`, the `data-client_id` is set via `window.GOOGLE_CLIENT_ID`  
   (set this in your HTML serve config or replace the placeholder directly)

## API Reference

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/google` | No | Exchange GIS credential for JWT |
| `POST` | `/auth/refresh` | No | Refresh a valid JWT |
| `POST` | `/meals` | ✅ | Log a meal (Gemini analysis) |
| `GET` | `/meals/today` | ✅ | Today's meals + summary + goals |
| `GET` | `/meals/history` | ✅ | Last N days of meal summaries |
| `DELETE` | `/meals/{id}` | ✅ | Delete a meal (ownership verified) |
| `POST` | `/suggest` | ✅ | Get 3 AI meal recommendations |
| `GET` | `/stats/weekly` | ✅ | Weekly aggregates |
| `GET` | `/stats/streaks` | ✅ | Current + longest streak |
| `GET` | `/goals` | ✅ | Get user goals |
| `PUT` | `/goals` | ✅ | Update user goals |
| `GET` | `/healthz` | No | Health check |

## PWA Features

- **Offline-first** — static assets cached by Service Worker
- **Offline meal queue** — IndexedDB stores meals when offline, auto-syncs on reconnect
- **Installable** — manifest.json enables Add to Home Screen on mobile
- **Network-first** for `/meals/today` (fresh data with offline fallback)
- **Network-only** for `/suggest` (stale recommendations are useless)

## Security

- JWT stored in `sessionStorage` (cleared on tab close), never `localStorage`
- Google ID tokens verified server-side via `google-auth` library
- Rate limiting: 60 req/min per user via Redis sliding window
- All Firestore operations verify user ownership (e.g. DELETE meal checks `user_id`)
- Non-root Docker user, no secrets in image

## Assumptions

- Nutrition values are AI estimates for a standard serving, not medical data
- Gemini 1.5 Flash used for speed + cost; Flash 2 works as a drop-in upgrade
- Food cache reduces Gemini calls by ~60% for common foods
- Redis can be replaced with in-memory dict for zero-infra demo mode (set `REDIS_URL=` empty)

## Limitations & Future Scope

**Rate limiting** is per-user in Redis; a future version would add global abuse detection.  
**Barcode scanning** (Google ML Kit) and **photo-based logging** (Gemini Vision) are the obvious next unlocks.  
**Streak gamification** with badges, social sharing, and weekly email summaries are scoped for v2.  
**Multi-language support** via Gemini's multilingual capability requires only prompt localization.
