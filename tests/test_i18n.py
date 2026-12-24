"""Translations: the file format, fallbacks, safe {name} filling, language discovery, the real files."""
import sys
import tempfile
from pathlib import Path

import os

import common as t
from common import check

sys.path.insert(0, str(t.SCRIPT.parent))
from data_hm_vpn import config, i18n  # noqa: E402

REAL_DIR = i18n.LOCALE_DIR
RELEASE_CHECK = os.environ.get("HIDEME_RELEASE_CHECK") == "1"    # at release: every language must have every text
tmp = Path(tempfile.mkdtemp(prefix="hm-i18n-"))
fake_locale, fake_user = tmp / "locale", tmp / "user"
fake_locale.mkdir()
fake_user.mkdir()
i18n.LOCALE_DIR, config.USER_DIR = fake_locale, fake_user   # never touch real files in the tests below


def put(folder, name, text):
    (folder / f"{name}.txt").write_text(text, encoding="utf-8")


# --- the file format -------------------------------------------------------------------------
got = i18n.parse("\ufeff# note\n\n_name = Test\na = one\n  b=  two words  \nc = x = y\nd = line\\nbreak\nno equals sign\n = nokey\n")
check("parse: comments, blanks and bad lines are skipped", set(got) == {"_name", "a", "b", "c", "d"}, got)
check("parse: spaces trimmed, first = splits, \\n is a line break",
      got["b"] == "two words" and got["c"] == "x = y" and got["d"] == "line\nbreak")

# --- safe filling ----------------------------------------------------------------------------
check("fill: known name", i18n.fill("Hello {name}!", {"name": "Ann"}) == "Hello Ann!")
check("fill: number and repeat", i18n.fill("{n} of {n}", {"n": 3}) == "3 of 3")
check("fill: unknown name stays", i18n.fill("{a} {b}", {"a": 1}) == "1 {b}")
bad = ["{", "}", "{}", "{0}", "{a.b}", "{a!r}", "{a:>5}", "{{a}}", "100%", "{a"]
check("fill: odd braces never crash", all(isinstance(i18n.fill(s, {"a": 1}), str) for s in bad))
check("fill: no values leaves the text alone", i18n.fill("{a}", {}) == "{a}")
check("placeholders() lists the names", i18n.placeholders("{a} and {b} and {a}") == {"a", "b"})

# --- fallbacks -------------------------------------------------------------------------------
put(fake_locale, "en", "_name = English\nhello = Hello {name}\nonly_en = Only English\nempty = Not empty\n")
put(fake_locale, "de", "_name = Deutsch\nhello = Hallo {name}\nempty =\n")
i18n.reset()
check("English text", i18n.t("hello", name="Ann") == "Hello Ann")
check("missing key shows the key", i18n.t("nope") == "nope")
check("set_language(de) works", i18n.set_language("de") and i18n.current() == "de")
check("German text", i18n.t("hello", name="Ann") == "Hallo Ann")
check("key missing in German falls back to English", i18n.t("only_en") == "Only English")
check("empty text falls back to English", i18n.t("empty") == "Not empty")
check("wrong placeholder in a translation cannot crash", i18n.t("hello", other=1) == "Hallo {name}")
check("unknown language gives English", i18n.set_language("xx") is False and i18n.current() == "en"
      and i18n.t("hello", name="Ann") == "Hello Ann")
check("set_language(en) back", i18n.set_language("en") and i18n.current() == "en")
check("language code with a path is refused", i18n.set_language("../x") is False)

# --- finding the languages -------------------------------------------------------------------
put(fake_locale, "pt_BR", "_name = Português (Brasil)\n")
put(fake_locale, "fr", "_name = Français\n")
put(fake_locale, "noname", "hello = x\n")        # code is wrong, too
put(fake_locale, "es", "hello = no name line\n")  # valid code, but no _name
put(fake_locale, "English", "_name = English\n")
put(fake_locale, "xx_yy", "_name = Bad case\n")
(fake_locale / "ru.txt").write_bytes(b"\xff\xfe\x00bad bytes")   # unreadable: skipped, no crash
check("languages: English first, then by own name, bad files skipped",
      list(i18n.languages().items()) == [("en", "English"), ("de", "Deutsch"), ("fr", "Français"),
                                         ("pt_BR", "Português (Brasil)")], i18n.languages())

# --- a folder next to the AppImage -----------------------------------------------------------
(fake_user / "locale").mkdir()
put(fake_user / "locale", "de", "hello = Servus {name}\n")
put(fake_user / "locale", "it", "_name = Italiano\nhello = Ciao {name}\n")
i18n.reset()
check("user folder adds a language", i18n.languages().get("it") == "Italiano")
i18n.set_language("de")
check("user folder overrides one text, the rest stays", i18n.t("hello", name="Ann") == "Servus Ann"
      and i18n.languages()["de"] == "Deutsch")

