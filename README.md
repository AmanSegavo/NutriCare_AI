# 🥗 NutriCare AI

![Status](https://img.shields.io/badge/Status-Work%20In%20Progress-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-0.1.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green?style=flat-square&logo=fastapi)
![Apache Airflow](https://img.shields.io/badge/Airflow-2.9.1-red?style=flat-square&logo=apache-airflow)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-blue?style=flat-square&logo=postgresql)

> ⚠️ **Notice:** This project is currently under active development for our Final Project. Some features might be incomplete, and the architecture is subject to change.

**NutriCare AI** is an AI-powered Nutrition Analysis and Consultation System. It is designed to help users track their daily nutritional intake, calculate their Body Mass Index (BMI), Basal Metabolic Rate (BMR), Total Daily Energy Expenditure (TDEE), and get personalized meal portion recommendations based on their physical profile.

## ✨ Features

- **Data Pipeline:** Automated scraping and cleaning of Indonesian food nutrition data (TKPI) using Apache Airflow and Great Expectations.
- **Nutrition Engine:** Calculates BMR, TDEE, daily macronutrient targets, and meal-by-meal portions using the Mifflin-St Jeor equation.
- **Google Sign-in:** Streamlit OpenID Connect login; new accounts must complete a profile before using the app.
- **Daily Tracking:** Search the food database by name, enter a portion, and view daily nutrient totals and history.
- **Simple Nutrition Assistant:** Rule-based answers from logged intake while no NLP model is connected.
- **Planned AI:** Image recognition and model-backed nutrition consultation are not connected yet.

## 🏗️ Architecture

Our system is currently divided into several components:
1. **Database (PostgreSQL):** Stores the cleaned Indonesian food nutrition data (`foods` table).
2. **Orchestration (Apache Airflow):** Manages the data pipeline (validation & import).
3. **Backend (FastAPI):** Handles the core logic (Nutrition Engine) and serves data to the frontend.
4. **Frontend (Streamlit):** Google sign-in, profile onboarding, food search, and daily nutrition tracking.

## 🚀 How to Run Locally

### Prerequisites
- Docker & Docker Compose installed on your machine.
- Git installed.
- Python 3.12 with the project dependencies installed (needed for the food-data import).

### Installation Steps
1. Clone the repository:
   ```bash
   git clone https://github.com/AmanSegavo/NutriCare_AI.git
   cd NutriCare_AI
   ```

2. Configure Google sign-in:
   - Create a Google OAuth **Web application** client.
   - Add `http://localhost:8501/oauth2callback` as an authorized redirect URI.
   - Copy the example secrets file and fill in the values from Google Cloud:
     ```bash
     cp .streamlit/secrets.toml.example .streamlit/secrets.toml
     ```
   - Keep `secrets.toml` private; it is ignored by Git. Do not send the client secret in chat.

3. Ensure `.env` contains `POSTGRES_PASSWORD`, start PostgreSQL, and load the food table:
   ```bash
   docker compose up -d db
   python scripts/import_food_database.py
   ```
   Then start the frontend:
   ```bash
   docker compose up --build -d frontend
   ```
   Open [http://localhost:8501](http://localhost:8501). The app creates its profile and meal-tracking tables on first authenticated use.

4. Sign in with Google. A new account is saved on first sign-in and must complete the profile form before any other page is available.

Food search currently uses a simple case-insensitive substring match against the PostgreSQL `foods` table. Food photos are only displayed as a reference; no image model is connected. The nutrition assistant is rule-based and is not a trained NLP model. To allow meal logging, the selected food must have complete nutrient values in the database.

### Local demo shortcut

For a local demo without Google sign-in, start the frontend with the opt-in flag:

```bash
NUTRICARE_DEMO_MODE=true docker compose up -d frontend
```

The demo button is disabled by default and should not be enabled on a public deployment. Demo sessions share one local account and use a sample profile; do not enter personal data.

### Deploy to Streamlit Community Cloud

Streamlit Community Cloud deploys the app directly from GitHub; it does not use this repository's Dockerfiles or `docker-compose.yml`. Select `frontend/app.py` as the app entry point. Streamlit installs dependencies from `requirements.txt`.

The app still needs a PostgreSQL database that is reachable from the hosted app. Provision a managed PostgreSQL database and import the TKPI food records by setting `DATABASE_URL` locally before running `python scripts/import_food_database.py`; the importer creates the `foods` table and accepts the hosted database URL. Do not commit that URL. On first sign-in, the app applies `backend/app/database/migrations/002_user_profiles_and_meal_entries.sql`; the database role must be allowed to create the app tables. Add the same connection URL as `[database].url` in the app's Streamlit Secrets.

For Google sign-in, add the deployed callback URL (`https://<deployed-app-url>/oauth2callback`) to the Google OAuth client's authorized redirect URIs, and set the same value as `[auth].redirect_uri` in Streamlit Secrets. Keep the client secret, database URL, and any future LLM API keys in Streamlit Secrets—not in GitHub. Rotate the Google client secret that was shared during development before deploying.

The current nutrition calculations run directly in the Streamlit app; a separate FastAPI deployment is not required for this demo. When an LLM is added, call its API server-side from the app and read its API key from Streamlit Secrets. The local demo shortcut remains off by default in Streamlit Cloud.
