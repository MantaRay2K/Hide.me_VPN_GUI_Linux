"""Choosing a language: saved in settings.ini, read at start, every text redrawn at once, the menu."""
import tempfile
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, i18n  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
REAL = i18n.LOCALE_DIR
tmp = Path(tempfile.mkdtemp(prefix="hm-lang-"))
fake = tmp / "locale"
fake.mkdir()
i18n.LOCALE_DIR = fake


def put(name, text):
    (fake / f"{name}.txt").write_text(text, encoding="utf-8")


put("en", (REAL / "en.txt").read_text(encoding="utf-8"))
put("de", "_name = Deutsch\nmain.start = Starten\nmain.search = Land oder Code suchen…\ntab.favorites = Favoriten\n"
          "status.not_connected = Nicht verbunden\nstatus.connected = Verbunden:\nrow.connected = verbunden\n"
          "tip.stop_none = Nichts verbunden\nlanguage.tooltip = Sprache: {name}\nmain.working = Arbeite…\n"
          "country.pl = Polen\ncountry.at = Österreich\ncountry.nl = Niederlande\n")
put("fr", "_name = Français & Co\nmain.start = Démarrer\n")
i18n.reset()
t.set_active()

# --- a first start: English, nothing saved ----------------------------------------------------
w = gui.Window()
check("fresh start is English", i18n.current() == "en" and w.btn_start.text() == "Start")
check("language button exists with an icon and a tooltip",
      not w.lang_btn.icon().isNull() and w.lang_btn.toolTip() == "Language: English", w.lang_btn.toolTip())
check("language button has an accessible name", w.lang_btn.accessibleName() == "Language")
check("nothing is saved until a language is chosen", w.appearance.settings.value("language") is None)

# --- the menu ---------------------------------------------------------------------------------
DOT = gui.language.DOT
names_of = lambda m: [a.text().split("\t")[0] for a in m.actions()]          # the text before the tab
dots_of = lambda m: [a.text().endswith("\t" + DOT) for a in m.actions()]      # the dot after the tab: right end of the row
menu = gui.language.build_menu(w, w.apply_language)
names = names_of(menu)
check("menu lists the languages by their own names, English first", names == ["English", "Deutsch", "Français && Co"], names)
check("menu: an & in a name is shown as it is (not a shortcut)", "&&" in names[2])
check("menu: the dot is on the current language only, at the right end of its row", dots_of(menu) == [True, False, False],
      [a.text() for a in menu.actions()])
check("menu: every row has a flag icon (a blank one where there is no flag)", all(not a.icon().isNull() for a in menu.actions()))
check("menu: English has the US flag, Deutsch the German one, and those flags are not blank",
      gui.language.flag_code("en") == "us" and gui.language.flag_code("de") == "de"
      and menu.actions()[0].icon().pixmap(20, 15).toImage().pixelColor(15, 12).alpha() > 0)
check("menu: a language with no flag file (fr here has one, a made-up one has none)",
      gui.language.flag_code("fr") == "fr" and gui.language.flag_code("zz") is None and gui.language.flag_code("be") is None)
check("menu: nothing is checkable any more (the dot is text)", not any(a.isCheckable() for a in menu.actions()))
menu.actions()[1].trigger()
check("menu: clicking a language switches to it", i18n.current() == "de" and w.btn_start.text() == "Starten")
check("menu: the new menu ticks the new language",
      dots_of(gui.language.build_menu(w, w.apply_language)) == [False, True, False])

# --- switching redraws everything at once -----------------------------------------------------
check("setting is saved", w.appearance.settings.value("language") == "de")
check("search box, tab and tooltip are redrawn",
      w.search.placeholderText().startswith("Land oder") and w.chips.tabs["favorites"].text() == "Favoriten"
      and w.lang_btn.toolTip() == "Sprache: Deutsch", (w.search.placeholderText(), w.lang_btn.toolTip()))
check("a text the language lacks shows English", w.btn_stop.text() == "Stop")
check("status lines are redrawn", w.status.text().startswith("Nicht verbunden"), w.status.text())
check("idle Stop tooltip is redrawn", w.btn_stop.toolTip() == "Nichts verbunden", w.btn_stop.toolTip())
# country names: translated, sorted in the new order, searchable, the selection stays
gui_names = gui.countries
check("country names are translated; a missing one shows English",
      gui.name_of("pl") == "Polen" and gui.name_of("fr") == "France" and gui.name_of("zz") == "ZZ")
