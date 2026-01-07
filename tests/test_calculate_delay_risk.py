# tests/test_calculate_delay_risk.py
import pytest
from datetime import datetime, timedelta
from ai_engine_helpers import calculate_delay_risk

def test_due_today_high_risk():
    """
    Teslim tarihi bugün, tahmini 5 saat -> yüksek risk
    """
    now = datetime(2026, 1, 7, 12, 0, 0)
    task = {
        "estimated_hours": 5,
        "due_date": datetime(2026, 1, 7, 17, 0, 0)
    }
    res = calculate_delay_risk(task, now=now)
    assert res["risk_level"] == "high"
    assert pytest.approx(res["estimated_hours"], 0.01) == 5.0
    assert res["available_hours"] == pytest.approx(5.0, rel=1e-3)

def test_due_in_10_days_low_risk():
    """
    Teslim tarihine 10 gün var, tahmini 2 saat -> düşük risk
    """
    now = datetime(2026, 1, 1, 9, 0, 0)
    task = {
        "estimated_hours": 2,
        "due_date": now + timedelta(days=10)
    }
    res = calculate_delay_risk(task, now=now)
    assert res["risk_level"] == "low"
    assert res["available_hours"] >= 10 * 24 - 1  # yaklaşık 240 saat (toleranslı)
    assert pytest.approx(res["estimated_hours"], 0.01) == 2.0

def test_past_due_task():
    """
    Geçmiş tarihli görev -> 'past' dönmeli
    """
    now = datetime(2026, 1, 10, 10, 0, 0)
    task = {
        "estimated_hours": 4,
        "due_date": datetime(2026, 1, 9, 12, 0, 0)  # geçmiş
    }
    res = calculate_delay_risk(task, now=now)
    assert res["risk_level"] == "past"
    assert res["available_hours"] == pytest.approx(0.0, abs=1e-6)
    assert res["estimated_hours"] == pytest.approx(4.0, rel=1e-6)