# --- the panels really use the chosen language ----------------------------------------------
put(fake_locale, "zz", "_name = Zed\nbutton.close = ZZ-Close\nabout.summary = ZZ summary\nupdate.available = ZZ new v{latest}\n"
                       "job.start.text_working = ZZ connecting {name}\nfavfull.message = ZZ {max} full, add {new}\n"
                       "tab.favorites = ZZ-Fav\ntab.recent = ZZ-Rec\nhint.favorites = ZZ no favorites\nstatus.connected = ZZ on:\n"
                       "status.not_connected = ZZ off\nstatus.boot = ZZ boot:\nstatus.disabled = ZZ none\n"
                       "chip.not_listed = {name} ZZ unlisted\nbanner.favorites_full = ZZ full\n"
                       "main.start = ZZ-Start\nmain.search = ZZ search\nmain.updates_at_start_tip = ZZ one\\nat a time\ntheme.system = ZZ-System\n"
                       "theme.tooltip = ZZ look: {mode}\nrow.connected = zz-on\nmenu.star = ZZ-Star\ntip.stop_none = ZZ idle\n"
                       "error.pkexec_message = ZZ no pkexec\nerror.exit_code = ZZ exit {code}\n")
put(fake_locale, "en", (REAL_DIR / "en.txt").read_text(encoding="utf-8"))   # the real English texts
gui = t.load_gui()
from PyQt6.QtGui import QColor  # noqa: E402
from PyQt6.QtWidgets import QApplication, QWidget  # noqa: E402
app = QApplication([])
host = QWidget()
host.resize(520, 640)
i18n.reset()
i18n.set_language("zz")
about = gui.AboutOverlay(host, lambda url: None)
check("About: translated text and Close button", about.summary.text() == "ZZ summary" and about.btn_close.text() == "ZZ-Close")
check("About: a text the language lacks shows English", about.btn_github.text() == "Go to GitHub")
job = gui.make_job("start", ["pl"])
check("connecting texts use the language and fill {name}", job["texts"]["working"] == "ZZ connecting " + gui.name_of("pl"), job["texts"])
fav = gui.FavoritesFullOverlay(host)
fav.fill("pl", ["rs", "de", "fr", "at", "ch"])
check("Favorites-full message uses the language", fav.message.text() == f"ZZ {gui.MARKS_MAX} full, add {gui.name_of('pl')}", fav.message.text())
strip = gui.widgets.ChipStrip()
check("tabs use the language", strip.tabs["favorites"].text() == "ZZ-Fav" and strip.tabs["recent"].text() == "ZZ-Rec")
strip.show_codes([], set())
check("empty-tab hint uses the language", strip.hint.text() == "ZZ no favorites", strip.hint.text())
check("a hint the language lacks shows English", (strip.tabs["recent"].setChecked(True), strip.show_codes([], set()),
      strip.hint.text().startswith("Nothing yet"))[-1], strip.hint.text())
chip = gui.widgets.ChipButton("pl", listed=False)
check("chip tooltip uses the language", chip.toolTip() == gui.name_of("pl") + " ZZ unlisted", chip.toolTip())
panel = gui.widgets.StatusPanel()
green, red = QColor("#2fd27a"), QColor("#ff4d4d")
panel.set_state(["pl"], [], green, red)
check("status lines use the language", panel.text() == f"ZZ on: {gui.name_of('pl')} (pl)\nZZ boot: ZZ none", panel.text())
panel.set_state([], [], green, red)
check("not connected uses the language", panel.text().startswith("ZZ off"), panel.text())
check("warning banner name uses the language", gui.widgets.WarningBanner().accessibleName() == "ZZ full")
appearance = gui.Appearance(app)
appearance.settings.setValue("language", "zz")   # the window reads this at start
win = gui.Window(appearance)
win.retranslate()
check("main window: button and search box use the language", win.btn_start.text() == "ZZ-Start" and win.search.placeholderText() == "ZZ search")
check("main window: a text the language lacks shows English", win.btn_stop.text() == "Stop")
check("Settings panel: multi-line tooltip (\\n) works", win.settings_panel.updates_switch.toolTip() == "ZZ one\nat a time", win.settings_panel.updates_switch.toolTip())
win.update_theme_button()
check("appearance tooltip names the mode in the language",
      win.theme_btn.toolTip() == "ZZ look: " + {"system": "ZZ-System", "light": "Light", "dark": "Dark"}[win.appearance.mode], win.theme_btn.toolTip())
