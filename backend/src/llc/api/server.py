from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from llc.graph import build_graph

app = FastAPI(title="Language Learning Companion")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_graph = build_graph()


class TurnRequest(BaseModel):
    user_id: str
    message: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/turn")
async def turn(req: TurnRequest) -> dict:
    raise NotImplementedError("Invoke compiled graph with LearnerState, stream agent events")
