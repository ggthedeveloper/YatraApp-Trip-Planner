# Deployment Guide

## GitHub Pages (Static Client Mode)

YatraApp runs out of the box on GitHub Pages without a backend:
- 0/1 Knapsack DP, OSRM/OSM routing, and client-side 2-Opt TSP + crowd heuristics all run in the browser.
- The navbar badge automatically shows `Client Mode` when `/api/health` is unreachable.

## Full AI/ML Local Server

```bash
pip install -r requirements.txt
cp backend/.env.example backend/.env
python3 backend/server.py
```

Open `http://127.0.0.1:8502/` to enable `GradientBoostingRegressor` predictions and the live Gemini Travel Concierge.
