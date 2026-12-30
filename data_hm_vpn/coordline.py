"""The coordinates line of the IP block (2.5): latitude and longitude of the place under the addresses.

The numbers come from hide.me's address API (the same answer as the place: `lat` and `long`). One click on the line copies the
two numbers and nothing else (`44.8125, 20.4612`), the form that OpenStreetMap's search box, Google Maps and most map programs
take as they are. This file only decides what the line says; `ipinfo.IpPanel` draws it and has the click. No Qt here.
"""
from data_hm_vpn.i18n import t

DECIMALS = 4                               # four decimals are about 10 metres: far finer than a city-level address lookup is
MASK = "******, ******"                    # what the eye button shows instead of the numbers (they tell the place)


def pair(place):
    """(latitude, longitude) of the place, or None when the answer has none, or numbers that cannot be on the globe."""
    if not place:
        return None
    lat, lon = place.get("lat"), place.get("lon")
    if lat is None or lon is None:
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):       # (also false for nan; inf is out of range)
        return None
    return lat, lon


def number(value):
    """A number as text with four decimals; no \"-0.0000\" for a tiny negative one."""
    text = f"{value:.{DECIMALS}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text


def clipboard_text(place):
    """What a click copies: the two numbers only, \"lat, lon\". Empty when there are none."""
    both = pair(place)
    return f"{number(both[0])}, {number(both[1])}" if both else ""


def line_text(state, place, hidden):
    """(text, copyable) of the line. `state` is the state of the place row: idle, checking, ok or none."""
    if state == "ok" and pair(place):
        if hidden:
            return MASK, False
        lat, lon = pair(place)
        return t("ip.coords_value", lat=number(lat), lon=number(lon)), True
    if state == "checking":
        return t("ip.checking"), False
    if state == "ok" or state == "none":
        return t("ip.none"), False
    return "", False
