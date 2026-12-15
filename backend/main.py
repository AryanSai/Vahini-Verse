from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.routers import concepts, graph, qa
from providers.neo4j_manager import Neo4jManager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    Neo4jManager.close()


app = FastAPI(
    title="VahiniVerse API",
    description="Knowledge Graph & 15-Constellation Explorer for the Vahinis",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graph.router)
app.include_router(concepts.router)
app.include_router(qa.router)


@app.get("/health")
def health():
    return {"status": "ok"}
