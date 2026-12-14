"""English (US conventions: month/day dates, 12-hour clock in output formats)."""
from ...core.language import DEFAULT_FORMATS, Language
from . import measures, numeral, time

FORMATS = {**DEFAULT_FORMATS, "year": "%Y", "quarter": "%m/%Y", "month": "%m/%Y", "week": "%m/%d/%Y", "day": "%m/%d/%Y",
           "hour": "%m/%d/%Y %I:%M %p", "minute": "%m/%d/%Y %I:%M %p", "second": "%m/%d/%Y %I:%M:%S %p"}

LANGUAGE = Language(
    code="en",
    name="English",
    rules=tuple(numeral.rules + time.rules + measures.duration_rules + measures.measure_rules),
    formats=FORMATS,
    holidays=tuple(time.HOLIDAYS),
    suffix=r"(?:'s)?",
)
