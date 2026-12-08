# Qdrant: visual vector search classroom lab

A small local environment for exploring a vector database. Docker Compose starts:

- **Qdrant** — stores vectors and payloads; its browser dashboard is at **<http://localhost:6333/dashboard>**.
- **Python demo API** — seeds a tiny dataset and runs vector queries at **<http://localhost:8000>**. Interactive API docs: **<http://localhost:8000/docs>**.

The sample vectors have three intentionally understandable dimensions:

`[animal-ness, food-ness, technology-ness]`

For example, `[0.9, 0.1, 0.05]` should retrieve animal-like points. This makes the mechanics visible; it is **not** a real text embedding model. Real semantic search applications use an embedding model to turn text into vectors.

## Start the lab

Requires Docker with the Compose plugin.

```bash
docker compose up --build
```

Leave that terminal running. Open the Qdrant dashboard at <http://localhost:6333/dashboard>. At first there is no collection: this is a good chance to show that the Python API and the database are separate services.

## Guided visual walkthrough

1. In the dashboard, look at **Collections**. It should be empty.
2. In another tab, open <http://localhost:8000/docs> and run **POST `/seed`** (“Try it out” → “Execute”). This creates `classroom_demo` and inserts nine points.
3. Return to the dashboard and open `classroom_demo`. Explore the point count, vector configuration (3 dimensions, Cosine), individual vectors, and payload fields (`title`, `text`, and `category`).
4. In `/docs`, run **POST `/query`** with this body:

   ```json
   {"vector": [0.9, 0.1, 0.05], "limit": 4}
   ```

   The closest animal-like examples should appear first. Compare their scores and then try `[0.05, 0.1, 0.95]` for technology-like results or `[0.05, 0.95, 0.08]` for food-like results.
5. Add a payload filter by setting `category` to `technology` (or `animals`, `food`, `nature`). Compare the filtered results with the unfiltered query.
6. Re-run `/seed` to reset the collection. It deletes and recreates this demo collection, which is useful for repeating the lab.

## Add points after the first demo

The dashboard is great for **inspecting** collections, vectors, and payloads. To make the learning activity repeatable, add points through the API's **POST `/points`** endpoint in `/docs` (click “Try it out” → “Execute”). This teaches that an application writes points to Qdrant, while the dashboard helps students observe the result.

Example point to add (ID `10` is unused after seeding):

```json
{
  "id": 10,
  "vector": [0.98, 0.02, 0.01],
  "title": "Border collie",
  "text": "An energetic dog known for learning tricks and herding sheep.",
  "category": "animals"
}
```

After executing:

1. Refresh `classroom_demo` in the Qdrant dashboard and inspect the point's vector and payload.
2. Check **GET `/collection`**; the point count should increase from 9 to 10.
3. Run **POST `/query`** with `[0.9, 0.1, 0.05]`; the new point should appear among nearby animal-like results. Try the `animals` category filter too.
4. Change the point's vector to `[0.02, 0.05, 0.98]` and submit the same ID again. Qdrant upserts by ID, so this replaces the old point rather than increasing the count; query again to see its new neighborhood.

The API validates that every vector has exactly three coordinates. For hands-on dashboard editing, use the Qdrant UI's collection/point actions if available in the Qdrant version in use; the exact controls can vary. The `/points` endpoint is the stable, documented way to run this lab and explicitly demonstrates application-side insertion.

## Other ways to query

The API uses `POST /query`; the optional filter is a payload filter, not another vector dimension.

```bash
curl -s http://localhost:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"vector":[0.9,0.1,0.05],"limit":4}'
```

You can also inspect the collection and points through Qdrant's REST API:

```bash
curl http://localhost:6333/collections/classroom_demo
curl -X POST http://localhost:6333/collections/classroom_demo/points/scroll \
  -H 'Content-Type: application/json' \
  -d '{"limit":10,"with_payload":true,"with_vector":true}'
```

## Talking points

- A **point** is an ID, a vector, and optional **payload** (metadata).
- A **collection** has a vector size and distance metric; points inserted into it must follow that schema.
- A vector query asks for nearby vectors. Here we use **Cosine similarity**; larger returned scores mean more similar vectors.
- Payload filters narrow the candidate set using ordinary structured fields.
- Our hand-authored coordinates make the UI and distance behavior easy to see, but they do not understand language. A real RAG system embeds document chunks and user questions with the same embedding model before searching.

## Stop and reset

Stop services with `Ctrl+C`, then remove the containers:

```bash
docker compose down
```

The named `qdrant_storage` volume keeps data between restarts. To remove the stored demo data too:

```bash
docker compose down -v
```

The Python API docs are generated by FastAPI at `/docs`; Qdrant itself is available directly on port 6333, including its dashboard and REST API. This local teaching setup has no authentication and should not be exposed to an untrusted network.
