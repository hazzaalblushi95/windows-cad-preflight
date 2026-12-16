# SPDX-License-Identifier: GPL-3.0-or-later
"""Runtime screen fit for the Delta workbench (interface only).

The program reads the work area of the screen it is on when it starts, keeps
the main window inside that area, folds toolbar rows and addon menus that do
not fit into reachable groups, scales toolbar icons and the interface font to
the space that is there, and gives the dock panels a scroll area so a small
screen scrolls instead of clipping.

No geometry, calculation, drawing or export code is touched here.
"""
from PySide import QtCore, QtWidgets

_BASE_POINT = [None]
_HOOKED = [False]
_KEEP = ('الرسم', 'المشروع', 'المواسير', 'الكهرباء')
_FOLDED = []
_CORE_MENU_TITLES = [None]
_HOLDER = [None]

STANDARD_MENU_TITLES = (
    'file', 'edit', 'view', 'tools', 'macro', 'windows', 'help', 'workbench',
    'ملف', 'تحرير', 'عرض', 'أدوات', 'ماكرو', 'نوافذ', 'مساعدة',
    'بيئة العمل', 'البنية', 'تحرير الأدوات',
)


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
    return avail.width() < 1440 or avail.height() < 860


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


def _is_addon_bar(bar):
    title = bar.windowTitle() or ''
    name = bar.objectName() or ''
    if 'Identifiers' in name:
        return False
    if 'Delta' in name:
        return True
    for char in title:
        if '\u0600' <= char <= '\u06ff':
            return True
    return False


def _row_width(mw):
    total = 0
    for bar in mw.findChildren(QtWidgets.QToolBar):
        try:
            if bar.isVisible():
                total += bar.minimumSizeHint().width()
        except RuntimeError:
            pass
    return total


def fit_toolbars(mw=None, avail=None):
    """Fold addon toolbar rows until the row of toolbars fits the work area.

    Every Delta command also sits in its own menu, so folding a toolbar row
    never hides a command; the toolbar context menu brings a row back.
    """
    mw = main_window() if mw is None else mw
    if mw is None:
        return []
    avail = work_area(mw) if avail is None else avail
    budget = int(avail.width() * 0.96)
    for bar in list(_FOLDED):
        try:
            bar.setVisible(True)
        except RuntimeError:
            pass
        _FOLDED.remove(bar)
    total = _row_width(mw)
    if total <= budget:
        return []
    for bar in mw.findChildren(QtWidgets.QToolBar):
        if total <= budget:
            break
        if not _is_addon_bar(bar):
            continue
        if (bar.windowTitle() or '') in _KEEP:
            continue
        try:
            if not bar.isVisible():
                continue
            width = bar.minimumSizeHint().width()
            bar.setVisible(False)
            _FOLDED.append(bar)
            total -= width
        except RuntimeError:
            pass
    return [b.windowTitle() for b in _FOLDED]


def _plain(title):
    return (title or '').replace('&', '').strip().lower()


def _is_core_menu_title(title):
    plain = _plain(title)
    if plain in STANDARD_MENU_TITLES:
        return True
    return plain in (_CORE_MENU_TITLES[0] or set())


def snapshot_menus(mw=None):
    """Remember the menu titles that belong to FreeCAD itself."""
    mw = main_window() if mw is None else mw
    if mw is None or mw.menuBar() is None:
        return 0
    titles = set()
    for action in mw.menuBar().actions():
        if action.menu() is not None:
            titles.add(_plain(action.text()))
    _CORE_MENU_TITLES[0] = titles
    return len(titles)


def fit_menus(mw=None, avail=None):
    """When the menu bar is wider than the window, group the addon menus.

    Each addon menu keeps its name and its commands; they move one level down
    into a single group so no menu title is cut off at the edge. FreeCAD's own
    menus stay where they are.
    """
    mw = main_window() if mw is None else mw
    if mw is None or mw.menuBar() is None or _CORE_MENU_TITLES[0] is None:
        return []
    avail = work_area(mw) if avail is None else avail
    bar = mw.menuBar()
    holder = _HOLDER[0]
    if holder is not None:
        try:
            holder.title()
        except RuntimeError:
            holder = None
            _HOLDER[0] = None
    addon = [a for a in bar.actions()
             if a.menu() is not None and a.menu() is not holder and not _is_core_menu_title(a.text())]
    if holder is None and bar.sizeHint().width() <= max(360, int(avail.width() * 0.72)):
        return []
    if holder is None:
        if len(addon) < 2:
            return []
        holder = QtWidgets.QMenu('قوائم البرنامج', bar)
        _HOLDER[0] = holder
        bar.insertMenu(addon[0], holder)
    for action in addon:
        menu = action.menu()
        if menu is not None:
            holder.addMenu(menu)
    for action in list(bar.actions()):
        menu = action.menu()
        if menu is None or menu is holder:
            continue
        if not _is_core_menu_title(action.text()):
            bar.removeAction(action)
    return [a.text() for a in holder.actions() if a.menu() is not None]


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
        factor = 1.0 if avail.width() >= 1600 and avail.height() >= 900 else (0.9 if not is_tiny(avail) else 0.8)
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
    frame = mw.frameGeometry()
    return {'available': [aw, ah],
            'window': [frame.x(), frame.y(), frame.width(), frame.height()],
            'inside': bool(avail.contains(frame))}


def apply(*args):
    mw = main_window()
    if mw is None:
        return None
    avail = work_area(mw)
    fit_toolbars(mw, avail)
    fit_menus(mw, avail)
    scale_ui(mw, avail)
    return fit_window(mw)


def schedule_fit():
    """Re-apply after FreeCAD restores its own geometry, toolbars and menus."""
    for delay in (0, 400, 1500, 4000, 8000):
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
    snapshot_menus(mw)
    _hook_screen(mw)
    schedule_fit()
    return True