rows = lambda: [w.listw.item(i).data(gui.Qt.ItemDataRole.UserRole) for i in range(w.listw.count())]
order = rows()
check("list is sorted by the new names (Niederlande moves behind New Zealand)",
      order.index("nz") < order.index("nl") < order.index("no"), order)
check("Ö sorts under O, not after Z", order.index("no") < order.index("at") < order.index("pe"), order)
check("list rows show the translated name", any(w.listw.item(i).text().startswith("Polen   (pl)") for i in range(w.listw.count())))
shown = lambda: [c for i, c in enumerate(rows()) if not w.listw.item(i).isHidden()]
for text, want in (("osterreich", "at"), ("österreich", "at"), ("austria", "at"), ("polen", "pl"), ("poland", "pl"), ("pl", "pl")):
    w.search.setText(text)
    check(f"search {text!r} finds {want}", want in shown(), shown())
w.search.setText("polen")
check("search keeps other countries out", "fr" not in shown())
w.search.setText("")
check("an empty search shows everything", len(shown()) == len(rows()))
check("fold: accents and case", gui_names.fold("Österreich") == "osterreich" and gui_names.fold("Łotwa") == "lotwa"
      and gui_names.fold("Ísland") == "island")
w.select_code("pl")
w.apply_language("en")
check("the selected country stays selected after a language change", w.current_code() == "pl", w.current_code())
check("English order is back", rows().index("nl") < rows().index("nz"))
w.apply_language("de")
w.active = {"nl", "nz"}
w.update_status()
check("status lines are sorted by the new names", w.status.text().index("(nz)") < w.status.text().index("(nl)"), w.status.text())
w.active = set()
w.update_status()
w.active = {"pl"}
w.paint_items()
check("list rows are redrawn", any("verbunden" in w.listw.item(i).text() for i in range(w.listw.count())))
w.update_status()
check("status of a connection is redrawn", w.status.text().startswith("Verbunden: "), w.status.text())
w.busy = True
w.apply_language("en")
check("while busy the status stays 'working'", w.status.text().startswith("Working"), w.status.text())
w.busy = False
w.apply_language("de")
w.apply_language("en")
check("back to English at once", w.btn_start.text() == "Start" and w.chips.tabs["favorites"].text() == "Favorites"
      and w.status.text().startswith("Connected: "), w.status.text())
check("English is saved too", w.appearance.settings.value("language") == "en")
check("window is never shorter than its panels need", w.minimumHeight() >= w.minimumSizeHint().height())

# --- an unknown language ----------------------------------------------------------------------
w.apply_language("zz")
check("unknown language -> English, and English is saved", i18n.current() == "en" and w.btn_start.text() == "Start"
      and w.appearance.settings.value("language") == "en")
w.apply_language("../etc/passwd")
check("a bad code never leaves the language folder", i18n.current() == "en")

# --- the next start reads the saved language --------------------------------------------------
w.apply_language("de")
w.appearance.settings.sync()
i18n.reset()
w2 = gui.Window(gui.Appearance(app))
check("next start uses the saved language", i18n.current() == "de" and w2.btn_start.text() == "Starten", w2.btn_start.text())
check("the new window's tooltip and menu are in it too", w2.lang_btn.toolTip() == "Sprache: Deutsch")
(fake / "de.txt").unlink()
i18n.reset()
w3 = gui.Window(gui.Appearance(app))
check("a saved language whose file is gone -> English, no crash", i18n.current() == "en" and w3.btn_start.text() == "Start")
check("...and the setting is kept (the file may come back)", w3.appearance.settings.value("language") == "de")
put("de", "_name = Deutsch\nmain.start = Starten\n")
w3.apply_language("de")
check("a language file that comes back works again", w3.btn_start.text() == "Starten")

# --- only English: the menu still works -------------------------------------------------------
for f in fake.glob("*.txt"):
    if f.name != "en.txt":
        f.unlink()
w3.apply_language("en")
check("only English: the menu has one entry with the dot", [a.text() for a in
      gui.language.build_menu(w3, w3.apply_language).actions()] == ["English\t" + DOT])
(fake / "en.txt").unlink()
i18n.reset()
check("no files at all: the menu still shows English", names_of(gui.language.build_menu(w3, w3.apply_language)) == ["English"])

t.finish()
