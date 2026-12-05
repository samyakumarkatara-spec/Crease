"""Franchise name normalization.

IPL teams have been renamed over the years. Stats are grouped by franchise,
so each historical name maps to the franchise's current name.
"""

FRANCHISE = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

SHORT = {
    "Chennai Super Kings": "CSK",
    "Mumbai Indians": "MI",
    "Royal Challengers Bengaluru": "RCB",
    "Kolkata Knight Riders": "KKR",
    "Delhi Capitals": "DC",
    "Punjab Kings": "PBKS",
    "Rajasthan Royals": "RR",
    "Sunrisers Hyderabad": "SRH",
    "Gujarat Titans": "GT",
    "Lucknow Super Giants": "LSG",
    "Deccan Chargers": "DCG",
    "Pune Warriors": "PWI",
    "Gujarat Lions": "GL",
    "Rising Pune Supergiant": "RPS",
    "Kochi Tuskers Kerala": "KTK",
}


def franchise(name: str | None) -> str | None:
    if name is None:
        return None
    return FRANCHISE.get(name, name)


def season_from_date(date_str: str) -> int:
    """Cricsheet season labels are inconsistent ('2007/08' is the 2008 IPL,
    '2020/21' is the 2020 IPL). Every IPL season sits inside one calendar
    year, so the match date's year is the reliable season."""
    return int(date_str[:4])
