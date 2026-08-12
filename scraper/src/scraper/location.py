"""Dutch city -> province lookup.

This is public, static reference data (not something derived per vacancy),
used only to fill `province` when a scraper can only read a city/place name
off the page. Unknown cities are left as None rather than guessed.
"""
from __future__ import annotations

CITY_TO_PROVINCE: dict[str, str] = {
    "almere": "Flevoland",
    "lelystad": "Flevoland",
    "duiven": "Gelderland",
    "arnhem": "Gelderland",
    "nijmegen": "Gelderland",
    "ede": "Gelderland",
    "apeldoorn": "Gelderland",
    "beilen": "Drenthe",
    "assen": "Drenthe",
    "emmen": "Drenthe",
    "moerdijk": "Noord-Brabant",
    "valkenswaard": "Noord-Brabant",
    "eindhoven": "Noord-Brabant",
    "tilburg": "Noord-Brabant",
    "breda": "Noord-Brabant",
    "den bosch": "Noord-Brabant",
    "s-hertogenbosch": "Noord-Brabant",
    "oss": "Noord-Brabant",
    "rotterdam": "Zuid-Holland",
    "den haag": "Zuid-Holland",
    "s-gravenhage": "Zuid-Holland",
    "dordrecht": "Zuid-Holland",
    "leiden": "Zuid-Holland",
    "amsterdam": "Noord-Holland",
    "haarlem": "Noord-Holland",
    "alkmaar": "Noord-Holland",
    "zaandam": "Noord-Holland",
    "utrecht": "Utrecht",
    "amersfoort": "Utrecht",
    "groningen": "Groningen",
    "leeuwarden": "Friesland",
    "zwolle": "Overijssel",
    "enschede": "Overijssel",
    "hengelo": "Overijssel",
    "maastricht": "Limburg",
    "venlo": "Limburg",
    "roermond": "Limburg",
    "heerlen": "Limburg",
    "middelburg": "Zeeland",
    "goes": "Zeeland",
    "vlissingen": "Zeeland",
}


def province_for_city(city: str | None) -> str | None:
    if not city:
        return None
    key = city.strip().lower()
    return CITY_TO_PROVINCE.get(key)
