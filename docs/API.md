# YatraApp Backend API

Base URL (local): `http://127.0.0.1:8502`

## Endpoints

- `GET /api/health` — Returns backend engine status and active ML model metadata.
- `POST /api/optimize-route` — Accepts `{ "stops": [...] }` and returns 2-Opt TSP ordered stops with `distance_saved_km` and `saved_pct`.
- `POST /api/predict-crowd` — Accepts `{ "stops": [...], "is_weekend": 0|1, "month": 1..12 }` and returns per-stop `crowd_pct`, `crowd_level`, and `est_queue_mins`.
- `POST /api/concierge` — Accepts `{ "itinerary": {...}, "question": "..." }` and returns Gemini-powered travel advice grounded in the itinerary.
