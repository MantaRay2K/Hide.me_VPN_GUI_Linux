"""The language setting and the language menu. The list of languages comes from i18n."""
from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import QMenu

from data_hm_vpn import i18n

KEY = "language"    # the name in settings.ini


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


def build_menu(parent, on_pick):
    """A menu of the languages (own names), the current one ticked; on_pick(code) when one is clicked."""
    menu = QMenu(parent)
    group = QActionGroup(menu)
    group.setExclusive(True)
    for code, name in available().items():
        act = QAction(name.replace("&", "&&"), menu)    # a single & would make a shortcut letter
        act.setCheckable(True)
        act.setChecked(code == i18n.current())
        act.triggered.connect(lambda _checked=False, c=code: on_pick(c))
        group.addAction(act)
        menu.addAction(act)
    return menu
