import os
import psycopg
from fastapi import FastAPI

# Import the new router
from app.api.endpoints import profile

app = FastAPI(
    title="NutriCare AI",
    description="AI-powered Nutrition Analysis and Consultation System",
    version="0.1.0"
)

# Register the router
app.include_router(profile.router, prefix="/api/v1/profile", tags=["Profile & Nutrition"])

@app.get("/", tags=["System"])
def root():
    return {
        "application": "NutriCare AI",
        "status": "running",
        "version": "0.1.0"
    }

@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy"
    }

@app.get("/health/db", tags=["System"])
def health_check_db():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        return {"status": "error", "message": "DATABASE_URL not found"}
    try:
        with psycopg.connect(db_url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                result = cur.fetchone()
                if result and result[0] == 1:
                    return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
