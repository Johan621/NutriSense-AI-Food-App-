# 🥗 NutriSense AI — Smart Food Intelligence

NutriSense is a production-grade, AI-driven nutrition tracking PWA. It uses Google Gemini to analyze food descriptions in real-time, providing instant macro-nutrient breakdown and smart dietary suggestions.

## 🚀 Live Demo
**URL:** [https://nutrisense-147806516405.us-central1.run.app/](https://nutrisense-147806516405.us-central1.run.app/)

## ✨ Key Features
- **AI Analysis**: Describe your meal in plain English (e.g., "3 scrambled eggs and a latte") and get instant data.
- **Smart Suggestions**: Personalized meal recommendations based on your daily macro gaps.
- **Goal Tracking**: Set and track daily targets for Calories, Protein, Carbs, and Fat.
- **Progress Visuals**: Dynamic charts and "Nutrition Wheel" for at-a-glance status.
- **Dev Mode**: Built-in developer bypass for rapid testing without OAuth configuration.

## 🛠️ Tech Stack
- **Frontend**: Vanilla JS, Chart.js, CSS3 (Glassmorphism), PWA Support.
- **Backend**: Python, FastAPI, Uvicorn.
- **AI**: Google Gemini Pro (Generative AI).
- **Database**: Google Firestore (Persistence) & Upstash Redis (Caching).
- **Deployment**: Docker & Google Cloud Run.

## 💻 Development & Deployment

### Run Locally (Frontend Only)
```bash
cd frontend
python -m http.server 3000
```

### Deploy to Cloud Run
```bash
gcloud run deploy nutrisense --source . --region us-central1 --allow-unauthenticated
```

## 🛡️ Developer Bypass
If you are testing the app and don't want to configure Google OAuth, use the **"Dev: Skip Login"** button on the splash screen. This grants you a real JWT session for a test user, enabling full AI and database features.

---
Built with ❤️ for the AMD Slingshot Challenge.
