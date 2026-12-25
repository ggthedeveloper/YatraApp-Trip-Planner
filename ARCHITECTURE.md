# YatraApp Architecture

YatraApp combines a deterministic client-side planner with an optional Python AI/ML backend.

## Optimization Pipeline

1. **0/1 Knapsack DP (Frontend):** Selects the highest-scoring set of attractions within daily sightseeing hours and budget constraints.
2. **2-Opt TSP Route Optimizer (`POST /api/optimize-route`):** Eliminates cross-city backtracking using iterative edge swaps over Haversine distances, with an in-browser fallback (`localOptimize2Opt`).
3. **ML Crowd & Queue Predictor (`POST /api/predict-crowd`):** `GradientBoostingRegressor` predicts crowd density (`5`–`98%`) and estimated queue wait times based on hour, weekend flag, month, category, and popularity score.
4. **AI Travel Concierge (`POST /api/concierge`):** Grounded in the active itinerary JSON using Gemini (`gemini-3.5-flash-lite` with multi-model and local itinerary-grounded fallback).
