"""Country names by location code (ISO alpha-2, except "uk"). A language file can rename them (country.pl = Polen)."""
import unicodedata

from data_hm_vpn import i18n


# --------------------------------------------------------------------------
# Locations: short code used after "hide.me@"  ->  display name.
# Built from public data on hide.me's network (57 countries). Use the
# "Update list" button to refresh it from hide.me, or edit it by hand.
# --------------------------------------------------------------------------
COUNTRIES = {
    "al": "Albania", "ar": "Argentina", "au": "Australia", "at": "Austria",
    "bd": "Bangladesh", "be": "Belgium", "br": "Brazil", "bg": "Bulgaria",
    "kh": "Cambodia", "ca": "Canada", "cl": "Chile", "co": "Colombia",
    "hr": "Croatia", "cz": "Czechia", "dk": "Denmark", "eg": "Egypt",
    "fi": "Finland", "fr": "France", "de": "Germany", "gr": "Greece",
    "hk": "Hong Kong", "hu": "Hungary", "is": "Iceland", "id": "Indonesia",
    "ie": "Ireland", "it": "Italy", "jp": "Japan", "lt": "Lithuania",
    "lu": "Luxembourg", "my": "Malaysia", "mx": "Mexico", "md": "Moldova", "ma": "Morocco",
    "nl": "Netherlands", "nz": "New Zealand", "no": "Norway", "pe": "Peru",
    "ph": "Philippines", "pl": "Poland", "pt": "Portugal", "ro": "Romania",
    "rs": "Serbia", "sg": "Singapore", "sk": "Slovakia",
    "za": "South Africa", "kr": "South Korea", "es": "Spain", "se": "Sweden",
    "ch": "Switzerland", "tw": "Taiwan", "th": "Thailand", "tr": "Turkey",
    "ua": "Ukraine", "ae": "United Arab Emirates", "uk": "United Kingdom",
    "us": "United States", "vn": "Vietnam",
}


# --------------------------------------------------------------------------
# City / state servers: 41 in 11 countries. The server name goes after the @ exactly like a country code
# (hide.me@miami.service). The US ones carry their state, abbreviated ("Miami, FL"; the full state name is in STATE_OF, for the search).
# --------------------------------------------------------------------------
CITIES = {
    "au": {"melbourne": "Melbourne", "perth": "Perth", "sydney": "Sydney"},
    "ca": {"calgary": "Calgary", "montreal": "Montreal", "toronto": "Toronto", "vancouver": "Vancouver"},
    "fi": {"fi1": "Helsinki #1", "fi2": "Helsinki #2"},
    "fr": {"bordeaux": "Bordeaux", "marseille": "Marseille", "paris": "Paris"},
    "de": {"berlin": "Berlin", "frankfurt1": "Frankfurt #1", "frankfurt2": "Frankfurt #2"},
    "it": {"milan": "Milan", "palermo": "Palermo"},
    "nl": {"amsterdam1": "Amsterdam #1", "amsterdam2": "Amsterdam #2"},
    "es": {"barcelona": "Barcelona", "madrid": "Madrid"},
    "ch": {"zug": "Zug", "zurich": "Zurich"},
    "uk": {"london": "London", "manchester": "Manchester"},
    "us": {"atlanta": "Atlanta, GA", "boston": "Boston, MA", "illinois": "Chicago, IL",
           "dallas": "Dallas, TX", "denver": "Denver, CO", "detroit": "Detroit, MI",
           "houston": "Houston, TX", "kansascity": "Kansas City, MO", "losangeles": "Los Angeles, CA",
           "miami": "Miami, FL", "newyorkcity": "New York City, NY", "phoenix": "Phoenix, AZ",
           "saltlakecity": "Salt Lake City, UT", "sanjose": "San Jose, CA", "seattle": "Seattle, WA",
           "washington-dc": "Washington, D.C."},
}
CITY_NAMES = {city: name for cities in CITIES.values() for city, name in cities.items()}
# The full state of each US server: only the search uses it ("texas" finds Dallas and Houston although the name says "TX").
STATE_OF = {"atlanta": "Georgia", "boston": "Massachusetts", "illinois": "Illinois", "dallas": "Texas", "denver": "Colorado",
            "detroit": "Michigan", "houston": "Texas", "kansascity": "Missouri", "losangeles": "California", "miami": "Florida",
            "newyorkcity": "New York", "phoenix": "Arizona", "saltlakecity": "Utah", "sanjose": "California", "seattle": "Washington",
            "washington-dc": "District of Columbia"}
# The short label of each city server (2.5): the Favorites / Recent chips show it (the chip's flag already shows the country),
# and the compact layout of 3.0 is meant to use it too. 41 labels, all different, none the same as a country code.
SHORT = {"melbourne": "MEL", "perth": "PER", "sydney": "SYD",
         "calgary": "CAL", "montreal": "MTL", "toronto": "TOR", "vancouver": "VAN",
         "fi1": "HEL1", "fi2": "HEL2", "bordeaux": "BOD", "marseille": "MRS", "paris": "PAR",
         "berlin": "BER", "frankfurt1": "FRA1", "frankfurt2": "FRA2", "milan": "MIL", "palermo": "PMO",
         "amsterdam1": "AMS1", "amsterdam2": "AMS2", "barcelona": "BCN", "madrid": "MAD",
         "zug": "ZUG", "zurich": "ZRH", "london": "LON", "manchester": "MAN",
         "atlanta": "ATL", "boston": "BOS", "illinois": "CHI", "dallas": "DAL", "denver": "DEN", "detroit": "DET",
         "houston": "HOU", "kansascity": "KC", "losangeles": "LA", "miami": "MIA", "newyorkcity": "NYC", "phoenix": "PHX",
         "saltlakecity": "SLC", "sanjose": "SJ", "seattle": "SEA", "washington-dc": "DC"}
PARENT = {city: country for country, cities in CITIES.items() for city in cities}


def is_city(code):
    return code in PARENT


def parent_of(code):
    """The country of a city server (the country itself for a country): its flag, its place on the globe."""
    return PARENT.get(code, code)


def cities_of(code):
    """The city server names of a country, in the order of their names."""
    return tuple(sorted(CITIES.get(code, ()), key=lambda city: fold(CITIES[code][city])))


_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "æ": "ae", "œ": "oe", "ı": "i", "ð": "d", "þ": "th"})


def short_label(code):
    """The short text of a chip: 'LA' for a city server, 'RS' for a country (its code)."""
    return SHORT.get(code) or code.upper()


def english_name(code):
    return COUNTRIES.get(code) or CITY_NAMES.get(code) or code.upper()


def place(code):
    """'Serbia (rs)', always in English: the log file uses it."""
    return f"{english_name(code)} ({code})"


def places(codes):
    return ", ".join(place(x) for x in sorted(codes)) or "none"


def name_of(code):
    """The name in the chosen language; English (then the code) when the language has none."""
    return i18n.get(f"country.{code}", english_name(code))


def fold(text):
    """Lower case and without accents: 'Österreich' is found by 'osterreich' and sorts under O."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return plain.casefold().translate(_LETTERS)


def sort_key(code):
    return (fold(name_of(code)), code)


def matches(query, code):
    """Does the search text fit this country: its code, its name here or its English name (a US server: also its full state)?"""
    q = fold(query.strip())
    return not q or q in code or q in fold(name_of(code)) or q in fold(english_name(code)) or q in fold(STATE_OF.get(code, ""))
