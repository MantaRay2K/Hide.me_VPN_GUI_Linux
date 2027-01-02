"""The Install button for the hide.me CLI program (Settings, tab Installs): it opens a terminal that runs hide.me's own
install command. No real terminal, download or sudo is used: fakes stand in for them."""
import io
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import clicheck, cliinstall, layouts  # noqa: E402

app = QApplication([])
layouts.keep_on_screen = lambda w: None
t.reset_fake_state()
gui.config.USER_DIR.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix="hm-cliinstall-"))
real_path = os.environ["PATH"]


def fake(folder, name, body):
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / name
    f.write_text("#!/bin/sh\n" + body)
    f.chmod(0o755)


# ---------------------------------------------------------------- which terminal, which command
empty = tmp / "empty"
empty.mkdir()
os.environ["PATH"] = str(empty)
check("no terminal program on the computer: no command", cliinstall.find_terminal() is None and cliinstall.command() is None)
bin1 = tmp / "bin1"
fake(bin1, "xterm", "exit 0\n")
fake(bin1, "konsole", "exit 0\n")
os.environ["PATH"] = str(bin1)
args = cliinstall.command()
check("the first terminal in the list wins (konsole before xterm), the command runs in a shell",
      args[:4] == [str(bin1 / "konsole"), "-e", "sh", "-c"] and len(args) == 5, args)
check("the script contains hide.me's install command exactly as in the README", clicheck.CLI_INSTALL_COMMAND in args[4]
      and "curl -L https://hide.me/download/linux-amd64 | tar -xz && sudo ./install.sh" in args[4])
(bin1 / "konsole").unlink()
check("with only xterm: xterm -e", cliinstall.command()[:2] == [str(bin1 / "xterm"), "-e"])

# ---------------------------------------------------------------- the script itself, with a fake download and a fake sudo
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as tar:
    data = b'#!/bin/sh\necho "installer ran in $(pwd)" > "$MARKER"\n[ -f hide.me ] || exit 3\n'
    for name, body, mode in (("install.sh", data, 0o755), ("hide.me", b"x", 0o755)):
        info = tarfile.TarInfo(name)
        info.size, info.mode = len(body), mode
        tar.addfile(info, io.BytesIO(body))
(tmp / "hideme.tar.gz").write_bytes(buf.getvalue())
fakebin = tmp / "fakebin"
fake(fakebin, "curl", f'[ "$1" = "-L" ] && [ "$2" = "https://hide.me/download/linux-amd64" ] || exit 22\ncat "{tmp}/hideme.tar.gz"\n')
fake(fakebin, "sudo", 'exec "$@"\n')
work = tmp / "tmpdir"
work.mkdir()
env = {**os.environ, "PATH": f"{fakebin}:{real_path}", "TMPDIR": str(work), "MARKER": str(tmp / "marker")}
done = subprocess.run(["sh", "-c", cliinstall.script()], input="\n", capture_output=True, text=True, env=env, timeout=30)
check("the script downloads, unpacks and runs the installer (with sudo) in a fresh folder", (tmp / "marker").exists() and "installer ran in" in (tmp / "marker").read_text(), done.stdout + done.stderr)
check("... says it is finished, waits for Enter, and leaves no temporary folder behind", "Finished." in done.stdout and "Press Enter" in done.stdout and not list(work.iterdir()), (done.stdout, list(work.iterdir())))
(tmp / "marker").unlink()
fake(fakebin, "curl", "exit 22\n")
done = subprocess.run(["sh", "-c", cliinstall.script()], input="\n", capture_output=True, text=True, env=env, timeout=30)
check("a failed download: the installer does not run and the terminal says so", not (tmp / "marker").exists() and "did not finish" in done.stdout and not list(work.iterdir()), done.stdout)

# ---------------------------------------------------------------- the Settings window
os.environ["PATH"] = real_path
w = gui.Window()
w.show()
t.pump(app, 0.2)
sp = w.settings_panel
unit = gui.config.UNIT_DIR / "hide.me@.service"
check("the fake CLI program is installed: a line says so and there is no button", unit.exists())
sp.open()
t.pump(app, 0.2)
sp.tabs.setCurrentIndex(3)
t.pump(app, 0.1)
check("installed: the line says so, and the button is still there as Reinstall / update", "installed" in sp.cli_line.text() and "not installed" not in sp.cli_line.text()
      and sp.btn_cli.isVisible() and "update" in sp.btn_cli.text().lower(), sp.btn_cli.text())
check("... the button is fully inside the Installs tab (not cut off)", sp.tabs.widget(3).rect().contains(sp.btn_cli.geometry()), (sp.tabs.widget(3).rect(), sp.btn_cli.geometry()))
unit.unlink()
sp.dismiss()
sp.open()
t.pump(app, 0.2)
sp.tabs.setCurrentIndex(3)
t.pump(app, 0.1)
check("not installed: the line says so and the Install button is on the Installs tab", "not installed" in sp.cli_line.text() and sp.btn_cli.isVisible() and "update" not in sp.btn_cli.text().lower()
      and sp.tabs.widget(3).isAncestorOf(sp.btn_cli) and sp.tabs.widget(3).isAncestorOf(sp.cli_line))
check("the program is called a program, not a client", "client" not in sp.cli_line.text().lower() and "client" not in sp.btn_cli.text().lower(), sp.btn_cli.text())

# no terminal: the window explains (the command to copy)
os.environ["PATH"] = str(empty)
sp.btn_cli.click()
t.pump(app, 0.2)
check("no terminal: Settings closes and the 'not installed' window with the command to copy opens", not sp.isVisible() and w.clipanel.isVisible())
check("... and the log says why", "No terminal program was found" in w.logw.toPlainText())
w.clipanel.dismiss()

# a (fake) terminal: it is started with the install command, and the window notices when it is closed
record = tmp / "record.txt"
bin2 = tmp / "bin2"
fake(bin2, "konsole", f'printf "%s\\n" "$@" > "{record}"\nsleep 1.5\ntouch "{unit}"\n')
os.environ["PATH"] = f"{bin2}:{real_path}"
sp.open()
t.pump(app, 0.2)
sp.tabs.setCurrentIndex(3)
sp.btn_cli.click()
t.pump(app, 0.5)
check("the terminal was started with -e sh -c and the script", record.exists() and record.read_text().startswith("-e\nsh\n-c\n") and clicheck.CLI_INSTALL_COMMAND in record.read_text(),
      record.read_text() if record.exists() else "no record")
check("while it is open the button is off and the main window's line is not changed yet", not sp.btn_cli.isEnabled() and w.cli_term is not None)
w.do_cli_install()
check("a second press does nothing while the terminal is open", w.cli_term is not None and w.logw.toPlainText().count("(in konsole)") == 1)
end = __import__("time").time() + 8
while __import__("time").time() < end and w.cli_term is not None:
    t.pump(app, 0.1)
check("when the terminal is closed the program is found: the main window's line and Settings say installed",
      w.cli_term is None and w.cli_line.state == "installed" and "not installed" not in sp.cli_line.text() and sp.btn_cli.isEnabled() and "update" in sp.btn_cli.text().lower(),
      (w.cli_line.state, sp.cli_line.text()))
check("... and the log says so", "The Hide.me CLI program is installed" in w.logw.toPlainText())
os.environ["PATH"] = real_path
t.finish()
