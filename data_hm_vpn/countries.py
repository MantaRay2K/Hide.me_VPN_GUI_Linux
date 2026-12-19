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
    "lu": "Luxembourg", "my": "Malaysia", "mx": "Mexico", "md": "Moldova",
    "nl": "Netherlands", "nz": "New Zealand", "no": "Norway", "pe": "Peru",
    "ph": "Philippines", "pl": "Poland", "pt": "Portugal", "ro": "Romania",
    "sa": "Saudi Arabia", "rs": "Serbia", "sg": "Singapore", "sk": "Slovakia",
    "za": "South Africa", "kr": "South Korea", "es": "Spain", "se": "Sweden",
    "ch": "Switzerland", "tw": "Taiwan", "th": "Thailand", "tr": "Turkey",
    "ua": "Ukraine", "ae": "United Arab Emirates", "uk": "United Kingdom",
    "us": "United States", "vn": "Vietnam",
}


_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "æ": "ae", "œ": "oe", "ı": "i", "ð": "d", "þ": "th"})


def english_name(code):
    return COUNTRIES.get(code, code.upper())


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
    """Does the search text fit this country: its code, its name here or its English name?"""
    q = fold(query.strip())
    return not q or q in code or q in fold(name_of(code)) or q in fold(english_name(code))
