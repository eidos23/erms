from fastapi import FastAPI, UploadFile, Form
from fastapi.responses import JSONResponse
import pandas as pd
import os

# ─────────────────────────────────────────────
# Base setup
# ─────────────────────────────────────────────
app = FastAPI(title="ERMS API", version="0.1.0", description="Eidos Resonant Memory System")

DATA_DIR = os.path.join(os.getcwd(), "data")
os.makedirs(DATA_DIR, exist_ok=True)


# ─────────────────────────────────────────────
# Root
# ─────────────────────────────────────────────
@app.get("/")
async def home():
    return {"status": "ok", "message": "ERMS API root is alive"}


# ─────────────────────────────────────────────
# Ingest CSV
# ─────────────────────────────────────────────
@app.post("/ingest_csv")
async def ingest_csv(collection: str = Form(...), file: UploadFile = None):
    """Accepts a CSV upload and saves it to ERMS data folder."""
    if not file:
        return JSONResponse(status_code=400, content={"error": "No file uploaded"})

    file_path = os.path.join(DATA_DIR, f"{collection}.csv")
    df = pd.read_csv(file.file)
    df.to_csv(file_path, index=False)

    return {"ingested": len(df), "collection": collection}


# ─────────────────────────────────────────────
# Query
# ─────────────────────────────────────────────
@app.post("/query")
async def query(collection: str = Form(...), filter: str = Form(None), limit: int = Form(10)):
    """
    Query stored data for a given collection.
    You can optionally pass a filter like 'column=value' and a limit.
    """
    file_path = os.path.join(DATA_DIR, f"{collection}.csv")

    if not os.path.exists(file_path):
        return JSONResponse(status_code=404, content={"error": f"Collection '{collection}' not found"})

    df = pd.read_csv(file_path)

    # Optional filtering
    if filter:
        if "=" in filter:
            col, val = filter.split("=", 1)
            if col in df.columns:
                df = df[df[col].astype(str) == val]
            else:
                return JSONResponse(status_code=400, content={"error": f"Column '{col}' not found"})

    # Limit rows
    df = df.head(limit)

    # Convert to JSON
    return {"collection": collection, "rows": df.to_dict(orient="records")}
