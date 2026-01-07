from datetime import datetime
import math

def calculate_delay_risk(task, now=None, work_hours_per_day=6.0, utilization_factor=0.6):
    """
    Basit gecikme riski hesaplayıcısı.

    returns: dict {
      "risk_level": "high"|"low"|"past",
      "available_hours": float,
      "estimated_hours": float,
      "days_until_due": float
    }
    """
    if now is None:
        now = datetime.utcnow()

    # normalize due_date
    due = task.get("due_date")
    if isinstance(due, str):
        try:
            due = datetime.fromisoformat(due)
        except Exception:
            raise ValueError("due_date must be ISO string or datetime")

    if not isinstance(due, datetime):
        raise ValueError("due_date must be datetime or ISO string")

    estimated = float(task.get("estimated_hours", 0.0))

    seconds_left = (due - now).total_seconds()
    days_until_due = max(seconds_left / (3600*24), 0.0)
    available_hours = max(seconds_left / 3600.0, 0.0)

    if seconds_left < 0:
        return {
            "risk_level": "past",
            "available_hours": available_hours,
            "estimated_hours": estimated,
            "days_until_due": days_until_due
        }

    # conservative effective hours available considering utilization
    effective_available = available_hours * utilization_factor

    if effective_available < estimated:
        return {
            "risk_level": "high",
            "available_hours": available_hours,
            "estimated_hours": estimated,
            "days_until_due": days_until_due
        }

    return {
        "risk_level": "low",
        "available_hours": available_hours,
        "estimated_hours": estimated,
        "days_until_due": days_until_due
    }