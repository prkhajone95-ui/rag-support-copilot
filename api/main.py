from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import admin, analytics, auth, chat, conversations, dashboard, docs, escalations, feedback
from app.db.base import create_all

app = FastAPI(title="Loopline RAG Support Copilot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    create_all()


app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(docs.router)
app.include_router(feedback.router)
app.include_router(analytics.router)
app.include_router(escalations.router)
app.include_router(conversations.router)
app.include_router(admin.router)
app.include_router(dashboard.router)


@app.get("/health")
def health():
    return {"status": "ok"}
