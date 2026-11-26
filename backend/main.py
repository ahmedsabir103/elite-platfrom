from fastapi import FastAPI

app = FastAPI(title="Elite Platform")


@app.get("/")
def home():
    return {"message": "مرحبًا من خادم مبادرة النخبة"}


@app.get("/api/health")
def health():
    return {"status": "ok"}