"""The GPU 3D globe: the same globe as `globesoft.GlobeView`, drawn by Qt Quick 3D (OpenGL).

It is a `GlobeView` (so state, timing, camera, picking, the arc and the signals are the software globe's own code):
only the drawing is new. The sphere is a lit 3D model, the land is one texture (dots, borders, outlines) made in a
background thread, the arc is a tube in space, the home and exit markers are flat pictures, the names, the pulse rings
and the zoom level are 2D items of the scene (`globe3d.qml`). City servers work as on the software globe: the marker
and the arc end on the city, its country lights up.

This module needs Qt Quick 3D, so it is only imported when the 3D globe is wanted (`globepanel` does that after the
probe of `globeprobe` has said that this computer can do it). Ported from the globe lab prototype v1.3.

Qt Quick 3D lives in a `QQuickWidget`. The first time one is put into a window that is already open, Qt makes the
platform window again (one flicker; on Wayland the desktop may place the new window itself). Starting in the full
window avoids it, because then the globe exists before the window is first shown.
"""
import math
import threading
from array import array
from base64 import b64encode
from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QPointF, QSize, Qt, QTimer, QUrl, pyqtSignal, qInstallMessageHandler
from PyQt6.QtGui import QColor, QImage, QOpenGLContext, QPainter, QPen, QQuaternion, QSurfaceFormat, QVector3D
from PyQt6.QtQuick import QSGRendererInterface
from PyQt6.QtQuick3D import QQuick3D, QQuick3DGeometry, QQuick3DTextureData
from PyQt6.QtQuickWidgets import QQuickWidget

from data_hm_vpn import globedata
from data_hm_vpn.countries import parent_of
from data_hm_vpn.globelook import SPACE, icon_image, rgb, view_matrix
from data_hm_vpn.globesoft import GlobeView

SPHERE_R = 100.0          # the globe is 100 units wide (radius), the camera looks at it from further away
FOV = 30.0                # vertical field of view at zoom 1, in degrees
QML_FILE = Path(__file__).with_name("globe3d.qml")
# the land texture in three sizes of detail: (width, dot level, dot radius, outline width, glow width, border width) in texture pixels
TIERS = ((4096, 0, 3.1, 3.6, 13.0, 3.0), (6144, 1, 2.7, 2.6, 9.0, 2.2), (6144, 2, 1.6, 1.7, 6.0, 1.6))


# ---- finding an OpenGL format this computer can really create ---------------------------------------------------------------
FORMAT_LABELS = {"qt3d": "Qt Quick 3D's choice", "gl33core": "OpenGL 3.3 core", "es30": "OpenGL ES 3.0", "es32": "OpenGL ES 3.2",
                 "gl33compat": "OpenGL 3.3 compatibility", "default": "plain default"}
GL_CHOSEN = "not chosen"


def make_format(key):
    """The QSurfaceFormat called `key` (a key of FORMAT_LABELS)."""
    P = QSurfaceFormat.OpenGLContextProfile

    def make(version=None, profile=None, gles=False):
        f = QSurfaceFormat()
        if gles:
            f.setRenderableType(QSurfaceFormat.RenderableType.OpenGLES)
        if version:
            f.setVersion(*version)
        if profile is not None:
            f.setProfile(profile)
        f.setDepthBufferSize(24)
        f.setStencilBufferSize(8)
        f.setSamples(0)                      # no multisampling from the window: the 3D view smooths its own edges
        return f

    if key == "qt3d":
        old = qInstallMessageHandler(lambda mode, ctx, msg: None)     # it complains when there is no OpenGL at all
        try:
            ideal = QQuick3D.idealSurfaceFormat()     # Qt Quick 3D's own pick (it tries versions itself)
        finally:
            qInstallMessageHandler(old)
        ideal.setSamples(0)
        return ideal
    return {"gl33core": lambda: make((3, 3), P.CoreProfile), "es30": lambda: make((3, 0), None, True),
            "es32": lambda: make((3, 2), None, True), "gl33compat": lambda: make((3, 3), P.CompatibilityProfile),
            "default": make}[key]()


