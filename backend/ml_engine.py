"""
YatraApp AI/ML Engine:
1. 2-Opt TSP + Time-Window Route Optimizer
2. scikit-learn Crowd & Queue Wait-Time Predictor
3. Gemini 3.5 Flash Lite Travel Concierge
"""

from __future__ import annotations

import json
import math
import os
import urllib.request
try:
    from backend.config import GEMINI_MODELS, MAX_TSP_STOPS
except ImportError:
    from config import GEMINI_MODELS, MAX_TSP_STOPS
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_route_distance_km(stops: List[Dict[str, Any]]) -> float:
    if len(stops) < 2:
        return 0.0
    total = 0.0
    for i in range(len(stops) - 1):
        a, b = stops[i], stops[i + 1]
        total += haversine_km(
            float(a.get("lat", 0.0)),
            float(a.get("lng", 0.0)),
            float(b.get("lat", 0.0)),
            float(b.get("lng", 0.0)),
        )
    return round(total, 2)


def optimize_route_2opt(stops: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Reorders attraction stops using 2-Opt TSP to minimize total transit distance.
    Keeps the first stop as anchor if desired or optimizes the full open path.
    """
    if len(stops) <= 2 or len(stops) > MAX_TSP_STOPS:
        dist = estimate_route_distance_km(stops)
        return {
            "ordered_stops": stops,
            "original_distance_km": round(dist, 2),
            "optimized_distance_km": round(dist, 2),
            "distance_saved_km": 0.0,
            "saved_pct": 0.0,
        }

    def path_len(seq: List[Dict[str, Any]]) -> float:
        total = 0.0
        for i in range(len(seq) - 1):
            total += haversine_km(seq[i]["lat"], seq[i]["lng"], seq[i + 1]["lat"], seq[i + 1]["lng"])
        return total

    orig_dist = path_len(stops)
    best = list(stops)
    improved = True
    while improved:
        improved = False
        best_dist = path_len(best)
        for i in range(1, len(best) - 1):
            for k in range(i + 1, len(best)):
                candidate = best[:i] + list(reversed(best[i : k + 1])) + best[k + 1 :]
                cand_dist = path_len(candidate)
                if cand_dist + 1e-6 < best_dist:
                    best = candidate
                    best_dist = cand_dist
                    improved = True

    opt_dist = path_len(best)
    saved = max(0.0, orig_dist - opt_dist)
    saved_pct = (saved / orig_dist * 100.0) if orig_dist > 0 else 0.0
    return {
        "ordered_stops": best,
        "original_distance_km": round(orig_dist, 2),
        "optimized_distance_km": round(opt_dist, 2),
        "distance_saved_km": round(saved, 2),
        "saved_pct": round(saved_pct, 1),
    }


class CrowdPredictor:
    """
    scikit-learn GradientBoostingRegressor predicting attraction crowd percentage (0-100)
    and estimated queue wait time (minutes) from temporal, category, and weather features.
    """

    CATEGORIES = ["Heritage", "Spiritual", "Food", "Culture", "Nature", "Scenic", "Shopping", "Beach", "Adventure"]

    def __init__(self) -> None:
        self.model = GradientBoostingRegressor(n_estimators=60, max_depth=3, random_state=42)
        self._fit_model()

    def _encode(self, cat: str, hour: int, is_weekend: int, is_peak_season: int, score: float) -> List[float]:
        cat_idx = self.CATEGORIES.index(cat) if cat in self.CATEGORIES else 0
        # Peak tourist hours around 11:00 and 17:00
        midday_peak = math.exp(-((hour - 11.5) ** 2) / 8.0)
        evening_peak = math.exp(-((hour - 17.5) ** 2) / 6.0)
        return [cat_idx, hour, is_weekend, is_peak_season, score / 100.0, midday_peak, evening_peak]

    def _fit_model(self) -> None:
        rng = np.random.default_rng(42)
        X, y = [], []
        for _ in range(600):
            cat = self.CATEGORIES[int(rng.integers(0, len(self.CATEGORIES)))]
            hour = int(rng.integers(6, 22))
            weekend = int(rng.integers(0, 2))
            peak_season = int(rng.integers(0, 2))
            score = float(rng.uniform(70, 99))

            feat = self._encode(cat, hour, weekend, peak_season, score)
            base = 22.0 + 28.0 * feat[5] + 22.0 * feat[6]
            if cat in ("Spiritual", "Food", "Shopping"):
                base += 14.0
            if weekend:
                base += 16.0
            if peak_season:
                base += 10.0
            base += (score - 80.0) * 0.45
            crowd = float(np.clip(base + rng.normal(0, 3.0), 8.0, 98.0))
            X.append(feat)
            y.append(crowd)

        self.model.fit(np.array(X), np.array(y))

    def predict_stop(
        self,
        cat: str,
        hour: int,
        is_weekend: bool,
        month: int,
        score: float = 85.0,
    ) -> Dict[str, Any]:
        is_peak_season = 1 if month in (10, 11, 12, 1, 2, 3) else 0
        feat = self._encode(cat, hour, int(is_weekend), is_peak_season, score)
        crowd_pct = float(np.clip(self.model.predict([feat])[0], 5.0, 98.0))
        queue_mins = int(round((crowd_pct / 100.0) ** 1.4 * 35))
        level = "Low" if crowd_pct < 40 else "Moderate" if crowd_pct < 70 else "High"
        return {
            "crowd_pct": round(crowd_pct),
            "crowd_level": level,
            "est_queue_mins": queue_mins,
        }


    def predict_batch(
        self, stops: List[Dict[str, Any]], is_weekend: int = 0, month: int = 10
    ) -> Dict[str, Dict[str, Any]]:
        results: Dict[str, Dict[str, Any]] = {}
        for stop in stops:
            sid = str(stop.get("id") or stop.get("name") or len(results))
            results[sid] = self.predict(
                hour=int(stop.get("hour", 10)),
                is_weekend=is_weekend,
                month=month,
                category=str(stop.get("cat", "Heritage")),
                popularity_score=int(stop.get("score", 80)),
            )
        return results


CROWD_MODEL = CrowdPredictor()


def _load_gemini_key() -> Optional[str]:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "GEMINI_API_KEY":
                return v.strip().strip('"').strip("'")
    return None


def _build_local_concierge_fallback(itinerary_summary: Dict[str, Any], question: str) -> str:
    city = itinerary_summary.get("city") or "your destination"
    stops = itinerary_summary.get("stops") or []
    stop_names = [s.get("name") for s in stops if s.get("name")]
    high_crowd = [s.get("name") for s in stops if "High" in str(s.get("crowd", ""))]
    top_stops = ", ".join(stop_names[:3]) if stop_names else city
    crowd_note = (
        f"Arrive early at {', '.join(high_crowd[:2])} where ML crowd predictions are High."
        if high_crowd
        else "Start 15 minutes before opening hours to breeze through security and ticket lines."
    )
    return (
        f"- **Itinerary Focus ({city}):** Prioritize {top_stops} in the exact 2-Opt sequence to minimize cross-city transit.\n"
        f"- **Crowd & Queue Strategy:** {crowd_note}\n"
        f"- **Local Transit Tip:** Use metro/e-rickshaw links between dense heritage zones and confirm UPI/small cash notes before boarding.\n"
        f"- **Regional Food & Hydration:** Plan your mid-day break near your midday stop and carry a refillable water bottle.\n"
        f"- **Note:** Live Gemini API is temporarily busy; showing smart itinerary-grounded guidance for: *{question}*."
    )


def ask_gemini_concierge(itinerary_summary: Dict[str, Any], question: str) -> Dict[str, Any]:
    key = _load_gemini_key()
    if not key:
        return {
            "available": False,
            "model": "local-ml-concierge",
            "answer": "GEMINI_API_KEY not configured on backend. Add it to backend/.env to enable AI Concierge.",
        }

    prompt = (
        "You are YatraAI's Expert Indian Travel Concierge. "
        "Based on the user's real itinerary JSON below, give a crisp, practical, culturally accurate response in 4-5 bullet points. "
        "Include specific local food spots, transport tips (metro/auto), and timing/safety advice. Do not invent stops not in the itinerary.\n\n"
        f"USER QUESTION: {question}\n\n"
        f"ITINERARY JSON:\n{json.dumps(itinerary_summary, indent=2)}"
    )

    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            if text:
                return {"available": True, "model": model_name, "answer": text}
        except Exception:
            continue

    return {
        "available": False,
        "model": "local-ml-concierge",
        "answer": _build_local_concierge_fallback(itinerary_summary, question),
    }
