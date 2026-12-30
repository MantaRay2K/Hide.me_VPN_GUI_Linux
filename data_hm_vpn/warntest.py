"""TEST BUTTON for the "not through hide.me" warning (2.5, temporary). No Qt here.

The warning of the IP block (2.4) shows when the VPN is shown as connected but hide.me's address API says `connected: false`.
That is hard to see on purpose, so for the visual test a small "Test" button (at the right end of the coordinates line) pretends
exactly that: the block takes the VPN as connected and the API's answer as `connected: false`. Pressing it again, the refresh
button, a connect or a disconnect brings the real data back. Nothing is sent over the network and the log file only says that
the test was used.

The visual test is done, so the button is hidden (`SHOW_BUTTON = False`). It can be called back without editing any file by
starting the program with the environment variable HIDEME_WARN_TEST=1 (and HIDEME_WARN_TEST=0 forces it off).
"""
import os

SHOW_BUTTON = False         # the visual test is done (2026-12-30): hidden. True shows it again for good


def enabled():
    """Is the test button shown? The environment variable wins over SHOW_BUTTON."""
    forced = os.environ.get("HIDEME_WARN_TEST")
    if forced in ("0", "1"):
        return forced == "1"
    return SHOW_BUTTON


def fake_answer(real):
    """The address API's answer for the test: the real place when one is known, else a made-up one, with `connected: false`."""
    answer = dict(real) if real else dict(place="Test place", country="rs", lat=44.8125, lon=20.4612, ip="", isp="Test provider")
    answer["connected"] = False
    return answer
