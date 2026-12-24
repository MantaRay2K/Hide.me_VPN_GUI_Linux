"""The globe's look and behaviour settings: defaults, limits, and saving in settings.ini (group "globe").

English only on purpose (these are the advanced globe settings: never translated, never in the locale files).
No Qt in here: `settings` is the QSettings object of the app (or anything with beginGroup/value/setValue/remove/endGroup).
"""

# Defaults of the app (the prototype's, except: show speed is off)
DEFAULTS = dict(
    arc_dur=1.4, turn_dur=1.2, handshake=1.0, tilt=28.0, glow=0.7, dot_size=1.0, marker_size=1.5, spin=6.0,
    borders=True, coast=True, atmos=True, pins=True, labels=True, all_names=False, light=False, fps=False,
    auto_zoom=True, fit=80.0, zoom_limit=45.0, arc_preset="Splash neon", arc_custom_a="#35d8f0", arc_custom_b="#ff5fd2",
    arc_mid=50.0, c_land=None, c_hideme=None, c_home=None, c_connecting=None, c_connected=None, c_home_marker=None,
    c_exit_marker=None, home_icon="Dot", exit_icon="Dot", glide=False, glide_strength=50.0, detail_max=0,
    home="", test_mode=False, engine="2d")     # these two are kept by the globe panel: home "" = the country of the computer's locale

# (lowest, highest) of every number: what the sliders of the lab allowed
LIMITS = dict(
    arc_dur=(0.3, 4.0), turn_dur=(0.3, 4.0), handshake=(0.0, 3.0), tilt=(0.0, 60.0), glow=(0.0, 1.0),
    dot_size=(0.4, 3.0), marker_size=(0.5, 3.0), spin=(0.0, 30.0), fit=(50.0, 95.0), zoom_limit=(5.0, 180.0),
    arc_mid=(0.0, 100.0), glide_strength=(0.0, 100.0), detail_max=(0, 2))

GROUP = "globe"


def defaults():
    return dict(DEFAULTS)


def _color_ok(text):
    return isinstance(text, str) and len(text) == 7 and text[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in text[1:])


ENGINES = (("auto", "Auto"), ("2d", "2D Software"), ("3d", "3D Hardware"))   # "Globe Engine Type" (English only)
FALLBACK_HOME = "de"


def home_from_locale(locale_name, codes, fallback=FALLBACK_HOME):
    """'el_GR.UTF-8' -> 'gr'. hide.me says 'uk' for Great Britain. A country without a hide.me location gives the fallback."""
    name = (locale_name or "").split(".")[0].split("@")[0]
    parts = name.replace("-", "_").split("_")
    code = parts[1].lower() if len(parts) > 1 else ""
    code = "uk" if code == "gb" else code
    return code if code in codes else fallback


def clean(key, value):
    """The value made fit for `key`: right type, inside its limits, colors as #rrggbb. Unusable values give the default."""
    default = DEFAULTS[key]
    try:
        if default is None or key.startswith("arc_custom_"):      # colors; None = "use the look's own color"
            if value in (None, "", "none", "None"):
                return default
            return value.lower() if _color_ok(value) else default
        if isinstance(default, bool):
            if isinstance(value, str):
                return value.strip().lower() in ("true", "1", "yes", "on")
            return bool(value)
        if isinstance(default, int):
            n = int(float(value))
            lo, hi = LIMITS.get(key, (n, n))
            return max(lo, min(hi, n))
        if isinstance(default, float):
            x = float(value)
            if x != x:                                          # NaN
                return default
            lo, hi = LIMITS.get(key, (x, x))
            return max(lo, min(hi, x))
        if key == "engine":
            return value if value in dict(ENGINES) else default
        return str(value)
    except (TypeError, ValueError):
        return default


def load(settings):
    """All options: the saved ones (cleaned) over the defaults."""
    cfg = defaults()
    settings.beginGroup(GROUP)
    try:
        for key in cfg:
            if settings.contains(key):
                cfg[key] = clean(key, settings.value(key))
    finally:
        settings.endGroup()
    return cfg


def save(settings, cfg):
    """Saves the options that differ from the defaults; the ones equal to a default are removed, so the file stays small."""
    settings.beginGroup(GROUP)
    try:
        for key, default in DEFAULTS.items():
            value = clean(key, cfg.get(key, default))
            if value == default:
                settings.remove(key)
            else:
                settings.setValue(key, value)
    finally:
        settings.endGroup()


def save_keys(settings, cfg, keys):
    """Like save(), but only for `keys` (the globe panel keeps `home` and `test_mode` itself)."""
    settings.beginGroup(GROUP)
    try:
        for key in keys:
            if key not in DEFAULTS:
                continue
            value = clean(key, cfg.get(key, DEFAULTS[key]))
            if value == DEFAULTS[key]:
                settings.remove(key)
            else:
                settings.setValue(key, value)
    finally:
        settings.endGroup()


def reset(settings, keys=None):
    """Back to the defaults: all options, or only `keys`. Returns the new complete options."""
    settings.beginGroup(GROUP)
    try:
        for key in (keys or DEFAULTS):
            settings.remove(key)
    finally:
        settings.endGroup()
    return load(settings)
