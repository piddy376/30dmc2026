"""The 35 ECMWF Member and Co-operating States.

`admin` is the Natural Earth ADMIN string; `name` and `group` come from
calendar/data/dates/national_days_2027.json.
"""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class State:
    iso: str
    admin: str
    name: str
    group: Literal["MS", "CS"]


_ROWS = [
    State("at", "Austria", "Austria", "MS"),
    State("be", "Belgium", "Belgium", "MS"),
    State("bg", "Bulgaria", "Bulgaria", "CS"),
    State("hr", "Croatia", "Croatia", "MS"),
    State("cz", "Czechia", "Czechia", "CS"),
    State("dk", "Denmark", "Denmark", "MS"),
    State("ee", "Estonia", "Estonia", "MS"),
    State("fi", "Finland", "Finland", "MS"),
    State("fr", "France", "France", "MS"),
    State("ge", "Georgia", "Georgia", "CS"),
    State("de", "Germany", "Germany", "MS"),
    State("gr", "Greece", "Greece", "MS"),
    State("hu", "Hungary", "Hungary", "CS"),
    State("is", "Iceland", "Iceland", "MS"),
    State("ie", "Ireland", "Ireland", "MS"),
    State("il", "Israel", "Israel", "CS"),
    State("it", "Italy", "Italy", "MS"),
    State("lv", "Latvia", "Latvia", "CS"),
    State("lt", "Lithuania", "Lithuania", "CS"),
    State("lu", "Luxembourg", "Luxembourg", "MS"),
    State("me", "Montenegro", "Montenegro", "CS"),
    State("ma", "Morocco", "Morocco", "CS"),
    State("nl", "Netherlands", "Netherlands", "MS"),
    State("mk", "North Macedonia", "North Macedonia", "CS"),
    State("no", "Norway", "Norway", "MS"),
    State("pt", "Portugal", "Portugal", "MS"),
    State("ro", "Romania", "Romania", "CS"),
    State("rs", "Republic of Serbia", "Serbia", "MS"),
    State("sk", "Slovakia", "Slovakia", "CS"),
    State("si", "Slovenia", "Slovenia", "MS"),
    State("es", "Spain", "Spain", "MS"),
    State("se", "Sweden", "Sweden", "MS"),
    State("ch", "Switzerland", "Switzerland", "MS"),
    State("tr", "Turkey", "Türkiye", "MS"),
    State("gb", "United Kingdom", "United Kingdom", "MS"),
]

STATES: dict[str, State] = {s.iso: s for s in _ROWS}
