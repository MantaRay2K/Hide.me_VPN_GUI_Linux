"""The country list: one row per location with flag, name and marks."""

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QIcon, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QListWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolTip

from data_hm_vpn.countries import cities_of, is_city, name_of, parent_of
from data_hm_vpn.i18n import t
from data_hm_vpn.theme import MARK_AREA, draw_mark, mark_layout


GUTTER = 22     # the left strip of every row: the + / - box of a country that has city servers
BOX = 13        # the + / - box: an odd size, so that its middle is a pixel and the cross is sharp and in the centre
INDENT = 14     # a city row is moved this much to the right of its country's flag


class CountryDelegate(QStyledItemDelegate):
    """Draws a row by hand: the + / - box or the L connector, the flag, the text, and the three marks at the right end."""

    def __init__(self, view, marks):
        super().__init__(view)
        self.marks = marks

    @staticmethod
    def text_room(width, decoration):
        return max(20, width - MARK_AREA - decoration - 14)

    @staticmethod
    def left_of(code):
        """Where a row's flag starts, counted from the row's left edge."""
        return GUTTER + (INDENT if is_city(code) else 0)

    @staticmethod
    def box_of(row):
        """The clickable + / - box in the left strip."""
        return QRect(row.left() + 4, row.top() + (row.height() - BOX) // 2, BOX, BOX)

    def expand_at(self, code, row, pos):
        return bool(cities_of(code)) and QRect(row.left(), row.top(), GUTTER, row.height()).contains(pos)

    def mark_at(self, row, pos):
        """Which mark ('discord', 'reddit', 'star') is at `pos` in a row, or None."""
        for tag, box in mark_layout(row).items():
            if box.contains(pos):
                return tag
        return None

    def paint_gutter(self, painter, option, code, expanded, hover):
        """The + / - box of a country with city servers, or the L connector of a city."""
        row, pal = option.rect, option.palette
        ink = pal.color(QPalette.ColorRole.PlaceholderText)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            ink = pal.color(QPalette.ColorRole.HighlightedText)
        painter.setPen(QPen(ink, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if cities_of(code):
            box = self.box_of(row)
            if hover:
                glow = pal.color(QPalette.ColorRole.Highlight)
                glow.setAlpha(70)
                painter.setBrush(glow)
            painter.drawRoundedRect(QRectF(box).adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            cx, cy = box.x() + BOX / 2, box.y() + BOX / 2          # the middle of the box (the middle of a pixel)
            painter.drawLine(QPointF(cx - 3.5, cy), QPointF(cx + 3.5, cy))
            if not expanded:
                painter.drawLine(QPointF(cx, cy - 3.5), QPointF(cx, cy + 3.5))
        elif is_city(code):
            x, mid = row.left() + 11, row.top() + row.height() // 2
            last = cities_of(parent_of(code))[-1] == code
            painter.drawLine(x, row.top(), x, mid if last else row.bottom() + 1)
            painter.drawLine(x, mid, row.left() + self.left_of(code) - 4, mid)

    def paint(self, painter, option, index):
        code = index.data(Qt.ItemDataRole.UserRole)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        pal = option.palette
        dark = pal.color(QPalette.ColorRole.Base).lightness() < 128
        widget = option.widget
        hover = getattr(widget, "hover", None)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        # 1. the row itself (background, selection, focus), without icon and text
        text, icon = opt.text, QIcon(opt.icon)       # (a copy: opt.icon is cleared next)
        opt.text, opt.icon = "", QIcon()
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDecoration
        style = widget.style() if widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 2. the + / - box or the L, the flag and the text
        self.paint_gutter(painter, option, code, bool(getattr(widget, "expanded", ())) and code in widget.expanded,
                          hover == (code, "expand"))
        row = option.rect
        size = option.decorationSize
        x = row.left() + self.left_of(code)
        icon.paint(painter, QRect(x, row.top() + (row.height() - size.height()) // 2, size.width(), size.height()),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        x += size.width() + 6
        room = self.text_room(row.right() - x + MARK_AREA + 14, 0)
        painter.setFont(opt.font)
        brush = index.data(Qt.ItemDataRole.ForegroundRole)
        if selected:
            painter.setPen(pal.color(QPalette.ColorRole.HighlightedText))
        elif brush is not None and brush.style() != Qt.BrushStyle.NoBrush:
            painter.setPen(brush.color())
        else:
            painter.setPen(pal.color(QPalette.ColorRole.Text))
        shown = QFontMetrics(opt.font).elidedText(text, Qt.TextElideMode.ElideRight, room)
        painter.drawText(QRect(x, row.top(), max(1, row.right() - x - MARK_AREA - 8), row.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, shown)
        # 3. the marks
        boxes = mark_layout(row)
        if selected:
            # on the blue selected row, each group sits on a plate so grey and colours stay readable
            plate = pal.color(QPalette.ColorRole.Base)
            plate.setAlpha(238)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(plate)
            for group in (boxes["discord"].united(boxes["reddit"]), boxes["star"]):
                painter.drawRoundedRect(QRectF(group).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        for tag, box in boxes.items():
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            if hover == (code, tag):
                glow = pal.color(QPalette.ColorRole.Highlight)
                glow.setAlpha(60)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                painter.drawRoundedRect(QRectF(box).adjusted(1, 1, -1, -1), 6, 6)
            draw_mark(painter, tag, box, on, dark)
        painter.restore()


class CountryList(QListWidget):
    """The country list. A click on a mark toggles it and nothing else; right-click opens the menu."""

    markClicked = pyqtSignal(str, str)       # country code, 'discord' / 'reddit' / 'star' / 'expand' (the + / - box)
    menuRequested = pyqtSignal(str, QPoint)  # country code, where to show the menu

    def __init__(self, marks):
        super().__init__()
        self.hover = None                    # (code, tag) under the mouse
        self.expanded = set()                # the countries whose city servers are shown
        self.follow = False                  # at the start the current country stays in view while the window settles (see start_following)
        self.delegate = CountryDelegate(self, marks)
        self.setItemDelegate(self.delegate)
        self.viewport().setMouseTracking(True)

    FOLLOW_MS = 2000                         # how long after the start a resize may still move the list

    def center_current(self):
        """The current (connected) country in the middle of the list, and at least fully in view: near the end of the list
        or in a short list the middle is not possible and a row would be half cut."""
        item = self.currentItem()
        if item is None:
            return
        self.scrollToItem(item, QListWidget.ScrollHint.PositionAtCenter)
        row, view = self.visualItemRect(item), self.viewport().rect()
        if row.top() < view.top() or row.bottom() > view.bottom():
            self.scrollToItem(item, QListWidget.ScrollHint.EnsureVisible)

    def start_following(self):
        """At the start: centre the current country now, and again when the list changes height while the window settles
        (the log and the list share the height); the user's first click, key or wheel turn ends it, and so does the time."""
        self.follow = True
        self.center_current()
        QTimer.singleShot(self.FOLLOW_MS, self.stop_following)

    def stop_following(self):
        self.follow = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.follow:
            self.center_current()

    def wheelEvent(self, event):
        self.follow = False
        super().wheelEvent(event)

    def mark_under(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid():
            return None, None
        code, row = idx.data(Qt.ItemDataRole.UserRole), self.visualRect(idx)
        if self.delegate.expand_at(code, row, pos):
            return code, "expand"
        return code, self.delegate.mark_at(row, pos)

    def mousePressEvent(self, event):
        self.follow = False
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()  # the menu is about the row clicked; the selection stays where it is
            return
        if event.button() == Qt.MouseButton.LeftButton:
            code, tag = self.mark_under(event.position().toPoint())
            if tag:
                event.accept()
                self.markClicked.emit(code, tag)
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.mark_under(event.position().toPoint())[1]:
            self.mousePressEvent(event)  # a fast second click toggles again
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        code, tag = self.mark_under(event.position().toPoint())
        now = (code, tag) if tag else None
        if now != self.hover:
            self.hover = now
            self.viewport().update()
            if now:
                self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self.hover:
            self.hover = None
            self.viewport().update()
            self.viewport().unsetCursor()
        super().leaveEvent(event)

    def contextMenuEvent(self, event):
        if event.reason() == event.Reason.Keyboard:  # the Menu key: the current row
            idx = self.currentIndex()
            if idx.isValid():
                where = self.viewport().mapToGlobal(self.visualRect(idx).center())
                self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), where)
            return
        idx = self.indexAt(event.pos())
        if idx.isValid():
            self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), event.globalPos())

    def keyPressEvent(self, event):
        """Right opens the city servers of a country, Left closes them (from a city row: back to its country)."""
        self.follow = False
        idx = self.currentIndex()
        code = idx.data(Qt.ItemDataRole.UserRole) if idx.isValid() else None
        if code and event.key() == Qt.Key.Key_Right and cities_of(code) and code not in self.expanded:
            self.markClicked.emit(code, "expand")
            return
        if code and event.key() == Qt.Key.Key_Left:
            owner = parent_of(code)
            if owner in self.expanded:
                self.markClicked.emit(owner, "expand")
                return
        super().keyPressEvent(event)

    def tip_for(self, code, tag):
        if tag == "expand":
            return t("tip.collapse" if code in self.expanded else "tip.expand", country=name_of(code))
        on = self.delegate.marks.is_favorite(code) if tag == "star" else self.delegate.marks.has_tag(code, tag)
        if tag == "star":
            return t("tip.favorite_remove") if on else t("tip.favorite_add")
        return t("tip.mark_on" if on else "tip.mark_off", service=tag.capitalize(), country=name_of(code))

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            pos = event.pos()
            code, tag = self.mark_under(pos)
            text = self.tip_for(code, tag) if tag else ""
            idx = self.indexAt(pos)
            if not tag and idx.isValid():  # long rows are shortened: the tooltip has the whole text
                full = idx.data(Qt.ItemDataRole.DisplayRole) or ""
                room = self.delegate.text_room(self.visualRect(idx).width() - self.delegate.left_of(idx.data(Qt.ItemDataRole.UserRole)),
                                               self.iconSize().width() + 6)
                if QFontMetrics(idx.data(Qt.ItemDataRole.FontRole) or self.font()).horizontalAdvance(full) > room:
                    text = full
            if text:
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)