def describe(fmt):
    kind = "GLES" if fmt.renderableType() == QSurfaceFormat.RenderableType.OpenGLES else "OpenGL"
    prof = {QSurfaceFormat.OpenGLContextProfile.CoreProfile: "core", QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile: "compat"}.get(
        fmt.profile(), "")
    return f"{kind} {fmt.majorVersion()}.{fmt.minorVersion()} {prof}".strip()


def can_create(fmt):
    ctx = QOpenGLContext()
    ctx.setFormat(fmt)
    return ctx.create()


def choose_format(keys=tuple(FORMAT_LABELS)):
    """Tries the formats in the order of `keys` and returns the key of the first one this computer can create, or None.
    Qt's own complaints about the ones that do not work are held back."""
    old = qInstallMessageHandler(lambda mode, ctx, msg: None)
    try:
        for key in keys:
            if can_create(make_format(key)):
                return key
    finally:
        qInstallMessageHandler(old)
    return None


def activate_format(key):
    """Makes `key` the default format of every window made from now on (needed before the first 3D globe)."""
    global GL_CHOSEN
    fmt = make_format(key)
    QSurfaceFormat.setDefaultFormat(fmt)
    GL_CHOSEN = f"{FORMAT_LABELS[key]} ({describe(fmt)})"


# ---- small helpers -----------------------------------------------------------------------------------------------------
def quat_from_matrix(m):
    (r00, r01, r02), (r10, r11, r12), (r20, r21, r22) = m
    tr = r00 + r11 + r22
    if tr > 0:
        s = math.sqrt(tr + 1) * 2
        w, x, y, z = 0.25 * s, (r21 - r12) / s, (r02 - r20) / s, (r10 - r01) / s
    elif r00 > r11 and r00 > r22:
        s = math.sqrt(1 + r00 - r11 - r22) * 2
        w, x, y, z = (r21 - r12) / s, 0.25 * s, (r01 + r10) / s, (r02 + r20) / s
    elif r11 > r22:
        s = math.sqrt(1 + r11 - r00 - r22) * 2
        w, x, y, z = (r02 - r20) / s, (r01 + r10) / s, 0.25 * s, (r12 + r21) / s
    else:
        s = math.sqrt(1 + r22 - r00 - r11) * 2
        w, x, y, z = (r10 - r01) / s, (r02 + r20) / s, (r12 + r21) / s, 0.25 * s
    return QQuaternion(w, x, y, z)


def vec(v, scale=SPHERE_R):
    return QVector3D(v[0] * scale, v[1] * scale, v[2] * scale)


def set_mesh(geo, verts, idx, floats_per_vertex, colors):
    """verts: array('f'); idx: array('I'). Layout: x y z, then (nx ny nz u v) for a sphere or (r g b a) for a tube."""
    A = QQuick3DGeometry.Attribute
    geo.clear()
    geo.setStride(floats_per_vertex * 4)
    geo.setVertexData(QByteArray(verts.tobytes()))
    geo.setIndexData(QByteArray(idx.tobytes()))
    geo.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
    geo.addAttribute(A.Semantic.PositionSemantic, 0, A.ComponentType.F32Type)
    if colors:
        geo.addAttribute(A.Semantic.ColorSemantic, 12, A.ComponentType.F32Type)
    else:
        geo.addAttribute(A.Semantic.NormalSemantic, 12, A.ComponentType.F32Type)
        geo.addAttribute(A.Semantic.TexCoord0Semantic, 24, A.ComponentType.F32Type)
    geo.addAttribute(A.Semantic.IndexSemantic, 0, A.ComponentType.U32Type)
    geo.setBounds(QVector3D(-140, -140, -140), QVector3D(140, 140, 140))
    geo.update()


