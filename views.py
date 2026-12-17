"""What the page shows at one time: a range that ends today, or one calendar day."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

# Range key -> number of days ending today; None = from the first day of the data.
RANGES = {"today": 1, "7d": 7, "30d": 30, "90d": 90, "all": None}


@dataclass(frozen=True)
class View:
    key: str  # a key of RANGES, or the day as YYYY-MM-DD
    start: date
    end: date
    unit: str  # the step of its series: "hour", "day" or "month"
    today: date

    @classmethod
    def parse(cls, text: str, today: date, first: date) -> View:
        """The view named `text`; `first` is the first day there is data for."""
        if text in RANGES:
            days = RANGES[text]
            start = first if days is None else today - timedelta(days=days - 1)
            unit = "month" if days is None else "hour" if days == 1 else "day"
            return cls(text, start, today, unit, today)
        try:
            day = date.fromisoformat(text)
        except ValueError:
            raise ValueError(f"unknown view {text!r}: one of {', '.join(RANGES)}, or a day as YYYY-MM-DD") from None
        if not first <= day <= today:
            raise ValueError(f"no data for {day}: pick a day from {first} to {today}")
        return cls(day.isoformat(), day, day, "hour", today)

    @property
    def is_day(self) -> bool:
        return self.key not in RANGES

    @property
    def covers(self) -> str:
        """The days the view spans; a range key spans different days on different dates."""
        return f"{self.start}..{self.end}"

    @property
    def age_days(self) -> int:
        """Days between the view's last day and today; 0 for every range."""
        return (self.today - self.end).days
