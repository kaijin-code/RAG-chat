from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import auth, chat, conversations, documents, stats
from auth.database import init_db
from core.pipeline import RAGPipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    app.state.pipeline = RAGPipeline()
    yield


app = FastAPI(title="RAG Knowledge Base API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(documents.router)
app.include_router(stats.router)
