from fastapi import FastAPI

app = FastAPI(
    title="AL-SHEIKH (الشيخ) Expert Decision Support System",
    version="1.0.0",
    description="Offline-first, Arabic-first expert decision support system for dispute mediation."
)

@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "application": "AL-SHEIKH"
    }