def sphere_mesh(nlat=96, nlon=192):
    verts, idx = array("f"), array("I")
    for i in range(nlat + 1):
        lat = math.pi / 2 - math.pi * i / nlat
        for j in range(nlon + 1):
            lon = -math.pi + 2 * math.pi * j / nlon
            x, y, z = math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon)
            verts.extend([x * SPHERE_R, y * SPHERE_R, z * SPHERE_R, x, y, z, j / nlon, i / nlat])
    for i in range(nlat):
        for j in range(nlon):
            a = i * (nlon + 1) + j
            b = a + nlon + 1
            idx.extend([a, b, a + 1, a + 1, b, b + 1])      # counter-clockwise seen from outside
    return verts, idx


def tube_mesh(points, colors, radius, sides=6):
    """A tube along a polyline (3D points, in globe units), one RGBA color per point."""
    verts, idx = array("f"), array("I")
    n = len(points)
    if n < 2:
        return verts, idx
    for i, pnt in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(n - 1, i + 1)]
        t = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        tl = math.sqrt(t[0] ** 2 + t[1] ** 2 + t[2] ** 2) or 1.0
        t = (t[0] / tl, t[1] / tl, t[2] / tl)
        pl = math.sqrt(pnt[0] ** 2 + pnt[1] ** 2 + pnt[2] ** 2) or 1.0
        up = (pnt[0] / pl, pnt[1] / pl, pnt[2] / pl)
        n1 = (t[1] * up[2] - t[2] * up[1], t[2] * up[0] - t[0] * up[2], t[0] * up[1] - t[1] * up[0])
        nl = math.sqrt(n1[0] ** 2 + n1[1] ** 2 + n1[2] ** 2) or 1.0
        n1 = (n1[0] / nl, n1[1] / nl, n1[2] / nl)
        n2 = (t[1] * n1[2] - t[2] * n1[1], t[2] * n1[0] - t[0] * n1[2], t[0] * n1[1] - t[1] * n1[0])
        r, g, bl, al = colors[i]
        for s in range(sides):
            ang = 2 * math.pi * s / sides
            c, sn = math.cos(ang) * radius, math.sin(ang) * radius
            verts.extend([pnt[0] + n1[0] * c + n2[0] * sn, pnt[1] + n1[1] * c + n2[1] * sn, pnt[2] + n1[2] * c + n2[2] * sn,
                          r, g, bl, al])
    for k in range(n - 1):
        for s in range(sides):
            a = k * sides + s
            b = k * sides + (s + 1) % sides
            idx.extend([a, b, a + sides, b, b + sides, a + sides])
    return verts, idx


