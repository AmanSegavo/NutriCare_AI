# 🥗 NutriCare AI

![Status](https://img.shields.io/badge/Status-Work%20In%20Progress-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-0.1.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green?style=flat-square&logo=fastapi)
![Apache Airflow](https://img.shields.io/badge/Airflow-2.9.1-red?style=flat-square&logo=apache-airflow)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-blue?style=flat-square&logo=postgresql)

> ⚠️ **Notice:** This project is currently under active development for our Final Project. Some features might be incomplete, and the architecture is subject to change.

**NutriCare AI** is an AI-powered Nutrition Analysis and Consultation System. It is designed to help users track their daily nutritional intake, calculate their Body Mass Index (BMI), Basal Metabolic Rate (BMR), Total Daily Energy Expenditure (TDEE), and get personalized meal portion recommendations based on their physical profile.

## ✨ Features (Planned & In-Progress)

- **Data Pipeline:** Automated scraping and cleaning of Indonesian food nutrition data (TKPI) using Apache Airflow and Great Expectations.
- **Nutrition Engine:** Calculates BMR, TDEE, daily macronutrient targets, and meal-by-meal portions using the Mifflin-St Jeor equation.
- **Backend API:** FastAPI-based REST API to serve nutrition calculations and user profile data.
- **Food Recognition (Planned):** Image-based food identification using CNN/LLM.
- **AI Nutritionist Chatbot (Planned):** Conversational AI for personalized diet consultations.
- **Frontend (Planned):** Interactive web application using Streamlit.

## 🏗️ Architecture

Our system is currently divided into several components:
1. **Database (PostgreSQL):** Stores the cleaned Indonesian food nutrition data (`foods` table).
2. **Orchestration (Apache Airflow):** Manages the data pipeline (validation & import).
3. **Backend (FastAPI):** Handles the core logic (Nutrition Engine) and serves data to the frontend.
4. **Frontend (Streamlit):** User interface (in development).

## 🚀 How to Run Locally

### Prerequisites
- Docker & Docker Compose installed on your machine.
- Git installed.

### Installation Steps
1. Clone the repository:
   ```bash
   git clone https://github.com/AmanSegavo/NutriCare_AI.git
   cd NutriCare_AI
