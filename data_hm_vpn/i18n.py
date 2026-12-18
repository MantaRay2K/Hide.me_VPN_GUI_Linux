"""Translations: t("key") gives the text in the chosen language. No Qt in here.

Every language is one text file in data_hm_vpn/locale/ named by its code (en.txt, de.txt,
pt_BR.txt). Lines look like  key = text ; empty lines and lines starting with # are ignored;
\\n inside a text is a line break; {name} is a place the program fills in. The first line of
a file, _name = Deutsch, is the language's own name for the menu. English is the fallback: a
key missing (or empty) in another language shows the English text, and a key missing everywhere
shows the key itself, so a mistake in a translation is visible but never crashes the app.
A "locale" folder next to the AppImage (config.USER_DIR) is read too and wins over the built-in one.
"""
import re

from data_hm_vpn import config

LOCALE_DIR = config.DATA_DIR / "locale"
DEFAULT = "en"
NAME_KEY = "_name"
_CODE = re.compile(r"^[a-z]{2,3}(_[A-Z]{2})?$")   # en, de, pt_BR
_HOLE = re.compile(r"\{(\w+)\}")                    # {name}

_english = None     # filled when first needed
_strings = {}       # the chosen language (empty while English is chosen)
_code = DEFAULT


def parse(text):
    """Turn the text of a language file into a dict."""
    found = {}
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key:
            found[key] = value.strip().replace("\\n", "\n")
    return found


def read_file(path):
    try:
        return parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return {}


def locale_dirs():
    """Built-in folder first, then the one next to the AppImage (if it is a different folder)."""
    dirs = [LOCALE_DIR]
    extra = config.USER_DIR / "locale"
    if extra.is_dir() and extra.resolve() != LOCALE_DIR.resolve():
        dirs.append(extra)
    return dirs


def load(code):
    """All texts of one language (a later folder overrides an earlier one)."""
    found = {}
    if _CODE.match(code):
        for folder in locale_dirs():
            found.update(read_file(folder / f"{code}.txt"))
    return found


def languages():
    """{code: own name} of every usable language file, English first, then by name."""
    names = {}
    for folder in locale_dirs():
        try:
            files = sorted(folder.glob("*.txt"))
        except OSError:
            continue
        for path in files:
            if _CODE.match(path.stem):
                names[path.stem] = load(path.stem).get(NAME_KEY) or names.get(path.stem)
    names = {code: name for code, name in names.items() if name}
    order = sorted(names, key=lambda code: (code != DEFAULT, names[code].casefold()))
    return {code: names[code] for code in order}


def builtin(key):
    """{code: text} of one key in every built-in language file, English included. The user's own
    "locale" folder is not read: the password-window policy and the menu entry are written once into
    system folders and must depend only on this version of the program."""
    found = {}
    try:
        files = sorted(LOCALE_DIR.glob("*.txt"))
    except OSError:
        return found
    for path in files:
        if _CODE.match(path.stem):
            text = read_file(path).get(key)
            if text:
                found[path.stem] = " ".join(text.split())      # one line, whatever the file says
    return found


def reset():
    """Forget everything that was read (tests and a changed folder)."""
    global _english, _strings, _code
    _english, _strings, _code = None, {}, DEFAULT


def set_language(code):
    """Choose a language. An unknown code gives English; returns whether the code was used."""
    global _strings, _code
    texts = load(code) if code != DEFAULT else {}
    if code == DEFAULT or texts.get(NAME_KEY):
        _strings, _code = texts, code
        return True
    _strings, _code = {}, DEFAULT
    return False


def current():
    return _code


def placeholders(text):
    return set(_HOLE.findall(text))


def fill(text, values):
    """Put values into {name} places. Unknown places stay as they are; never raises."""
    if not values:
        return text
    try:
        return _HOLE.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)
    except Exception:
        return text


def get(key, default=None):
    """The text for key in the current language, else English, else `default` (None if not given)."""
    global _english
    if _english is None:
        _english = load(DEFAULT)
    return _strings.get(key) or _english.get(key) or default


def t(key, **values):
    """The text for key in the current language (else English, else the key itself)."""
    return fill(get(key, key), values)
