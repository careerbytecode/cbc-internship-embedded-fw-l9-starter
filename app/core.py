"""The core of the battery life planner: the currents of your Level 2 logger board (awake 20 mA, asleep 0.1 mA) and
the duty cycle sum of your Day 9 sketch, in plain Python. No web code here."""
import random

import fw2_data as DD

from app.my_set import SET   # Day 1 writes app/my_set.py with your set number;      # your set number: the client
TITLE = "Battery life planner"
AWAKE_MA, SLEEP_MA = 20.0, 0.1
FIELDS = {"wake_every_s": {"type": "int", "min": 1, "max": 3600}, "awake_ms": {"type": "int", "min": 1, "max": 5000},
          "battery_mah": {"type": "int", "min": 100, "max": 20000}}


def predict(x):
    """x = wake_every_s, awake_ms and battery_mah. Returns label, score (days, max 100) and the why."""
    period_ms = x["wake_every_s"] * 1000; on = min(x["awake_ms"], period_ms)
    avg = (AWAKE_MA * on + SLEEP_MA * (period_ms - on)) / period_ms
    days = x["battery_mah"] / avg / 24
    label = "months" if days >= 90 else "weeks" if days >= 14 else "days"
    why = [f"average current {avg:.3f} mA", f"about {days:.0f} days on {x['battery_mah']} mAh"]
    if label != "months":
        why.append("wake less often or stay awake shorter to reach months")
    return {"label": label, "score": int(min(100, days)), "why": why}


def sample(s, k):
    """A real-looking wake plan for set s: a logger that wakes every few seconds to minutes."""
    r = random.Random(5700 + 31 * s + k)
    return {"wake_every_s": r.choice([1, 2, 5, 10, 30, 60, 300]), "awake_ms": r.choice([5, 20, 50, 200, 800]), "battery_mah": r.choice([1000, 2000, 2400, 5000])}


CASES = [   # 8 cases the hardware lead checked: always awake is days, a rare short wake is months
    ({"wake_every_s": 1, "awake_ms": 1000, "battery_mah": 2000}, "days"),
    ({"wake_every_s": 1, "awake_ms": 5000, "battery_mah": 1000}, "days"),
    ({"wake_every_s": 2, "awake_ms": 2000, "battery_mah": 2400}, "days"),
    ({"wake_every_s": 1, "awake_ms": 900, "battery_mah": 500}, "days"),
    ({"wake_every_s": 600, "awake_ms": 50, "battery_mah": 2000}, "months"),
    ({"wake_every_s": 3600, "awake_ms": 200, "battery_mah": 1000}, "months"),
    ({"wake_every_s": 300, "awake_ms": 20, "battery_mah": 5000}, "months"),
    ({"wake_every_s": 60, "awake_ms": 10, "battery_mah": 2400}, "months"),
]
