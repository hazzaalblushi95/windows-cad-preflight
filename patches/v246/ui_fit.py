# SPDX-License-Identifier: GPL-3.0-or-later
"""Runtime screen fit for the Delta workbench (interface only).

The program reads the work area of the screen it is on when it starts, keeps
the main window inside that area, scales toolbar icons and the interface font
to the space that is actually there, and gives the dock panels a scroll area
so a short or narrow screen scrolls instead of clipping. No geometry,
calculation, drawing or export code is touched here.
"""
from PySide import QtCore, QtWidgets

_BASE_POINT = [None]
_HOOKED = [False]


def main_window():
    try:
        import FreeCADGui
        return FreeCADGui.getMainWindow()
    except Exception:
        return None


def screen_of(widget=None):
    app = QtWidgets.QApplication.instance()
    if app is None:
        return None
    scr = None
    if widget is not None:
        try:
            scr = widget.screen()
        except Exception:
            scr = None
    if scr is None:
        try:
            scr = app.primaryScreen()
        except Exception:
            scr = None
    return scr


def work_area(widget=None):
    scr = screen_of(widget)
    if scr is None:
        return QtCore.QRect(0, 0, 1024, 768)
    return scr.availableGeometry()


def is_tiny(avail=None):
    avail = work_area() if avail is None else avail
    return avail.width() < 1100 or avail.height() < 640


def is_small(avail=None):
    avail = work_area() if avail is None else avail
    return avail.width() < 1280 or avail.height() < 760


def scroll(inner):
    """Put a widget inside a scroll area so it never forces a bigger window."""
    area = QtWidgets.QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QtWidgets.QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
    area.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
    area.setWidget(inner)
    return area


def dock_width(avail=None):
    avail = work_area() if avail is None else avail
    return max(260, min(400, int(avail.width() * 0.28)))


def fit_dock(dock, avail=None):
    """Width limits derived from the screen instead of fixed pixels."""
    avail = work_area(dock) if avail is None else avail
    dock.setMinimumWidth(max(200, min(280, avail.width() // 5)))
    dock.setMaximumWidth(max(320, min(440, int(avail.width() * 0.36))))
    return dock


def stack_dock(dock):
    """Tab a Delta panel next to an already open Delta panel to save width."""
    mw = main_window()
    if mw is None:
        return dock
    others = [d for d in mw.findChildren(QtWidgets.QDockWidget)
              if d is not dock and str(d.objectName()).startswith('Delta') and d.isVisible()]
    for other in others:
        try:
            mw.tabifyDockWidget(other, dock)
        except Exception:
            pass
    if others:
        dock.raise_()
    return dock


def fit_dialog(dialog, width=None, height=None, avail=None):
    """Keep a dialog inside the work area instead of a fixed pixel size."""
    avail = work_area(dialog) if avail is None else avail
    want_w = dialog.width() if width is None else width
    want_h = dialog.height() if height is None else height
    dialog.resize(min(want_w, int(avail.width() * 0.92)), min(want_h, int(avail.height() * 0.90)))
    return dialog


def scale_ui(mw=None, avail=None):
    """Icons and interface font follow the space that is there."""
    mw = main_window() if mw is None else mw
    avail = work_area(mw) if avail is None else avail
    icon = 16 if is_tiny(avail) else (20 if is_small(avail) else 24)
    if mw is not None:
        for bar in mw.findChildren(QtWidgets.QToolBar):
            try:
                bar.setIconSize(QtCore.QSize(icon, icon))
            except Exception:
                pass
    app = QtWidgets.QApplication.instance()
    if app is not None:
        if _BASE_POINT[0] is None:
            _BASE_POINT[0] = app.font().pointSizeF()
        base = _BASE_POINT[0] if _BASE_POINT[0] > 0 else 9.0
        factor = 1.0 if avail.width() >= 1440 and avail.height() >= 860 else (0.9 if not is_tiny(avail) else 0.8)
        want = max(8.0, min(base, base * factor))
        font = app.font()
        if abs(font.pointSizeF() - want) > 0.25:
            font.setPointSizeF(want)
            app.setFont(font)
    return icon


def fit_window(mw=None):
    """Never let the main window be bigger than the work area."""
    mw = main_window() if mw is None else mw
    if mw is None:
        return None
    avail = work_area(mw)
    aw, ah = avail.width(), avail.height()
    mw.setMinimumSize(QtCore.QSize(min(480, aw), min(360, ah)))
    if not (mw.isMaximized() or mw.isFullScreen()):
        frame = mw.frameGeometry()
        border_w = max(0, frame.width() - mw.width())
        border_h = max(0, frame.height() - mw.height())
        width = min(frame.width(), aw - border_w)
        height = min(frame.height(), ah - border_h)
        if width != frame.width() or height != frame.height():
            mw.resize(width, height)
            frame = mw.frameGeometry()
        x = max(avail.left(), min(frame.x(), avail.left() + aw - frame.width()))
        y = max(avail.top(), min(frame.y(), avail.top() + ah - frame.height()))
        if (x, y) != (frame.x(), frame.y()):
            mw.move(x, y)
    scale_ui(mw, avail)
    frame = mw.frameGeometry()
    return {'available': [aw, ah],
            'window': [frame.x(), frame.y(), frame.width(), frame.height()],
            'inside': bool(avail.contains(frame))}


def apply(*args):
    return fit_window()


def schedule_fit():
    """Re-apply after FreeCAD restores its own geometry and toolbars."""
    for delay in (0, 400, 1500, 4000):
        QtCore.QTimer.singleShot(delay, apply)


def _hook_screen(mw):
    if _HOOKED[0] or mw is None:
        return
    try:
        handle = mw.windowHandle()
    except Exception:
        handle = None
    if handle is None:
        return
    try:
        handle.screenChanged.connect(lambda *a: apply())
        _HOOKED[0] = True
    except Exception:
        pass


def install():
    """Called once from InitGui.py when the addon loads."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        return False
    mw = main_window()
    _hook_screen(mw)
    schedule_fit()
    return True
