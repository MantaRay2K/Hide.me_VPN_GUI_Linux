"""Places on the globe for the city / state servers, and the one country node that is not a hub city.

Nothing here imports Qt. `globe.bin` knows the countries (one hub city each); this file adds the 41 city and state
servers (the same codes as `countries.CITIES`) so that the globe can put its marker on Miami and not on "the
United States". The English names are the ones of `countries.CITY_NAMES`.

The general United States node (the US row itself, not one of its states) sits in the middle of the mainland:
the centre of the 48 states was worked out from the map dots (Alaska, Hawaii and the islands left out) as
39.83 N, 98.73 W, and then moved north-west to 41.55 N, 99.55 W, so that it stays at least 4.5 degrees
(about 500 km) away from every state node (the nearest, Kansas City, is 3.3 degrees from the plain centre).
"""
import math

# code -> (latitude, longitude) of the city of the server
CITY_POINTS = {
    "melbourne": (-37.81, 144.96), "perth": (-31.95, 115.86), "sydney": (-33.87, 151.21),
    "calgary": (51.05, -114.07), "montreal": (45.50, -73.57), "toronto": (43.65, -79.38), "vancouver": (49.28, -123.12),
    "fi1": (60.17, 24.94), "fi2": (60.17, 24.94),
    "bordeaux": (44.84, -0.58), "marseille": (43.30, 5.37), "paris": (48.86, 2.35),
    "berlin": (52.52, 13.40), "frankfurt1": (50.11, 8.68), "frankfurt2": (50.11, 8.68),
    "milan": (45.46, 9.19), "palermo": (38.12, 13.36),
    "amsterdam1": (52.37, 4.90), "amsterdam2": (52.37, 4.90),
    "barcelona": (41.39, 2.17), "madrid": (40.42, -3.70),
    "zug": (47.17, 8.52), "zurich": (47.38, 8.54),
    "london": (51.51, -0.13), "manchester": (53.48, -2.24),
    "atlanta": (33.75, -84.39), "boston": (42.36, -71.06), "illinois": (41.88, -87.63),
    "dallas": (32.78, -96.80), "denver": (39.74, -104.99), "detroit": (42.33, -83.05),
    "houston": (29.76, -95.37), "kansascity": (39.10, -94.58), "losangeles": (34.05, -118.24),
    "miami": (25.76, -80.19), "newyorkcity": (40.71, -74.01), "phoenix": (33.45, -112.07),
    "saltlakecity": (40.76, -111.89), "sanjose": (37.34, -121.89), "seattle": (47.61, -122.33),
    "washington-dc": (38.91, -77.04),
}

# a country node that is not the hub city of globe.bin: code -> (latitude, longitude)
COUNTRY_POINTS = {
    "us": (41.55, -99.55),
}

MIN_GAP = 4.5       # degrees: the least distance between the general US node and any state node


def degrees_between(a, b):
    """Angle in degrees between two (lat, lon) points on the globe."""
    la1, lo1, la2, lo2 = (math.radians(v) for v in (*a, *b))
    c = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(lo1 - lo2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def point_of(code):
    """(lat, lon) of a city server or of an overridden country node, or None (then globe.bin's hub city is used)."""
    return CITY_POINTS.get(code) or COUNTRY_POINTS.get(code)
