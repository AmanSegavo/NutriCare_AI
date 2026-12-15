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
- **Accounts:** Username/password signup and login; new accounts must complete a profile before using the app.
- **Daily Tracking:** Search the food database by name, enter a portion, and view daily nutrient totals and history.
- **Photo Suggestions:** Optionally run the trained CNN to suggest food categories; users must select a database food before logging.
- **AI Nutrition Assistant:** Cloudflare Workers AI answers nutrition questions using the user's question and recorded daily intake.
- **Photo Suggestions:** Cloudflare Workers AI can suggest food categories from camera-captured or uploaded images; users must select a database food before logging.
- **Search Assistance:** Cloudflare AI can correct a likely food-name typo when the database has no direct match. Selected food results can show a freely licensed Openverse image with its license and attribution.

## 🏗️ Architecture

Our system is currently divided into several components:
1. **Database (PostgreSQL):** Stores the cleaned Indonesian food nutrition data (`foods` table).
2. **Orchestration (Apache Airflow):** Manages the data pipeline (validation & import).
3. **Backend (FastAPI):** Handles the core logic (Nutrition Engine) and serves data to the frontend.
4. **Frontend (Streamlit):** Username/password accounts, profile onboarding, food search, and daily nutrition tracking.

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

2. Configure the application secrets:
   - Copy the example secrets file and set the PostgreSQL URL:
     ```bash
     cp .streamlit/secrets.toml.example .streamlit/secrets.toml
     ```
   - Set `DATABASE_URL` in the root `.env` to the Aiven PostgreSQL connection URL, including `?sslmode=require`. Set `API_KEY` to a Cloudflare API token with Workers AI Read and Edit permissions and `ID` to the Cloudflare Account ID; Compose passes them only to the Streamlit server as `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. Do not commit credentials or put them in browser code. Keep `.env` and `secrets.toml` private; they are ignored by Git. `AIRFLOW_DATABASE_URL` is optional and can point to a separate database for Airflow metadata; if omitted, Airflow uses `DATABASE_URL`. The vision model IDs are optional.

3. Start the Docker services and load the food table:
   ```bash
   docker compose up --build -d
   python scripts/import_food_database.py
   ```
   The backend, frontend, Airflow, and the read-only ingestion service connect to Aiven. The ingestion service snapshots the NutriCare application tables (`app_users`, `foods`, `meal_entries`, and `user_profiles`) into local Elasticsearch every 15 minutes and creates the `nutricare-*` Kibana Data View. It excludes credential fields such as password hashes and does not index Airflow metadata tables; profile and meal-history data is copied to local Elasticsearch. Elasticsearch has no authentication in this local setup and its published port is bound to localhost. Elasticsearch is available at [http://localhost:9200](http://localhost:9200), and Kibana at [http://localhost:5601](http://localhost:5601). Cloudflare Workers AI's `@cf/meta/llama-4-scout-17b-16e-instruct` model powers nutrition answers, food-photo category suggestions, and typo correction when food search returns no direct match. Questions and daily nutrient summaries, plus camera-captured or uploaded food images and unmatched food-search queries, are sent to Cloudflare; review current Cloudflare pricing and data policies before use. Food-image previews in search and chat are retrieved from Openverse and display source/license attribution. To use the optional local PostgreSQL instead, set `DATABASE_URL` to the local service URL and start it with `docker compose --profile local up -d db`; set `POSTGRES_PASSWORD` in `.env` if you change the local default.

   If you only need the frontend, start it with:
   ```bash
   docker compose up --build -d frontend
   ```
   Open [http://localhost:8501](http://localhost:8501). The app creates account, profile, and meal-tracking tables on first signup/login.

4. Create an account with a username and password. New accounts are directed to profile setup; app features remain locked until the profile is saved.

Food search currently uses a simple case-insensitive substring match against the PostgreSQL `foods` table. Image recognition returns category suggestions only; its scores are not calibrated and it must not log a meal automatically. The latest reported CNN evaluation was Top-1 0.410 and Top-3 0.695, so results need user confirmation. The app does not persist uploaded photos. When Cloudflare AI is configured, food photos are sent to Cloudflare Workers AI for analysis; otherwise, the optional local CNN may be used. The nutrition assistant uses Cloudflare Workers AI when configured and falls back to simple rules otherwise. Passwords are stored as salted PBKDF2 hashes; password reset is not available in this MVP. To allow meal logging, the selected food must have complete nutrient values in the database.

### Local food-image review

The Commons candidate review workbook is stored on the mounted dataset drive. To mark all license-filtered candidates whose food labels match TKPI for download (not visual approval), run:

```bash
export NUTRICARE_DRIVE_MOUNT="/path/to/mounted/drive"
python scripts/download_commons_food_images.py approve-all --confirm
python scripts/download_commons_food_images.py download
```

Set `NUTRICARE_DRIVE_MOUNT` to the actual mount point of the external dataset drive before running the image tools.

To audit downloaded images locally with multilingual SigLIP 2 and YOLO11n, install the optional CPU/model dependencies and run a small pilot first:

```bash
python -m pip install -r requirements-image-audit.txt
python scripts/identify_commons_food_images.py --limit 5
python scripts/identify_commons_food_images.py
```

Inference runs locally on CPU; public model weights are downloaded on first use, but no LLM inference API or token is used. SigLIP similarity is a ranking signal, not a calibrated probability or final approval. YOLO11n's pretrained COCO labels do not cover the full TKPI catalog. The audit writes progress to `commons_image_audit.csv` and resumes completed images on rerun. Close memory-heavy applications if available RAM is below 3 GiB.

For TPU-based transfer learning and structured top-3 food predictions, use the [Colab food-image CNN notebook](./notebooks/colab_food_image_tpu_cnn.ipynb). Copy the approved spreadsheet, TKPI CSV, and downloaded images to Google Drive first; the notebook cannot access the laptop's USB mount directly.

### Deploy to Streamlit Community Cloud

Streamlit Community Cloud deploys the app directly from GitHub; it does not use this repository's Dockerfiles or `docker-compose.yml`. Select the root `streamlit_app.py` as the app entry point; it forwards to the NutriCare frontend in `frontend/app.py`. Streamlit installs dependencies from `requirements.txt`.

The app still needs a PostgreSQL database that is reachable from the hosted app. Provision a managed PostgreSQL database and import the TKPI food records by setting `DATABASE_URL` locally before running `python scripts/import_food_database.py`; the importer creates the `foods` table and accepts the hosted database URL. Do not commit that URL. On first signup/login, the app applies migrations `002_user_profiles_and_meal_entries.sql` and `003_username_password_auth.sql`; the database role must be allowed to create/alter the app tables. Add the connection URL as `[database].url` in the app's Streamlit Secrets.

To enable Cloudflare AI, add the following to Streamlit Community Cloud's app Secrets, using your own Cloudflare credentials. The token must have Workers AI permissions; keep it private. The app uses the `@cf/meta/llama-4-scout-17b-16e-instruct` model for both text and image requests, and Cloudflare usage charges may apply.

```toml
[cloudflare]
api_token = "YOUR_CLOUDFLARE_API_TOKEN"
account_id = "YOUR_CLOUDFLARE_ACCOUNT_ID"
```

To enable the optional local photo model instead, add `[vision].model_drive_file_id` and `[vision].metadata_drive_file_id` to Streamlit Secrets. These must be IDs for publicly accessible Google Drive files: the trained `.keras` model and its matching JSON metadata containing the ordered `classes` list. Locally, set `NUTRICARE_VISION_MODEL_PATH` and `NUTRICARE_VISION_METADATA_PATH` instead. Model download/inference uses the app server (CPU); Google Drive download quotas or Streamlit resource limits may prevent it from loading. Leave both Cloudflare AI and the local model unconfigured to use search and manual logging without image inference.

Users create their own username/password accounts; no Google OAuth client or callback URL is required. Keep the database URL and Cloudflare API token in Streamlit Secrets—not in GitHub. Existing Google-only accounts remain in the database, but their profile and meal history are not automatically transferred to new username/password accounts.

The current nutrition calculations run directly in the Streamlit app; a separate FastAPI deployment is not required for this demo. Cloudflare Workers AI requests are made server-side; API credentials are never sent to the browser.
