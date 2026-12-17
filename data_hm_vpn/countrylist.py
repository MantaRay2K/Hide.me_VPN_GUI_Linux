"""The country list: one row per location with flag, name and marks."""

from PyQt6.QtCore import QEvent, QPoint, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QPainter, QPalette
from PyQt6.QtWidgets import QListWidget, QStyle, QStyledItemDelegate, QToolTip

from data_hm_vpn.countries import name_of
from data_hm_vpn.theme import MARK_AREA, draw_mark, mark_layout


class CountryDelegate(QStyledItemDelegate):
    """Draws a country row (flag + text, as usual) and the three marks at its right end."""

    def __init__(self, view, marks):
        super().__init__(view)
        self.marks = marks

    @staticmethod
    def text_room(width, decoration):
        return max(20, width - MARK_AREA - decoration - 14)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)  # keep long text off the marks
        room = self.text_room(option.rect.width(), option.decorationSize.width())
        option.text = QFontMetrics(option.font).elidedText(option.text, Qt.TextElideMode.ElideRight, room)

    def mark_at(self, row, pos):
        """Which mark ('discord', 'reddit', 'star') is at `pos` in a row, or None."""
        for tag, box in mark_layout(row).items():
            if box.contains(pos):
                return tag
        return None

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        code = index.data(Qt.ItemDataRole.UserRole)
        pal = option.palette
        dark = pal.color(QPalette.ColorRole.Base).lightness() < 128
        boxes = mark_layout(option.rect)
        hover = getattr(option.widget, "hover", None)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & QStyle.StateFlag.State_Selected:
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

    markClicked = pyqtSignal(str, str)       # country code, 'discord' / 'reddit' / 'star'
    menuRequested = pyqtSignal(str, QPoint)  # country code, where to show the menu

    def __init__(self, marks):
        super().__init__()
        self.hover = None                    # (code, tag) under the mouse
        self.delegate = CountryDelegate(self, marks)
        self.setItemDelegate(self.delegate)
        self.viewport().setMouseTracking(True)

    def mark_under(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid():
            return None, None
        return idx.data(Qt.ItemDataRole.UserRole), self.delegate.mark_at(self.visualRect(idx), pos)

    def mousePressEvent(self, event):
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

    def tip_for(self, code, tag):
        on = self.delegate.marks.is_favorite(code) if tag == "star" else self.delegate.marks.has_tag(code, tag)
        if tag == "star":
            return "Favorite (click to remove)" if on else "Add to favorites"
        service, where = tag.capitalize(), name_of(code)
        if on:
            return f"{service} works with {where} (click to turn off)"
        return f"Mark: {service} works with {where}"

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            pos = event.pos()
            code, tag = self.mark_under(pos)
            text = self.tip_for(code, tag) if tag else ""
            idx = self.indexAt(pos)
            if not tag and idx.isValid():  # long rows are shortened: the tooltip has the whole text
                full = idx.data(Qt.ItemDataRole.DisplayRole) or ""
                room = self.delegate.text_room(self.visualRect(idx).width(), self.iconSize().width())
                if QFontMetrics(self.font()).horizontalAdvance(full) > room:
                    text = full
            if text:
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)