win.active = set()
win.update_buttons()
check("tooltip of an idle Stop uses the language", win.btn_stop.toolTip() == "ZZ idle", win.btn_stop.toolTip())
check("country menu uses the language", "ZZ-Star" in [a.text() for a in win.build_mark_menu("pl").actions()])
win.active = {"pl"}
win.paint_items()
check("list rows use the language", any("zz-on" in win.listw.item(i).text() for i in range(win.listw.count())))
win.on_process_error(gui.QProcess.ProcessError.FailedToStart)
check("error panel uses the language", win.connecting.message.text() == "ZZ no pkexec", win.connecting.message.text())
win.connecting.dismiss()


class FakeProc:
    def readAll(self):
        return b""

    def deleteLater(self):
        pass


win.proc = FakeProc()
win.on_finished(5, "")
check("failed command without output says the exit code in the language", "ZZ exit 5" in win.connecting.detail.text(), win.connecting.detail.text())
win.connecting.dismiss()
i18n.set_language("en")
win.retranslate()
win.active = set()
win.paint_items()
check("main window switches back to English at once", win.btn_start.text() == "Start" and win.search.placeholderText().startswith("Search country"))
strip.retranslate()
panel.retranslate()
about.open()
check("opening a panel again picks up a changed language", about.summary.text().startswith("An unofficial desktop app")
      and about.btn_close.text() == "Close")
check("tabs, hint and status lines switch back to English at once",
      strip.tabs["favorites"].text() == "Favorites" and strip.hint.text().startswith("Nothing yet")
      and panel.text() == "Not connected\nStarts at boot: Disabled", panel.text())
about.hide()
i18n.reset()

# --- the real files in the repo --------------------------------------------------------------
i18n.LOCALE_DIR, config.USER_DIR = REAL_DIR, fake_user / "none"
i18n.reset()
files = sorted(REAL_DIR.glob("*.txt"))
check("data_hm_vpn/locale/en.txt exists", (REAL_DIR / "en.txt").exists())
english = i18n.read_file(REAL_DIR / "en.txt")
check("en.txt has _name = English", english.get("_name") == "English")
for path in files:
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    first = next((ln for ln in lines if ln and not ln.startswith("#")), "")
    check(f"{path.name}: first line is _name", first.startswith("_name"), first)
    keys = [ln.partition("=")[0].strip() for ln in lines if ln and not ln.startswith("#")]
    check(f"{path.name}: every line is key = text, no repeated key",
          all("=" in ln for ln in lines if ln and not ln.startswith("#")) and len(keys) == len(set(keys)))
    if path.name == "en.txt":
        continue
    texts = i18n.read_file(path)
    missing = sorted(set(english) - set(texts))
    check(f"{path.name}: no text that English does not have", not set(texts) - set(english), sorted(set(texts) - set(english)))
    if RELEASE_CHECK:
        check(f"{path.name}: release check: every English text is translated", not missing, missing)
    elif missing:
        print(f"note: {path.name}: {len(missing)} text(s) not translated yet, shown in English")
    check(f"{path.name}: same {{placeholders}} as English (for the texts it has)",
          all(i18n.placeholders(v) == i18n.placeholders(english[k]) for k, v in texts.items() if k in english),
          [k for k, v in texts.items() if k in english and i18n.placeholders(v) != i18n.placeholders(english[k])])
check("every real language has a code the loader accepts",
      all(i18n._CODE.match(p.stem) for p in files), [p.name for p in files])

# --- built-in entries for the password window (polkit) and the menu entry -------------------------
import contextlib  # noqa: E402
import io  # noqa: E402
import re  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
from data_hm_vpn import launcher, polkit  # noqa: E402

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
pol_dir = tmp / "pol"
pol_dir.mkdir()
i18n.LOCALE_DIR = pol_dir
_real_en = (REAL_DIR / "en.txt").read_text(encoding="utf-8")


def put_pol(name, text):
    (pol_dir / f"{name}.txt").write_text(text, encoding="utf-8")


def policy_messages(tag):
    act = ET.fromstring(polkit.policy_text()).find("action")
    return [(e.get(XML_LANG), e.text) for e in act.findall(tag)]


def quiet(func):
    with contextlib.redirect_stdout(io.StringIO()):
        return func()


put_pol("en", _real_en)
i18n.reset()
check("English only: the policy has no xml:lang lines at all", "xml:lang" not in polkit.policy_text())
check("English only: the message and description are the built-in English ones",
      policy_messages("message") == [(None, polkit.POLKIT_MESSAGE)] and policy_messages("description") == [(None, polkit.POLKIT_DESCRIPTION)])
check("English only: the menu entry has no [xx] lines", "[" not in launcher.desktop_text("/x/app", "icon").split("\n", 1)[1].replace("[Desktop Entry]", ""))

