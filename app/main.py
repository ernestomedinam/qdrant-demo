"""Small, intentionally transparent Qdrant demo API for classroom use."""

import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient, models

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "classroom_demo")
VECTOR_SIZE = 3

# The three dimensions are deliberately human-readable:
# [animal-ness, food-ness, technology-ness]. This is a teaching toy,
# not an embedding model. Real applications use learned embeddings.
SAMPLE_POINTS = [
    (1, [0.95, 0.05, 0.05], "Golden retriever", "A friendly dog that loves walks and playing fetch.", "animals"),
    (2, [0.92, 0.08, 0.03], "Red fox", "A clever wild animal with a bushy tail.", "animals"),
    (3, [0.05, 0.10, 0.94], "Laptop computer", "A portable computer for coding, writing, and browsing.", "technology"),
    (4, [0.04, 0.08, 0.96], "Smartphone", "A pocket-sized device for calls, apps, and photos.", "technology"),
    (5, [0.05, 0.95, 0.08], "Sourdough bread", "A tangy loaf made with a fermented starter.", "food"),
    (6, [0.08, 0.92, 0.10], "Apple pie", "A baked dessert filled with spiced apples.", "food"),
    (7, [0.55, 0.42, 0.03], "Honey bee", "An insect that visits flowers and helps pollinate crops.", "nature"),
    (8, [0.08, 0.45, 0.82], "Smart fridge", "A kitchen appliance that can track groceries and connect to apps.", "technology"),
    (9, [0.45, 0.50, 0.05], "Garden tomato", "A fruit often used as a vegetable in salads and sauces.", "food"),
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Create a client on startup, but leave the collection empty until students
    # press Seed. This makes the first interaction visible in the Qdrant UI.
    app.state.qdrant = QdrantClient(url=QDRANT_URL)
    yield
    app.state.qdrant.close()


app = FastAPI(
    title="Qdrant Classroom Demo",
    description=(
        "A tiny API for inserting points and querying a 3-D teaching dataset. "
        "Use the Qdrant dashboard at http://localhost:6333/dashboard to inspect it."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


class QueryRequest(BaseModel):
    vector: list[float] = Field(
        min_length=VECTOR_SIZE,
        max_length=VECTOR_SIZE,
        description="Three coordinates: [animal-ness, food-ness, technology-ness]",
        examples=[[0.9, 0.1, 0.05]],
    )
    limit: Annotated[int, Field(ge=1, le=20)] = 3
    category: str | None = Field(default=None, description="Optional payload filter")


class AddPointRequest(BaseModel):
    id: int = Field(ge=1, description="Unique integer point ID")
    vector: list[float] = Field(
        min_length=VECTOR_SIZE,
        max_length=VECTOR_SIZE,
        description="Three coordinates: [animal-ness, food-ness, technology-ness]",
        examples=[[0.98, 0.02, 0.01]],
    )
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    category: str = Field(min_length=1, description="Payload value, e.g. animals")


def client() -> QdrantClient:
    return app.state.qdrant


def ensure_collection() -> None:
    if not client().collection_exists(COLLECTION_NAME):
        raise HTTPException(status_code=409, detail="Collection is empty. Call POST /seed first.")


@app.get("/")
def home():
    return {
        "message": "Welcome! Seed the demo, then query it.",
        "docs": "/docs",
        "qdrant_dashboard": "http://localhost:6333/dashboard",
        "seed": "POST /seed",
        "query": "POST /query",
    }


@app.get("/health")
def health():
    try:
        client().get_collections()
        return {"status": "ok", "qdrant": QDRANT_URL}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Qdrant is unavailable: {exc}") from exc


@app.post("/seed")
def seed():
    """Create/recreate the demo collection and insert its nine example points."""
    if client().collection_exists(COLLECTION_NAME):
        client().delete_collection(COLLECTION_NAME)

    client().create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(size=VECTOR_SIZE, distance=models.Distance.COSINE),
    )
    client().upsert(
        collection_name=COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=point_id,
                vector=vector,
                payload={"title": title, "text": text, "category": category},
            )
            for point_id, vector, title, text, category in SAMPLE_POINTS
        ],
        wait=True,
    )
    return {"collection": COLLECTION_NAME, "inserted": len(SAMPLE_POINTS), "distance": "Cosine"}


@app.get("/collection")
def collection_info():
    ensure_collection()
    info = client().get_collection(COLLECTION_NAME)
    return {
        "name": COLLECTION_NAME,
        "points_count": info.points_count,
        "vectors": {"size": VECTOR_SIZE, "distance": "Cosine"},
    }


@app.post("/points")
def add_point(point: AddPointRequest):
    """Insert a new point; if the ID exists, Qdrant upserts (replaces) it."""
    ensure_collection()
    already_exists = client().retrieve(
        collection_name=COLLECTION_NAME,
        ids=[point.id],
        with_payload=False,
        with_vectors=False,
    )
    client().upsert(
        collection_name=COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=point.id,
                vector=point.vector,
                payload={"title": point.title, "text": point.text, "category": point.category},
            )
        ],
        wait=True,
    )
    return {
        "id": point.id,
        "operation": "updated existing point" if already_exists else "inserted new point",
        "collection": COLLECTION_NAME,
    }


@app.post("/query")
def query(request: QueryRequest):
    ensure_collection()

    query_filter = None
    if request.category:
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="category", match=models.MatchValue(value=request.category)
                )
            ]
        )

    result = client().query_points(
        collection_name=COLLECTION_NAME,
        query=request.vector,
        query_filter=query_filter,
        limit=request.limit,
        with_payload=True,
    )
    return {
        "query_vector": request.vector,
        "metric": "Cosine similarity (higher score is closer)",
        "matches": [
            {"id": point.id, "score": point.score, **(point.payload or {})}
            for point in result.points
        ],
    }
