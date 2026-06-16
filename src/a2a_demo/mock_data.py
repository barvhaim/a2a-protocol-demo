"""Canned flight data so the demo never depends on a live LLM or external API."""

FLIGHTS: dict[tuple[str, str], list[dict]] = {
    ("TLV", "FCO"): [
        {
            "airline": "ITA Airways",
            "flight_no": "AZ807",
            "depart": "07:25",
            "arrive": "10:55",
            "duration_min": 270,
            "price_usd": 312,
        },
        {
            "airline": "El Al",
            "flight_no": "LY381",
            "depart": "13:40",
            "arrive": "17:10",
            "duration_min": 270,
            "price_usd": 348,
        },
    ],
    ("TLV", "JFK"): [
        {
            "airline": "El Al",
            "flight_no": "LY007",
            "depart": "00:40",
            "arrive": "06:20",
            "duration_min": 700,
            "price_usd": 890,
        },
    ],
    ("TLV", "LHR"): [
        {
            "airline": "British Airways",
            "flight_no": "BA164",
            "depart": "08:55",
            "arrive": "12:25",
            "duration_min": 330,
            "price_usd": 415,
        },
    ],
}

DEFAULT_ROUTE = ("TLV", "FCO")


def lookup(origin: str, destination: str) -> tuple[tuple[str, str], list[dict]]:
    key = (origin.upper(), destination.upper())
    if key in FLIGHTS:
        return key, FLIGHTS[key]
    return DEFAULT_ROUTE, FLIGHTS[DEFAULT_ROUTE]