put_pol("de", "_name = Deutsch\npolkit.message = Passwort für <VPN> & mehr\\nzweite Zeile\npolkit.description = Das hide.me VPN steuern\n"
              "desktop.generic_name = VPN-Steuerung\ndesktop.comment = hide.me VPN-Orte starten\\nund stoppen\n")
put_pol("fr", "_name = Français\npolkit.message = Mot de passe requis\n")
put_pol("pt_BR", "_name = Português\ndesktop.comment = Iniciar C:\\dir\n")
(fake_user / "locale").mkdir(exist_ok=True)
(fake_user / "locale" / "es.txt").write_text("_name = Español\npolkit.message = del usuario\ndesktop.comment = del usuario\n", encoding="utf-8")
i18n.reset()
i18n.set_language("de")      # the language chosen in the program must not change what is written
msgs = policy_messages("message")
check("policy: English message first, then the languages that have one", [m[0] for m in msgs] == [None, "de", "fr"], msgs)
check("policy: the first (unmarked) message is English, whatever the program's language", msgs[0][1] == polkit.POLKIT_MESSAGE)
check("policy: < & and a line break are safe (one line, well-formed XML)", dict(msgs)["de"] == "Passwort für <VPN> & mehr zweite Zeile", msgs)
check("policy: a language without a description gets the English one", [d[0] for d in policy_messages("description")] == [None, "de"])
check("policy: the user's own locale folder is not used", "es" not in [m[0] for m in msgs] and "del usuario" not in polkit.policy_text())
check("policy: still has its id, icon and path", "hideme-vpn-gui" in polkit.policy_text() and "exec.path" in polkit.policy_text())

menu = launcher.desktop_text("/x/app", "icon")
lines = [ln for ln in menu.split("\n") if ln]
check("menu entry: translated GenericName and Comment per language",
      "GenericName[de]=VPN-Steuerung" in lines and "Comment[de]=hide.me VPN-Orte starten und stoppen" in lines, lines)
check("menu entry: a backslash is escaped", "Comment[pt_BR]=Iniciar C:\\\\dir" in lines, [ln for ln in lines if "pt_BR" in ln])
check("menu entry: no entry for a language that lacks the text", not any(ln.startswith("GenericName[fr]") or ln.startswith("GenericName[pt_BR]") for ln in lines))
check("menu entry: every line is a section header or Key=value or Key[xx]=value (no injected lines)",
      all(re.fullmatch(r"\[Desktop Entry\]|[A-Za-z-]+(\[[a-zA-Z_]+\])?=.*", ln) for ln in lines), lines)
check("menu entry: English comes first and the name is not translated",
      "GenericName=VPN Control" in lines and lines.index("GenericName=VPN Control") < lines.index("GenericName[de]=VPN-Steuerung") and "Name=hide.me VPN" in lines and not any(ln.startswith("Name[") for ln in lines))
check("menu entry: the user's own locale folder is not used", "del usuario" not in menu)

# a new language makes an installed policy 'outdated' (so About offers the update); reinstalling fixes it
for f in ("de", "fr", "pt_BR"):
    (pol_dir / f"{f}.txt").unlink()
i18n.reset()
check("no policy installed at first", polkit.polkit_state() == "none")
check("install (English only)", quiet(polkit.install_polkit) == 0 and polkit.polkit_state() == "installed")
put_pol("de", "_name = Deutsch\npolkit.message = Passwort nötig\n")
i18n.reset()
check("a new language file makes the installed policy outdated", polkit.polkit_state() == "outdated")
check("installing again brings it up to date", quiet(polkit.install_polkit) == 0 and polkit.polkit_state() == "installed")
check("the installed policy has the German message", 'xml:lang="de">Passwort nötig<' in polkit.polkit_paths()["policy"].read_text(encoding="utf-8"))
quiet(polkit.uninstall_polkit)
i18n.LOCALE_DIR = fake_locale
i18n.reset()

from data_hm_vpn import countries  # noqa: E402
_en = i18n.parse((REAL_DIR / "en.txt").read_text(encoding="utf-8"))
check("en.txt: the policy and menu texts are the built-in English ones",
      _en.get("polkit.message") == polkit.POLKIT_MESSAGE and _en.get("polkit.description") == polkit.POLKIT_DESCRIPTION
      and _en.get("desktop.generic_name") == "VPN Control" and _en.get("desktop.comment") == "Start, stop and enable hide.me VPN locations")
check("en.txt has every country name, the same as the built-in English ones",
      {k[len("country."):]: v for k, v in _en.items() if k.startswith("country.")} == countries.COUNTRIES)

t.finish()
