from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from .chat import ChatRequest, stream

app = FastAPI(title="AI Engineering Lab")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        stream(request.message, request.mode),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
