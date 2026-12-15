# NutriCare AI

<p align="center">
  <img src="assets/logo.png" alt="NutriCare Logo" width="180">
</p>

![Status](https://img.shields.io/badge/Status-Work%20In%20Progress-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-0.1.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green?style=flat-square&logo=fastapi)
![Apache Airflow](https://img.shields.io/badge/Airflow-2.9.1-red?style=flat-square&logo=apache-airflow)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-blue?style=flat-square&logo=postgresql)
![License](https://img.shields.io/badge/License-MIT-green.svg)

NutriCare is a nutrition-tracking prototype. It helps users record meals, review daily nutrient intake, and estimate nutrition targets from their profile. Its guidance is for general information only and is not a medical diagnosis or a substitute for professional care.

## Live application

**Open NutriCare:** [https://nutricare-ai.streamlit.app/](https://nutricare-ai.streamlit.app/)

The public link is hosted by **Streamlit Community Cloud**. The current landing page shows the NutriCare sign-in screen, username/password fields, and an option to create an account. Its UI labels are currently in Indonesian, including the tagline “Pantau pola makan dan nutrisi harianmu.” New users must complete their profile before using the app. After signing in, the app provides:

- A home page for food search, meal logging, nutrition summaries, photo suggestions, and the nutrition chatbot.
- An intake-history page.
- A profile page for personal details used in nutrition estimates.

The deployed interface currently uses Indonesian labels. AI and database-backed features depend on the app's Streamlit Secrets being configured and the PostgreSQL database being reachable. The public Streamlit app is **not** the Docker, Airflow, Elasticsearch, or Kibana deployment: those services are currently intended to run locally. No VPS deployment is configured.

## Current features

- Username/password accounts and required profile setup.
- Food search using the TKPI food database, meal portions, and daily intake history.
- Estimated BMR, TDEE, nutrition targets, and meal portions based on the user's profile.
- Camera capture or photo upload for food-category suggestions. Users must confirm a database food before logging a meal.
- A Cloudflare Workers AI nutrition chatbot. When a question names a food, the chatbot can show a licensed Openverse image with attribution.
- AI-assisted spelling correction when a direct food search has no results.
- Optional local CNN inference when Cloudflare Workers AI is not configured.

## System flow

```mermaid
flowchart TD
    USER["User"] --> APP["Streamlit app<br/>Community Cloud or local Docker"]
    APP --> PG["PostgreSQL on Aiven<br/>primary application database"]
    APP --> AI["Cloudflare Workers AI<br/>optional"]
    APP --> OPENVERSE["Openverse<br/>licensed image search"]
    CSV["Cleaned TKPI CSV"] --> VALIDATE["Validate data"]
    VALIDATE --> IMPORT["Import / upsert"]
    IMPORT --> PG
    AIRFLOW["Airflow<br/>local Docker"] --> VALIDATE
    AIRFLOW --> IMPORT
    PG -->|read-only snapshot every 15 minutes| INGEST["aiven-ingest<br/>local Docker"]
    INGEST --> ES["Elasticsearch<br/>local"]
    ES --> KIBANA["Kibana<br/>local"]
```

### Application flow

1. A user signs up or signs in and completes their profile.
2. The user searches for food, captures/uploads a photo for category suggestions, or asks the chatbot a nutrition question.
3. The Streamlit app reads and writes application data in PostgreSQL on Aiven. Food search currently uses a case-insensitive substring query against PostgreSQL; it does **not** use Elasticsearch.
4. The user selects a food from the database and confirms the portion before a meal is saved. Photo recognition only suggests a category; it does not log a meal automatically.
5. When configured, Cloudflare Workers AI receives chatbot questions, the day's intake summary, and food photos submitted for image analysis. For a food-related chat question, the extracted food name is also searched through Openverse. User photos are not persisted by the app.

### Food-data import and analytics flow

1. The source file is `data/sample/tkpi_2026_clean.csv`.
2. `scripts/validate_nutrition_data.py` validates the data; `scripts/import_food_database.py` creates/checks the food schema and upserts records by `food_code`.
3. Airflow's `import_food_data` DAG runs validation followed by import on a daily schedule **when the DAG is enabled**. DAGs are created paused by default. Unpause the DAG in the Airflow UI to enable its schedule, or run the scripts manually.
4. The current import DAG processes the CSV available to the Airflow container; it does not scrape or download new TKPI data by itself. Update the source CSV before a scheduled run if the dataset changes.
5. The `daily_nutrition_analytics` DAG is currently only a placeholder and does not perform analytics.

`aiven-ingest` separately reads the application tables from Aiven in a read-only transaction and refreshes local Elasticsearch snapshots every 15 minutes. It copies `app_users`, `foods`, `meal_entries`, and `user_profiles`, excluding columns whose names indicate passwords, tokens, secrets, or credentials. After a successful sync, it creates the Kibana Data View `nutricare-*`.

Elasticsearch and Kibana are for local data exploration and visualization. They are not the application's primary database and do not power Streamlit food search. The snapshots include profile and meal-history data, so keep these services private.

## Why Docker, Elasticsearch, and Kibana?

| Component | Purpose in this project |
|---|---|
| **Docker Compose** | Starts the local app services in isolated containers with consistent networking and persistent volumes. It does not host or replace Aiven. |
| **Elasticsearch** | Stores local snapshots of selected Aiven tables for analysis and exploration. It is not currently used by the app's food-search feature. |
| **Kibana** | Provides a web interface to inspect Elasticsearch data and build visualizations/dashboards. The `nutricare-*` Data View is created by `aiven-ingest`. |
| **PostgreSQL on Aiven** | Primary database for food, user, profile, and meal data. |

These Docker-based services currently run on a developer's local machine, not on a VPS. Elasticsearch security is disabled in the local Compose configuration and its port is bound to `127.0.0.1`; do not expose it or Kibana publicly without authentication and access controls.

## Services and local URLs

| Service | Local URL | Purpose |
|---|---|---|
| Streamlit frontend | [http://localhost:8501](http://localhost:8501) | Main user interface. |
| FastAPI backend | [http://localhost:8000](http://localhost:8000) | Separate API with profile and health endpoints. The Streamlit frontend does not currently call it over HTTP; it imports some backend Python modules directly. |
| Airflow | [http://localhost:8080](http://localhost:8080) | Runs the validation/import DAG. Local Compose creates `admin` / `admin`; use only locally and never expose these defaults publicly. |
| Elasticsearch | [http://localhost:9200](http://localhost:9200) | Local analytics snapshots. |
| Kibana | [http://localhost:5601](http://localhost:5601) | Explore and visualize Elasticsearch data. |

The optional `db` service is a local PostgreSQL alternative and is not started by default. The `esdata` named volume preserves Elasticsearch data when containers stop. `docker compose down` stops containers but does not remove named volumes.

## Local setup

### Prerequisites

- Docker Engine and Docker Compose.
- Access to PostgreSQL on Aiven, or use the optional local PostgreSQL service.
- Python 3.12 if running data validation/import or tests from the host.

### 1. Clone the repository and configure secrets

```bash
git clone https://github.com/NutriCareAI-Project/NutriCare_AI.git
cd NutriCare_AI
```

Create a root `.env` file for Docker Compose:

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DATABASE?sslmode=require
API_KEY=YOUR_CLOUDFLARE_API_TOKEN
ID=YOUR_CLOUDFLARE_ACCOUNT_ID
```

`DATABASE_URL` is required. Use the SSL-enabled URL provided by Aiven. `API_KEY` and `ID` are optional and enable Cloudflare Workers AI. `AIRFLOW_DATABASE_URL` is optional; when omitted, Airflow uses `DATABASE_URL` for its metadata database as well. A separate metadata database is preferable for longer-term use. Never commit `.env`, database URLs, tokens, or passwords.

For direct Streamlit execution or Streamlit Community Cloud, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and enter the required values there. Docker Compose passes values from the root `.env`.

### 2. Import food data if needed

If the target database does not already contain the food table, export `DATABASE_URL` in the shell that runs the importer, then validate and import the dataset:

```bash
export DATABASE_URL="postgresql://USER:PASSWORD@HOST:PORT/DATABASE?sslmode=require"
python scripts/validate_nutrition_data.py
python scripts/import_food_database.py
```

The import is keyed by `food_code`, so rerunning it inserts new records and updates changed records. Do not put credentials in Git.

### 3. Start the local Docker stack

Start all Compose services:

```bash
docker compose up --build -d
docker compose ps
```

This starts the frontend, FastAPI backend, Airflow, Elasticsearch, Kibana, and `aiven-ingest`. Aiven PostgreSQL remains an external managed service. To run only the app frontend and skip the local analytics/orchestration services:

```bash
docker compose up --build -d frontend
```

Open [http://localhost:8501](http://localhost:8501), create an account, and complete the profile. The app creates its account, profile, and meal-tracking tables during signup/login migrations.

Useful commands:

```bash
docker compose logs -f frontend aiven-ingest
docker compose down
```

If the Kibana Data View has no data, confirm the application tables exist in Aiven and `aiven-ingest` can connect. A Data View is created after a successful initial sync.

### Optional local PostgreSQL

To start the local PostgreSQL container:

```bash
docker compose --profile local up -d db
```

The host port is `5433`; use `localhost:5433` from the host, or hostname `db` and port `5432` from other Compose containers. Set `DATABASE_URL` for the network context in which the app/importer runs. Change the development default `POSTGRES_PASSWORD` before use.

## Public deployment: Streamlit Community Cloud

The live app at [https://nutricare-ai.streamlit.app/](https://nutricare-ai.streamlit.app/) runs on Streamlit Community Cloud. That deployment runs the Streamlit app from GitHub; it does **not** start this repository's Docker Compose stack. The local Airflow, Elasticsearch, and Kibana services are separate and are not available through the public app URL.

For Streamlit Community Cloud, select `streamlit_app.py` as the entry point, provision a PostgreSQL database reachable from the app, and import the food dataset first. Add credentials through Streamlit **Secrets**, not GitHub:

```toml
[database]
url = "YOUR_POSTGRESQL_URL"

[cloudflare]
api_token = "YOUR_CLOUDFLARE_API_TOKEN"
account_id = "YOUR_CLOUDFLARE_ACCOUNT_ID"
```

To enable the optional CNN, add `[vision].model_drive_file_id` and `[vision].metadata_drive_file_id` with accessible Google Drive file IDs. The metadata JSON must contain a `classes` list that matches the trained `.keras` model.

## Privacy and limitations

- Nutrition calculations are estimates based on the user profile and logged meals, not medical advice.
- The latest reported CNN evaluation is Top-1 `0.410` and Top-3 `0.695`; users must confirm image suggestions.
- Photos are not stored by the app. If Cloudflare AI is configured, submitted food photos are sent to Cloudflare for analysis; otherwise, the optional local CNN may be used.
- Chat questions and daily intake summaries are sent to Cloudflare Workers AI when configured. The model used is `@cf/meta/llama-4-scout-17b-16e-instruct`; Cloudflare pricing and data policies may apply.
- For food-related questions, the extracted food name is sent to Openverse for licensed image search. Displayed images include source attribution and license information.
- Elasticsearch receives local copies of profile and meal-history data. Credential-like columns are filtered, but access to Elasticsearch and Kibana must still be restricted.
- Passwords are stored as PBKDF2 hashes. Password reset is not available in this MVP.
- A food must have complete nutrient values in the database before it can be logged.
- Without Cloudflare, the chatbot uses simple rule-based responses.

## Optional dataset image review

The following tools review Commons image candidates on a mounted dataset drive. This is separate from the app's online Openverse image search.

```bash
export NUTRICARE_DRIVE_MOUNT="/path/to/mounted/drive"
python scripts/download_commons_food_images.py approve-all --confirm
python scripts/download_commons_food_images.py download
```

`approve-all` approves candidates that passed license filtering and TKPI label matching; it is not visual approval. To audit downloaded images locally with SigLIP 2 and YOLO11n:

```bash
python -m pip install -r requirements-image-audit.txt
python scripts/identify_commons_food_images.py --limit 5
python scripts/identify_commons_food_images.py
```

Inference runs on CPU and downloads public model weights on first use. SigLIP scores are ranking signals, not calibrated probabilities or final approvals. Audit results are saved to `commons_image_audit.csv`. The TPU transfer-learning notebook is available at [notebooks/colab_food_image_tpu_cnn.ipynb](./notebooks/colab_food_image_tpu_cnn.ipynb).

## Tests

```bash
python -m pytest -q
```

## License

The original project source code is licensed under the [MIT License](./LICENSE). This does not relicense third-party materials such as the TKPI dataset, pretrained model weights, Openverse images, or dependencies; follow their respective terms and retain required attribution.
