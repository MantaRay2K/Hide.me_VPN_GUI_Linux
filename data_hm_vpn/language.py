"""The language setting and the language menu. The list of languages comes from i18n."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QIcon, QPixmap
from PyQt6.QtWidgets import QMenu

from data_hm_vpn import i18n
from data_hm_vpn.flags import FLAG_PNG_B64, flag_pixmap

KEY = "language"    # the name in settings.ini
DOT = "\u25cf"      # marks the language in use, at the right end of its menu row
# The flag shown for a language = the flag file of one country (read from flags.py, nothing is copied).
# A language that is not listed, or whose country has no flag file, gets no flag.
FLAG_OF = {"en": "us", "el": "gr", "de": "de", "fr": "fr", "es": "es", "it": "it", "pt": "pt", "pt_BR": "br", "nl": "nl",
           "pl": "pl", "ro": "ro", "bg": "bg", "hu": "hu", "hr": "hr", "fi": "fi", "tr": "tr", "is": "is", "sk": "sk",
           "lt": "lt", "th": "th", "id": "id", "cs": "cz", "da": "dk", "sv": "se", "nb": "no", "nn": "no", "no": "no",
           "uk": "ua", "sr": "rs", "ms": "my", "vi": "vn", "ja": "jp", "ko": "kr", "ar": "sa", "sq": "al", "zh_TW": "tw"}


def saved_code(settings):
    code = settings.value(KEY, i18n.DEFAULT)
    return code if isinstance(code, str) and code else i18n.DEFAULT


def start(settings):
    """At program start: the saved language. English when nothing is saved or its file is gone."""
    i18n.set_language(saved_code(settings))


def choose(settings, code):
    """Switch to a language and remember it. An unknown code gives English. Returns the code used."""
    i18n.set_language(code)
    settings.setValue(KEY, i18n.current())
    settings.sync()
    return i18n.current()


def available():
    """{code: own name} for the menu; never empty."""
    return i18n.languages() or {i18n.DEFAULT: "English"}


def current_name():
    return available().get(i18n.current(), i18n.current())


def flag_code(code):
    """The location code whose flag stands for this language, or None."""
    flag = FLAG_OF.get(code)
    return flag if flag in FLAG_PNG_B64 else None


def flag_icon(code):
    """The flag for a language; a transparent square of the same size when there is none, so the names line up."""
    flag = flag_code(code)
    pm = flag_pixmap(flag, 20, 15) if flag else None
    if pm is None:
        pm = QPixmap(40, 30)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.GlobalColor.transparent)
    return QIcon(pm)


def build_menu(parent, on_pick):
    """A menu of the languages: flag, own name and, at the right end, a dot on the one in use.
    on_pick(code) when one is clicked."""
    menu = QMenu(parent)
    for code, name in available().items():
        # a single & would make a shortcut letter; the text after the tab is drawn right-aligned
        act = QAction(flag_icon(code), name.replace("&", "&&") + (f"\t{DOT}" if code == i18n.current() else ""), menu)
        act.setData(code)
        act.triggered.connect(lambda _checked=False, c=code: on_pick(c))
        menu.addAction(act)
    return menu
