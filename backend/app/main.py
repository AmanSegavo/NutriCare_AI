from fastapi import FastAPI

app = FastAPI(
    title="NutriCare AI",
    description="AI-powered Nutrition Analysis and Consultation System",
    version="0.1.0"
)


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
