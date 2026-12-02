from fastapi import FastAPI

app = FastAPI(title="AI Engineering Lab")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
