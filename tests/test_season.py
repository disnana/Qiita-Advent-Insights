from datetime import date
from advent_insights.season import choose

def test_schedule():
    assert choose(date(2026,12,20)) == "daily"
    assert choose(date(2026,12,21)) == "weekly"
    assert choose(date(2026,12,22),True) == "daily"
    assert choose(date(2026,12,26),True) == "final"
    assert choose(date(2027,1,1)) == "final"
