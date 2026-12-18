"""A fake language whose texts are about 1.5 times longer than English (like German or Finnish):
nothing in the window or in the panels may be cut off. Prints what is clipped, if anything."""
import re
import tempfile
import time
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, i18n  # noqa: E402
from PyQt6.QtWidgets import QAbstractButton, QApplication, QLabel, QWidget  # noqa: E402

app = QApplication([])
REAL = i18n.LOCALE_DIR
tmp = Path(tempfile.mkdtemp(prefix="hm-padded-"))
fake = tmp / "locale"
fake.mkdir()
i18n.LOCALE_DIR = fake


def pad(text):
    """Double the vowels (about +40%), and a short text gets half of itself added again."""
    parts = re.split(r"(\{\w+\})", text)            # the {name} places stay as they are
    out = "".join(p if p.startswith("{") else re.sub(r"[aeiouAEIOU]", lambda m: m.group(0) * 2, p) for p in parts)
    return out + " " + out[: len(out) // 2].rstrip() if len(text) <= 20 else out


lines = []
for line in (REAL / "en.txt").read_text(encoding="utf-8").splitlines():
    key, eq, value = line.partition("=")
    if line.startswith("#") or not eq or not key.strip():
        lines.append(line)
    elif key.strip() == "_name":
        lines.append("_name = Padded")
    else:
        lines.append(f"{key.strip()} = {pad(value.strip())}")
(fake / "en.txt").write_text((REAL / "en.txt").read_text(encoding="utf-8"), encoding="utf-8")
(fake / "xp.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
i18n.reset()


def clipped(root):
    """Describe every visible text that does not fit in the widget it is shown in."""
    found = []
    for wd in root.findChildren(QWidget):
        if not wd.isVisibleTo(root) or wd.width() <= 0:
            continue
        if isinstance(wd, QLabel) and wd.text() and "<" not in wd.text() and wd.pixmap().isNull():
            fm, text = wd.fontMetrics(), wd.text()
            if wd.wordWrap():
                if wd.height() < wd.heightForWidth(wd.width()):
                    found.append(f"label too short for its words: {text[:40]!r}")
            elif max(fm.horizontalAdvance(ln) for ln in text.split("\n")) > wd.width():
                found.append(f"label too narrow: {text[:40]!r} ({wd.width()}px)")
        elif isinstance(wd, QAbstractButton) and wd.text() and wd.sizeHint().width() > wd.width() + 1:
            found.append(f"button too narrow: {wd.text()[:40]!r} ({wd.width()} < {wd.sizeHint().width()})")
    return found


def words_fit(panel, banner_texts):
    """The big banner letters are drawn as one centred shape: it must not be wider than the banner."""
    bad = []
    for banner in panel.findChildren(gui.widgets.Banner):
        for text, pixels, base in banner_texts:
            width = banner.lettering(text, pixels, base).boundingRect().width()
            if width > banner.width() - 16:
                bad.append(f"banner text too wide: {text[:30]!r} ({width:.0f} > {banner.width() - 16})")
    return bad


appearance = gui.Appearance(app)
appearance.settings.setValue("language", "xp")
w = gui.Window(appearance)
check("the padded language is in use", i18n.current() == "xp" and w.btn_start.text() != "Start", w.btn_start.text())
w.resize(460, 700)
w.show()
app.processEvents()
check("panels may be wider than usual, but fit in the window",
      all(330 <= p.card.width() <= w.width() - 24 for p in (w.about, w.updates, w.favfull, w.connecting)),
      [p.card.width() for p in (w.about, w.updates, w.favfull, w.connecting)])

check("main window: no cut-off text at 460 x 700", not clipped(w), clipped(w))
check("main window: still not wider than 640 px with long texts", w.minimumSizeHint().width() <= 640, w.minimumSizeHint().width())
from PyQt6.QtCore import QEvent, QPoint  # noqa: E402
from PyQt6.QtGui import QHelpEvent  # noqa: E402
from PyQt6.QtWidgets import QToolTip  # noqa: E402


def hover_text(code):
    for i in range(w.listw.count()):
        if w.listw.item(i).data(gui.Qt.ItemDataRole.UserRole) == code:
            item = w.listw.item(i)
    w.listw.scrollToItem(item)
    app.processEvents()
    rect = w.listw.visualRect(w.listw.indexFromItem(item))
    pos = QPoint(rect.left() + 60, rect.center().y())
    QToolTip.hideText()   # Qt takes about 0.3 s to really hide an old tip
    end = time.time() + 0.45
    while time.time() < end:
        app.processEvents()
    QApplication.sendEvent(w.listw.viewport(), QHelpEvent(QEvent.Type.ToolTip, pos, w.listw.viewport().mapToGlobal(pos)))
    app.processEvents()
    return item.text(), QToolTip.text()


w.active, w.enabled = {"uk"}, {"uk"}
w.paint_items()
text, tip = hover_text("uk")
check("a row cut short by long texts shows the whole text when hovered", tip == text and "…" not in tip and len(tip) > 40, (text, tip))
w.active, w.enabled = set(), set()
w.paint_items()
text, tip = hover_text("pl")
check("a row that fits has no hover text", tip == "", (text, tip))

w.resize(w.minimumSize())
app.processEvents()
check("main window: no cut-off text at its smallest size", not clipped(w), clipped(w))
w.resize(460, 700)
app.processEvents()


def panel_ok(label, panel, texts=()):
    app.processEvents()
    panel.card.layout().activate()
    app.processEvents()
    problems = clipped(panel.card) + words_fit(panel, texts)
    if panel.card.height() > panel.height():
        problems.append(f"panel taller than the window ({panel.card.height()} > {panel.height()})")
    check(label, not problems, problems)


w.about.open()
panel_ok("About panel: fits", w.about, [("hide.me VPN GUI", 19, 127)])
w.about.dismiss()

w.updates.checker.start = lambda: None   # no network
w.updates.open()
for tag, error, what in (("v9.9", "", "newer version"), ("v1.0", "", "older version"), (f"v{gui.__version__}", "", "up to date"), ("", "oops", "error")):
    w.updates.show_result(tag, error)
    panel_ok(f"Update panel ({what}): fits", w.updates)
w.updates.dismiss()

w.favfull.open_for("pl", ["rs", "de", "fr", "at", "ch"])
panel_ok("Favorites-full panel: fits", w.favfull, [(i18n.t("banner.favorites_full"), 19, 127)])
w.favfull.dismiss()

for kind in ("start", "stop", "enable", "disable", "update"):
    codes = ["pl"] if kind != "update" else []
    job = gui.make_job(kind, codes, label="the list")
    w.connecting.begin(job)
    panel_ok(f"Connecting panel ({kind}, working): fits", w.connecting, [(job["titles"]["working"], 19, 127)])
    w.connecting.succeed()
    panel_ok(f"Connecting panel ({kind}, done): fits", w.connecting, [(job["titles"]["done"], 19, 127)])
    w.connecting.fail("\n".join(["Some long error line number %d from the hide.me program, long enough to wrap" % i for i in range(6)]))
    panel_ok(f"Connecting panel ({kind}, error): fits", w.connecting, [(job["titles"]["error"], 19, 127)])
    w.connecting.close_result()
w.connecting.dismiss()

w.apply_language("en")
check("English panels are 330 px wide, as before",
      [p.card.width() for p in (w.about, w.updates, w.favfull, w.connecting)] == [330, 330, 330, 330],
      [p.card.width() for p in (w.about, w.updates, w.favfull, w.connecting)])
w.about.open()
check("English About panel is still 330 px wide when opened", w.about.card.width() == 330, w.about.card.width())

t.finish()
