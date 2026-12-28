"""Tabs in the neon look of the globe, used by the Settings window and the Globe Advanced Settings (GAS).

A style sheet remembers the colours it worked out when its window was first shown, and it holds the widget's own palette
back, so after a light <-> dark switch the tabs and everything on them kept the old mode (this was the GAS bug of 2.1).
StyledTabs puts its style sheet on again when the colours have changed."""
from PyQt6.QtCore import QEvent, QTimer
from PyQt6.QtWidgets import QApplication, QTabWidget

NEON = "#35d8f0"          # the globe's neon blue

TAB_STYLE = f"""
QTabWidget::pane {{ border: 1px solid {NEON}; border-radius: 4px; top: -1px; }}
QTabBar::tab {{ border: 1px solid {NEON}; border-bottom: none; border-top-left-radius: 5px; border-top-right-radius: 5px;
               padding: 5px 11px; margin-right: 2px; margin-top: 3px; background: palette(button); }}
QTabBar::tab:selected {{ background: palette(window); font-weight: bold; margin-top: 0px; }}
"""


class StyledTabs(QTabWidget):
    restyle_due = False        # (class values: Qt can send events while the widget is still being made)
    styled_for = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(TAB_STYLE)
        self.styled_for = QApplication.palette().cacheKey()

    def showEvent(self, event):
        """Hidden while the mode was switched (the usual case): the colours are put right before the first paint."""
        super().showEvent(event)
        self.window().installEventFilter(self)      # (a second install only moves the filter to the front)
        if QApplication.palette().cacheKey() != self.styled_for:
            self.restyle()

    def eventFilter(self, obj, event):
        """Switched while visible: a style sheet holds the widget's own palette back, so it never hears of the switch,
        but its window does. The window hears before its children do, so the new colours are put on a moment later."""
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and not self.restyle_due:
            self.restyle_due = True
            QTimer.singleShot(0, self.restyle)
        return False

    def restyle(self):
        self.restyle_due = False
        self.styled_for = QApplication.palette().cacheKey()
        self.setStyleSheet("")                  # forget the old colours ...
        self.setStyleSheet(TAB_STYLE)           # ... and work them out again