# ---- the land texture: painted in a background thread ------------------------------------------------------------------------
def render_texture(job):
    """-> RGBA bytes (straight alpha) of an equirectangular picture: dots, borders and the outlines of home and exit."""
    W, H = job["W"], job["W"] // 2
    img = QImage(W, H, QImage.Format.Format_RGBA8888_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    sx, sy = W / 360.0, H / 180.0

    def lines(pieces, color, alpha, width):
        pen = QPen(rgb(color, alpha), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for ln in pieces:
            prev, run = None, []
            for la, lo in ln:
                if prev is not None and abs(lo - prev) > 180:          # crossing the date line: start a new piece
                    if len(run) > 1:
                        p.drawPolyline(*run)
                    run = []
                run.append(QPointF((lo + 180) * sx, (90 - la) * sy))
                prev = lo
            if len(run) > 1:
                p.drawPolyline(*run)

    if job["coast"]:
        lines(job["coast_lines"], job["border"], 110, job["border_w"] * 0.9)
    if job["borders"]:
        lines(job["border_lines"], job["border"], 200, job["border_w"])
    p.setPen(Qt.PenStyle.NoPen)
    by_cat = [[], [], [], []]
    for pt, cat in zip(job["pts"], job["cats"]):
        by_cat[cat].append(pt)
    glow, size, rr0 = job["glow"], job["size"], job["rr"]
    for cat in (0, 1, 3, 2):
        col = job["colors"][cat]
        for halo_on in ((True, False) if cat >= 1 else (False,)):
            p.setBrush(rgb(col, int((95 if cat >= 2 else 40) * glow)) if halo_on else rgb(col, 255 if cat else 215))
            rr = rr0 * size * (2.6 if halo_on else (1.15 if cat else 1.0))
            for la, lo in by_cat[cat]:
                rx = min(rr / max(math.cos(math.radians(la)), 0.12), rr * 6)
                p.drawEllipse(QPointF((lo + 180) * sx, (90 - la) * sy), rx, rr)
    for ring, color, on in ((job["home_ring"], job["colors"][3], True), (job["exit_ring"], job["exit_color"], job["active"])):
        if on:
            lines(ring, color, int(70 * glow), job["glow_w"])
            lines(ring, color, 235, job["line_w"])
    p.end()
    out = img.convertToFormat(QImage.Format.Format_RGBA8888)           # straight alpha, as the texture wants it
    return out.constBits().asstring(out.sizeInBytes())


class TextureWorker(QObject):
    done = pyqtSignal(object, object, float)         # key, bytes, seconds




# ---- the globe widget ------------------------------------------------------------------------------------------------------
class Globe3D(GlobeView):
    rendered = pyqtSignal()           # the first picture was drawn by the GPU
    failed = pyqtSignal(str)          # the 3D view could not start (the panel goes back to the software globe)

    def __init__(self, cfg=None, parent=None):
        self._ready = False
        super().__init__(cfg, parent)
        self.pin_codes = list(self.pin_vec)
        self.frames_total = 0
        self.sync_ms = []
        self.swaps = 0
        self.swap_t = perf_counter()
        self.fps3d = 0.0
        self._tex_key = None
        self._tex_busy = False
        self._tex_ms = 0.0
        self._cam_cache = None
        self._icon_keys = {}
        self.sphere_geo, self.arc_geo, self.glow_geo = (QQuick3DGeometry() for _ in range(3))
        self.tex = QQuick3DTextureData()
        self.old_tex = None
        self.worker = TextureWorker()
        self.worker.done.connect(self.on_texture)
        verts, idx = sphere_mesh()
        set_mesh(self.sphere_geo, verts, idx, 8, False)
        self.qw = QQuickWidget(self)
        self.qw.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)   # the mouse is handled by the software globe's code
        self.qw.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.qw.setSource(QUrl.fromLocalFile(str(QML_FILE)))
        self.root = self.qw.rootObject()
        if self.root is None:
            errors = "; ".join(e.toString() for e in self.qw.errors())
            QTimer.singleShot(0, lambda: self.failed.emit("Qt Quick 3D could not load the scene: " + errors))
            return
        for name, obj in (("sphereGeo", self.sphere_geo), ("arcGeo", self.arc_geo), ("glowGeo", self.glow_geo), ("texData", self.tex)):
            self.root.setProperty(name, obj)
        self.root.setProperty("pinPositions", [vec(self.pin_vec[c], SPHERE_R * 1.004) for c in self.pin_codes])
        self.qw.quickWindow().afterRendering.connect(self.on_swap)
        self._ready = True
        self.qw.setGeometry(0, 0, self.width(), self.height())
        self.raise_layers()
        self.sync()
        QTimer.singleShot(5000, self.check_alive)

    def raise_layers(self):
        """The Easter egg layers (`ufo`, `hint`) fly over the 3D picture."""
        for layer in (self.ufo, self.hint):
            if layer:
                layer.raise_()

    # ---- the camera: zoom changes the field of view, the distance stays the same -------------------------------------------
    def camera_params(self):
        """-> (k, D): pixels per unit at distance 1 (grows with zoom), and the camera distance."""
        w, h = self.width(), self.height()
        key = (w, h, round(self.zoom, 5))
        if self._cam_cache and self._cam_cache[0] == key:
            return self._cam_cache[1]
        R1 = min(w, h) / 2 * 0.72
        k1 = (h / 2) / math.tan(math.radians(FOV) / 2)
        D = math.sqrt(SPHERE_R ** 2 + (k1 * SPHERE_R / R1) ** 2)             # puts the globe's edge at radius R1 when zoom is 1
        self._cam_cache = (key, (k1 * self.zoom, D))
        return k1 * self.zoom, D

    def shift_world(self):
        """The globe is moved by this much (x, y, in units) to bring an arc to the middle of the view."""
        return self.pan[0] * SPHERE_R, -self.pan[1] * SPHERE_R

    def geom(self):
        w, h = self.width(), self.height()
        k, D = self.camera_params()
        sx, sy = self.shift_world()
        return w / 2 + sx * k / D, h / 2 - sy * k / D, min(w, h) / 2 * 0.72 * self.zoom

    def project(self, m, v, cx, cy, R):
        k, D = self.camera_params()
        X = m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2]
        Y = m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2]
        Z = m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]
        sx, sy = self.shift_world()
        depth = D - Z * SPHERE_R
        return (self.width() / 2 + (X * SPHERE_R + sx) * k / depth, self.height() / 2 - (Y * SPHERE_R + sy) * k / depth,
                Z - SPHERE_R / D, X, Y)

    def pick(self, pos):
        cx, cy, R = self.geom()
        m = view_matrix(self.lat0, self.lon0)
        best, code = 14.0, ""
        for c, v in self.pin_vec.items():
            sx, sy, z, _, _ = self.project(m, v, cx, cy, R)
            d = math.hypot(sx - pos.x(), sy - pos.y())
            if z > 0 and d < best:
                best, code = d, c
        if code:
            return code
        k, D = self.camera_params()
        shx, shy = self.shift_world()
        dx, dy, dz = (pos.x() - self.width() / 2) / k, -(pos.y() - self.height() / 2) / k, -1.0   # the ray through the pixel
        ox, oy, oz = -shx, -shy, D                                                            # camera, seen from the globe's middle
        a, b, c = dx * dx + dy * dy + dz * dz, 2 * (ox * dx + oy * dy + oz * dz), ox * ox + oy * oy + oz * oz - SPHERE_R ** 2
        disc = b * b - 4 * a * c
        if disc < 0:
            return ""
        t = (-b - math.sqrt(disc)) / (2 * a)
        X, Y, Z = (ox + t * dx) / SPHERE_R, (oy + t * dy) / SPHERE_R, (oz + t * dz) / SPHERE_R
        return self.owner_at(self.unrotate(X, Y, Z))

    def maybe_ufo(self, pos):
        """The Easter egg: zoomed all the way out, a click in space (not on the earth)."""
        cx, cy, R = self.geom()
        if self.zoom <= self.ZMIN * 1.08 and math.hypot(pos.x() - cx, pos.y() - cy) > R * 1.02 and self.ufo:
            self.ufo.start()

    # nothing to paint here: Qt Quick does it
    def paintEvent(self, _event):
        pass

    def update(self):
        super().update()
        if self._ready:
            self.sync()

    def resizeEvent(self, e):
        if self._ready:
            self.qw.setGeometry(0, 0, self.width(), self.height())
            self.sync()
        super().resizeEvent(e)

    def check_alive(self):
        if self.frames_total == 0:
            self.failed.emit("the 3D view drew no picture")

    def on_swap(self):
        self.frames_total += 1
        if self.frames_total == 1:
            api = self.qw.quickWindow().rendererInterface().graphicsApi()
            if api in (QSGRendererInterface.GraphicsApi.Software, QSGRendererInterface.GraphicsApi.Null, QSGRendererInterface.GraphicsApi.Unknown):
                # without a usable GPU Qt Quick silently falls back to a software renderer that shows no 3D at all
                self.failed.emit("Qt could not use the graphics card for Qt Quick 3D")
                return
            self.rendered.emit()
        self.swaps += 1
        now = perf_counter()
        if now - self.swap_t >= 0.5:
            self.fps3d = self.swaps / (now - self.swap_t)
            self.swaps, self.swap_t = 0, now

    # ---- the texture ---------------------------------------------------------------------------------------------------------
    def tier(self):
        """Which size of texture: decided by the zoom we are at, or heading for when zooming in."""
        return min(self.wanted_tier(), int(self.cfg["detail_max"]))

    def wanted_zoom(self):
        target = self.cam[1][2] if self.cam else self.zoom
        return max(self.zoom, target)

    def wanted_tier(self):
        z = self.wanted_zoom()
        return 2 if z >= 5.0 else 1 if z >= 2.2 else 0

    def tex_key(self):
        c = self.cfg
        active = self.state != "idle" or self.progress > 0
        return (self.tier(), self.wanted_zoom() >= 2.2, parent_of(self.home), parent_of(self.exit), active, self.state_color() if active else "",
                c["light"], c["glow"], c["dot_size"], c["borders"], c["coast"], c["c_land"], c["c_hideme"], c["c_home"], c["c_connecting"],
                c["c_connected"])

    def start_texture_job(self, key):
        tier = key[0]
        W, level, rr, line_w, glow_w, border_w = TIERS[tier]
        lvl = self.level(level)
        pal = self.pal
        active = key[4]
        hi = 1 if key[1] else 0
        job = dict(W=W, hi=hi, pts=lvl.pts, cats=self.cats(level), rr=rr, line_w=line_w, glow_w=glow_w, border_w=border_w,
                   glow=self.cfg["glow"], size=self.cfg["dot_size"], borders=self.cfg["borders"], coast=self.cfg["coast"],
                   border=pal["rim"], active=active,
                   border_lines=globedata.borders(hi) if self.cfg["borders"] else [], coast_lines=globedata.coast(hi) if self.cfg["coast"] else [],
                   home_ring=globedata.outline(key[2]), exit_ring=globedata.outline(key[3]) if active else [],
                   exit_color=self.state_color() if active else pal["land_exit"],
                   colors=(self.col("land"), self.col("hideme"), self.state_color() if active else pal["land_exit"], self.col("home")))
        self._tex_busy = True

        def work():
            t0 = perf_counter()
            data = render_texture(job)
            self.worker.done.emit(key, data, perf_counter() - t0)

        threading.Thread(target=work, daemon=True).start()

    def on_texture(self, key, data, seconds):
        """Back in the main thread: hand the finished picture to Qt Quick 3D."""
        W = TIERS[key[0]][0]
        fresh = QQuick3DTextureData()      # a new object each time: Qt Quick then uploads it again for sure
        fresh.setSize(QSize(W, W // 2))
        fresh.setFormat(QQuick3DTextureData.Format.RGBA8)
        fresh.setHasTransparency(True)
        fresh.setTextureData(QByteArray(data))
        self.old_tex, self.tex = self.tex, fresh                           # keep the old one alive until the next change
        self.root.setProperty("texData", fresh)
        self._tex_key, self._tex_busy, self._tex_ms = key, False, seconds * 1000
        self.sync()

    # ---- the home and exit icons: the software globe's own icon code draws a picture, shown as a flat sprite --------------
    def sync_icon(self, role, color, sx, sy, z):
        r = self.root
        kind = self.cfg[role + "_icon"]
        r.setProperty(role + "Sphere", False)                  # every marker, the dot too, is a picture of the same size
        r.setProperty(role + "X", sx)
        r.setProperty(role + "Y", sy)
        r.setProperty(role + "Vis", z > 0.02)
        key = (kind, color.name())
        if self._icon_keys.get(role) != key:
            img, (ax, ay) = icon_image(kind, color.name(), 128)
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buf, "PNG")
            r.setProperty(role + "IconSrc", QUrl("data:image/png;base64," + bytes(b64encode(bytes(buf.data()))).decode("ascii")))
            r.setProperty(role + "Ax", ax)
            r.setProperty(role + "Ay", ay)
            self._icon_keys[role] = key
        r.setProperty("iconPx", 17.5 * self.cfg["marker_size"])

    # ---- the arc as a tube ------------------------------------------------------------------------------------------------
    def sync_arc(self):
        r = self.root
        if not self.arc_world or self.progress <= 0.001:
            r.setProperty("arcOn", False)
            r.setProperty("headOn", False)
            return
        n = len(self.arc_world) - 1
        head = self.progress * n
        k_end = min(n, int(head))
        pulse = (self.clock * 0.42) % 1.0 if self.state == "connected" else None
        cols = []
        for i in range(n + 1):
            t = i / n
            col = self.arc_color(t)
            boost = 1.0 + 1.6 * max(0.0, 1 - (head - i) / (0.16 * n)) if self.state in ("connecting", "disconnecting") else 1.0
            if pulse is not None:
                boost += 1.7 * max(0.0, 1 - abs(t - pulse) / 0.10)
            cols.append((col.redF(), col.greenF(), col.blueF(), boost))
        pts = [tuple(c * SPHERE_R for c in v) for v in self.arc_world[:k_end + 1]]
        cs = cols[:k_end + 1]
        if k_end < n and head - k_end > 1e-3:
            a, b = self.arc_world[k_end], self.arc_world[k_end + 1]
            f = head - k_end
            hp = tuple((a[j] + (b[j] - a[j]) * f) * SPHERE_R for j in range(3))
            pts.append(hp)
            cs.append(cols[k_end])
        else:
            hp = pts[-1]
        glow = self.cfg["glow"]
        thin = 1.0 / max(1.0, self.zoom) ** 0.55                         # the tube gets thinner as we zoom in, so it stays a line
        core = [(min(1.0, rr * (0.8 + 0.2 * b)), min(1.0, g * (0.8 + 0.2 * b)), min(1.0, bl * (0.8 + 0.2 * b)), 1.0) for rr, g, bl, b in cs]
        halo = [(rr, g, bl, min(1.0, 0.16 * glow * b)) for rr, g, bl, b in cs]
        verts, idx = tube_mesh(pts, core, 0.5 * thin)
        set_mesh(self.arc_geo, verts, idx, 7, True)
        verts, idx = tube_mesh(pts, halo, 2.3 * thin)
        set_mesh(self.glow_geo, verts, idx, 7, True)
        r.setProperty("arcOn", len(pts) > 1)
        heading = self.state in ("connecting", "disconnecting") and 0 < self.progress < 1
        r.setProperty("headOn", heading)
        if heading:
            r.setProperty("headPos", QVector3D(*hp))
            r.setProperty("headColor", QColor.fromRgbF(*cs[-1][:3]))

    # ---- push everything to the scene ---------------------------------------------------------------------------------------
    def sync(self):
        if not self._ready:
            return
        t0 = perf_counter()
        r, cfg, pal = self.root, self.cfg, self.pal
        cx, cy, R = self.geom()
        k, D = self.camera_params()
        m = view_matrix(self.lat0, self.lon0)
        sh = self.shift_world()
        zoom = self.zoom
        r.setProperty("globeRot", quat_from_matrix(m))
        r.setProperty("globePos", QVector3D(sh[0], sh[1], 0.0))
        r.setProperty("camZ", D)
        r.setProperty("fov", math.degrees(2 * math.atan(math.tan(math.radians(FOV) / 2) / zoom)))
        r.setProperty("rpx", R)
        r.setProperty("cx", cx)
        r.setProperty("cy", cy)
        light = bool(cfg["light"])
        r.setProperty("keyLight", 1.15 if light else 1.0)
        r.setProperty("fillLight", 0.7 if light else 0.45)
        r.setProperty("edgeDark", 0.12 if light else 0.5)
        r.setProperty("glow", float(cfg["glow"]))
        r.setProperty("atmos", bool(cfg["atmos"]))
        r.setProperty("pinsOn", bool(cfg["pins"]))
        r.setProperty("spaceA", QColor(SPACE["space0"]))          # space is always dark
        r.setProperty("spaceB", QColor(SPACE["space1"]))
        r.setProperty("rimColor", QColor(pal["rim"]))
        r.setProperty("textColor", QColor(pal["text"]))
        r.setProperty("textOutline", QColor(pal["ocean_lo"]))
        r.setProperty("oceanColor", QColor(pal["ocean"] if light else pal["ocean_hi"]))
        r.setProperty("pinColor", QColor(pal["rim"]))
        r.setProperty("zoomText", self.zoom_text())
        r.setProperty("zoomRim", QColor(SPACE["rim"]))
        want = self.tex_key()
        if want != self._tex_key and not self._tex_busy:
            self.start_texture_job(want)
        r.setProperty("hoverIndex", self.pin_codes.index(self.hover) if self.hover in self.pin_codes else -1)
        exit_color = QColor(self.marker_color("exit"))
        ring_color = QColor(self.state_color() if self.state != "idle" else pal["land_exit"])
        size = cfg["marker_size"]
        r.setProperty("pinScale", size / max(1.0, zoom) ** 0.6)
        r.setProperty("markerBase", size / max(1.0, zoom) ** 0.6)
        r.setProperty("ringScale", size)
        r.setProperty("homePos", vec(self.node_vec[self.home], SPHERE_R * 1.006))
        r.setProperty("exitPos", vec(self.node_vec[self.exit], SPHERE_R * 1.006))
        r.setProperty("homeOn", True)
        r.setProperty("exitOn", True)
        r.setProperty("homeColor", QColor(self.marker_color("home")))
        r.setProperty("exitColor", exit_color)
        r.setProperty("exitRingColor", ring_color)
        r.setProperty("markerScale", 1.0 + (0.18 * math.sin(self.clock * 6.0) if self.state == "connecting" else 0.0))
        self.sync_arc()
        sx, sy, z, _, _ = self.project(m, self.node_vec[self.exit], cx, cy, R)
        self.sync_icon("exit", exit_color, sx, sy, z)
        hx, hy, hz, _, _ = self.project(m, self.node_vec[self.home], cx, cy, R)
        self.sync_icon("home", QColor(self.marker_color("home")), hx, hy, hz)
        if self.state in ("connecting", "disconnecting"):
            rings = [((self.clock * 0.9 + k_ / 2) % 1.0) for k_ in range(2)]
        elif self.state == "connected":
            rings = [self.since_connected / 0.9] if self.since_connected <= 0.9 else [(self.clock * 0.42 + 0.5) % 1.0]
        else:
            rings = []
        r.setProperty("ring0", rings[0] if len(rings) > 0 else -1.0)
        r.setProperty("ring1", rings[1] if len(rings) > 1 else -1.0)
        labels = self.compute_labels(m, cx, cy, R)[:70]
        r.setProperty("labelCount", len(labels))
        r.setProperty("labelPx", self.label_font().pixelSize())
        r.setProperty("labelData", [v for x, y, _, _ in labels for v in (x, y)])
        r.setProperty("labelTexts", [t for _, _, t, _ in labels])
        r.setProperty("labelBold", [b for _, _, _, b in labels])
        self.sync_ms.append((perf_counter() - t0) * 1000)
        if len(self.sync_ms) > 40:
            self.sync_ms.pop(0)
        if cfg["fps"]:
            api = str(self.qw.quickWindow().rendererInterface().graphicsApi()).split(".")[-1]
            r.setProperty("hud", f"python {sum(self.sync_ms) / len(self.sync_ms):.1f} ms per frame   {self.fps3d:.0f} fps   {api}   "
                                 f"zoom {zoom:.1f}x   texture {TIERS[self.tier()][0]} px (made in {self._tex_ms:.0f} ms)   gl: {GL_CHOSEN}")
        else:
            r.setProperty("hud", "")
