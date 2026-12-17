"""Favorites and per-country service tags (marks.json), and the Recent list."""
import json
import os
import time
from pathlib import Path

MARKS_MAX = 5          # favorites
RECENT_MAX = 5
SERVICE_TAGS = ("discord", "reddit")     # the per-country service marks


def parse_recent(value):
    """The saved Recent list. Stored as 'rs pl de' (spaces), but accept what QSettings may hand back."""
    if isinstance(value, (list, tuple)):
        value = " ".join(map(str, value))
    out = []
    for c in str(value or "").lower().split():
        if c not in out:
            out.append(c)
    return out[:RECENT_MAX]


class Marks:
    """Favorites and per-country service tags, saved at once in marks.json next to settings.ini.

        {"version": 1, "favorites": ["pl", "rs"], "tags": {"de": ["discord"], "nl": ["discord", "reddit"]}}

    Written safely (temp file, then rename). Tags and keys this version doesn't know are kept when
    saving. A damaged file is renamed aside, never wiped, and the app starts with empty marks.
    Codes are kept even when they are not in the current country list."""

    def __init__(self, path):
        self.path = Path(path)
        self.raw = {}          # what the file held, so unknown keys survive a save
        self.favorites = []
        self.tags = {}         # code -> list of tags (including ones we don't know)
        self.problem = ""      # set when the file was damaged or unreadable
        self.error = ""        # set when the last save failed
        self.locked = False    # a damaged file we could not move aside is never overwritten
        self.load()

    # ---- reading ----------------------------------------------------------
    def load(self):
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as e:
            self.locked = True
            self.problem = f"Could not read {self.path.name} ({e}); marks won't be saved."
            return
        try:
            data = json.loads(text)
            self.favorites, self.tags = self.check(data)
        except (ValueError, TypeError):
            self.favorites, self.tags = [], {}
            self.set_aside()
            return
        self.raw = data

    @staticmethod
    def check(data):
        if not isinstance(data, dict):
            raise ValueError("not an object")
        favs, tags = data.get("favorites", []), data.get("tags", {})
        if not isinstance(favs, list) or not all(isinstance(c, str) for c in favs):
            raise ValueError("favorites")
        if not isinstance(tags, dict) or not all(
                isinstance(v, list) and all(isinstance(x, str) for x in v) for v in tags.values()):
            raise ValueError("tags")
        out = []
        for c in (c.strip().lower() for c in favs):
            if c and c not in out:
                out.append(c)
        clean = {}
        for code, names in tags.items():
            code = code.strip().lower()
            if code:
                mine = clean.setdefault(code, [])
                mine.extend(n for n in names if n not in mine)
        return out, clean

    def set_aside(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        aside, n = self.path.with_name(f"{self.path.name}.broken-{stamp}"), 1
        while aside.exists():
            aside, n = self.path.with_name(f"{self.path.name}.broken-{stamp}-{n}"), n + 1
        try:
            os.replace(self.path, aside)
            self.problem = f"{self.path.name} was damaged. Kept as {aside.name}; starting with empty marks."
        except OSError as e:
            self.locked = True
            self.problem = f"{self.path.name} is damaged and could not be moved aside ({e}); marks won't be saved."

    # ---- asking -----------------------------------------------------------
    def is_favorite(self, code):
        return code in self.favorites

    def full(self):
        return len(self.favorites) >= MARKS_MAX

    def has_tag(self, code, tag):
        return tag in self.tags.get(code, ())

    # ---- changing (each change is saved at once) ------------------------------
    def add_favorite(self, code):
        if code in self.favorites or self.full():
            return False
        self.favorites.append(code)
        return self.save()

    def remove_favorite(self, code):
        if code in self.favorites:
            self.favorites.remove(code)
            return self.save()
        return False

    def replace_favorite(self, old, new):
        """Put `new` where `old` was."""
        if old not in self.favorites or new in self.favorites:
            return False
        self.favorites[self.favorites.index(old)] = new
        return self.save()

    def toggle_tag(self, code, tag):
        names = self.tags.setdefault(code, [])
        if tag in names:
            names.remove(tag)
        else:
            names.append(tag)
        if not names:
            del self.tags[code]
        return self.save()

    def save(self):
        if self.locked:
            self.error = self.problem
            return False
        data = {"version": 1, "favorites": [], "tags": {}}
        data.update(self.raw)
        data["favorites"] = list(self.favorites)
        data["tags"] = {c: list(n) for c, n in self.tags.items()}
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError as e:
            self.error = str(e)
            tmp.unlink(missing_ok=True)
            return False
        self.raw, self.error = data, ""
        return True
