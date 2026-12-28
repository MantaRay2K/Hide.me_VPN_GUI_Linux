"""The Install button for the hide.me CLI program (Settings, tab Installs).

hide.me's own installer asks for your password (sudo) and for your hide.me login, and a login can only be typed in a
terminal. So the button opens a terminal window that runs exactly the command from hide.me's website
(`clicheck.CLI_INSTALL_COMMAND`) in a fresh temporary folder, and the app notices when the program is there."""
import shlex
import shutil

from data_hm_vpn.clicheck import CLI_INSTALL_COMMAND

# (program, the words that put a command after it). The first one found on this computer is used.
TERMINALS = (
    ("konsole", ["-e"]),
    ("gnome-terminal", ["--wait", "--"]),
    ("xfce4-terminal", ["--disable-server", "-x"]),
    ("mate-terminal", ["-x"]),
    ("kitty", []),
    ("alacritty", ["-e"]),
    ("foot", []),
    ("xterm", ["-e"]),
)


def script():
    """What runs inside the terminal (English: it is the program's own console text)."""
    return (f"echo {shlex.quote('$ ' + CLI_INSTALL_COMMAND)}; echo; "
            f"d=$(mktemp -d) && cd \"$d\" && {CLI_INSTALL_COMMAND}; code=$?; cd /; rm -rf \"$d\"; echo; "
            "if [ $code -eq 0 ]; then echo 'Finished.'; else echo \"The installation did not finish (exit code $code).\"; fi; "
            "echo 'Press Enter to close this window.'; read _")


def find_terminal():
    """-> (path, words) of the first terminal program that is installed, or None."""
    for program, words in TERMINALS:
        path = shutil.which(program)
        if path:
            return path, list(words)
    return None


def command():
    """-> the whole command line (a list) that opens a terminal running the installer, or None without a terminal."""
    found = find_terminal()
    if found is None:
        return None
    path, words = found
    return [path, *words, "sh", "-c", script()]
