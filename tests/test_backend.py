"""Unit tests for YatraApp AI/ML backend (2-Opt TSP, Crowd ML, Gemini Concierge)."""

from backend.ml_engine import CROWD_MODEL, ask_gemini_concierge, optimize_route_2opt


def test_2opt_tsp_improves_crisscross_route():
    # Criss-cross Delhi points
    stops = [
        {"id": "a", "name": "Qutub Minar", "lat": 28.5245, "lng": 77.1855},
        {"id": "b", "name": "Red Fort", "lat": 28.6562, "lng": 77.2410},
        {"id": "c", "name": "Lotus Temple", "lat": 28.5535, "lng": 77.2588},
        {"id": "d", "name": "Chandni Chowk", "lat": 28.6560, "lng": 77.2300},
    ]
    res = optimize_route_2opt(stops)
    assert res["optimized_distance_km"] <= res["original_distance_km"]
    assert len(res["ordered_stops"]) == 4


def test_crowd_predictor_returns_valid_bounds():
    pred = CROWD_MODEL.predict_stop(cat="Heritage", hour=11, is_weekend=True, month=12, score=95)
    assert 5 <= pred["crowd_pct"] <= 98
    assert pred["crowd_level"] in ("Low", "Moderate", "High")
    assert pred["est_queue_mins"] >= 0


def test_concierge_handles_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res = ask_gemini_concierge({"city": "New Delhi", "days": 2}, "Best food?")
    assert "answer" in res

def test_haversine_zero_for_same_point():
    from backend.ml_engine import haversine_km
    assert haversine_km(28.6139, 77.2090, 28.6139, 77.2090) == 0.0

def test_haversine_known_delhi_agra_distance():
    from backend.ml_engine import haversine_km
    dist = haversine_km(28.6139, 77.2090, 27.1767, 78.0081)
    assert 165.0 < dist < 195.0

def test_estimate_route_distance_empty_and_single():
    from backend.ml_engine import estimate_route_distance_km
    assert estimate_route_distance_km([]) == 0.0
    assert estimate_route_distance_km([{"lat": 28.6, "lng": 77.2}]) == 0.0

def test_2opt_preserves_short_routes():
    from backend.ml_engine import optimize_route_2opt
    two = [{"id": "a", "lat": 28.6, "lng": 77.2}, {"id": "b", "lat": 28.7, "lng": 77.3}]
    res = optimize_route_2opt(two)
    assert [s["id"] for s in res["ordered_stops"]] == ["a", "b"]
    assert res["distance_saved_km"] == 0.0

def test_2opt_preserves_all_stop_ids():
    from backend.ml_engine import optimize_route_2opt
    stops = [
        {"id": "s1", "lat": 28.52, "lng": 77.18},
        {"id": "s2", "lat": 28.65, "lng": 77.24},
        {"id": "s3", "lat": 28.55, "lng": 77.25},
        {"id": "s4", "lat": 28.61, "lng": 77.22},
    ]
    res = optimize_route_2opt(stops)
    assert sorted(s["id"] for s in res["ordered_stops"]) == ["s1", "s2", "s3", "s4"]

def test_crowd_predictor_queue_time_nonnegative():
    res = CROWD_MODEL.predict(hour=7, is_weekend=0, month=2, category="Nature", popularity_score=60)
    assert res["est_queue_mins"] >= 0

def test_crowd_predictor_level_labels():
    res = CROWD_MODEL.predict(hour=17, is_weekend=1, month=12, category="Spiritual", popularity_score=95)
    assert res["crowd_level"] in {"Low", "Moderate", "High"}

def test_crowd_predictor_weekend_higher_than_early_weekday():
    early_wk = CROWD_MODEL.predict(hour=7, is_weekend=0, month=6, category="Museum", popularity_score=70)
    peak_we = CROWD_MODEL.predict(hour=12, is_weekend=1, month=12, category="Heritage", popularity_score=96)
    assert peak_we["crowd_pct"] >= early_wk["crowd_pct"]

def test_crowd_predictor_batch_maps_all_ids():
    stops = [
        {"id": "qutub", "hour": 9, "cat": "Heritage", "score": 95},
        {"id": "lotus", "hour": 12, "cat": "Spiritual", "score": 90},
    ]
    preds = CROWD_MODEL.predict_batch(stops, is_weekend=1, month=12)
    assert set(preds.keys()) == {"qutub", "lotus"}

def test_crowd_predictor_unknown_category_handled():
    res = CROWD_MODEL.predict(hour=11, is_weekend=0, month=10, category="CustomCategory", popularity_score=80)
    assert 5 <= res["crowd_pct"] <= 98

def test_local_concierge_fallback_mentions_city():
    from backend.ml_engine import _build_local_concierge_fallback
    txt = _build_local_concierge_fallback({"city": "Jaipur", "stops": [{"name": "Hawa Mahal"}]}, "Food tips?")
    assert "Jaipur" in txt and "Hawa Mahal" in txt

def test_local_concierge_fallback_high_crowd_advice():
    from backend.ml_engine import _build_local_concierge_fallback
    txt = _build_local_concierge_fallback(
        {"city": "Delhi", "stops": [{"name": "Red Fort", "crowd": "85% (High)"}]},
        "Crowd advice?"
    )
    assert "Red Fort" in txt

def test_backend_config_constants():
    from backend.config import DEFAULT_HOST, DEFAULT_PORT, GEMINI_MODELS
    assert DEFAULT_HOST == "127.0.0.1"
    assert isinstance(DEFAULT_PORT, int)
    assert len(GEMINI_MODELS) >= 1

def test_2opt_saved_percentage_bounds():
    from backend.ml_engine import optimize_route_2opt
    stops = [
        {"id": "a", "lat": 28.50, "lng": 77.10},
        {"id": "b", "lat": 28.70, "lng": 77.30},
        {"id": "c", "lat": 28.51, "lng": 77.11},
        {"id": "d", "lat": 28.69, "lng": 77.29},
    ]
    res = optimize_route_2opt(stops)
    assert 0.0 <= res["saved_pct"] <= 100.0

def test_crowd_predictor_extreme_hours():
    morning = CROWD_MODEL.predict(hour=6, is_weekend=0, month=1, category="Scenic", popularity_score=75)
    evening = CROWD_MODEL.predict(hour=20, is_weekend=1, month=11, category="Food", popularity_score=88)
    assert 5 <= morning["crowd_pct"] <= 98
    assert 5 <= evening["crowd_pct"] <= 98
