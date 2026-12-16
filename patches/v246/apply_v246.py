# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply the v246 screen-fit patch set to a Delta addon tree (interface only).

Usage:  python apply_v246.py <addon-root> [patch-dir]

<addon-root> holds InitGui.py and the DeltaEngineering package. For the
installed app that is <app>/Mod/DeltaEngineering; for the build it is
C:/delta/DeltaEngineering/package/Mod/DeltaEngineering.

The script copies ui_fit.py in, hooks it from InitGui.py and rewrites the few
interface lines that used fixed pixel sizes. It is idempotent and raises when
an anchor it needs is missing, so a silent no-op cannot pass as a patch.
"""
import os
import shutil
import sys

TOOLBARS_OLD = """        self.appendToolbar('\u0627\u0644\u0631\u0633\u0645',['Delta_DraftingEditor','Delta_MeasureSelection'])
        self.appendToolbar('\u0627\u0644\u0645\u0634\u0631\u0648\u0639',['Delta_NewProject','Delta_ProjectCheck','Delta_Demo','Delta_UpdatePiping','Delta_Sheets'])
        self.appendToolbar('\u0627\u0644\u0645\u0648\u0627\u0633\u064a\u0631',['Delta_Pipe','Delta_Elbow','Delta_RouteFromPath','Delta_Quantities'])
        self.appendToolbar('\u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621',['Delta_ElectricalEditor','Delta_Device','Delta_Connect','Delta_Netlist'])
        self.appendToolbar('\u0627\u0644\u0645\u064a\u0643\u0627\u0646\u064a\u0643\u0627',['Delta_Assembly'])
        self.appendMenu('\u062f\u0644\u062a\u0627',commands)"""

TOOLBARS_NEW = """        self.appendToolbar('\u062f\u0644\u062a\u0627',['Delta_NewProject','Delta_DraftingEditor','Delta_Pipe','Delta_Elbow','Delta_ElectricalEditor','Delta_MeasureSelection','Delta_ProjectCheck','Delta_Demo'])
        self.appendToolbar('\u062f\u0644\u062a\u0627 2',['Delta_RouteFromPath','Delta_Quantities','Delta_UpdatePiping','Delta_Sheets','Delta_Device','Delta_Connect','Delta_Netlist','Delta_Assembly'])
        self.appendMenu('\u062f\u0644\u062a\u0627',commands)
        ui_fit.schedule_fit()"""

DOCK_PANEL_OLD = "area=QtWidgets.QWidget();self.setWidget(area)"
DOCK_PANEL_NEW = "area=QtWidgets.QWidget();self.setWidget(ui_fit.scroll(area))"
DOCK_DRAFT_OLD = "tabs=QtWidgets.QTabWidget();outer.addWidget(tabs)"
DOCK_DRAFT_NEW = "tabs=QtWidgets.QTabWidget();outer.addWidget(ui_fit.scroll(tabs))"
MINMAX_OLD = "self.setMinimumWidth(350);self.setMaximumWidth(440)"
MINMAX_NEW = "ui_fit.fit_dock(self)"
PANEL_TAIL_OLD = """    panel=ElectricalPanel()
    Gui.getMainWindow().addDockWidget(QtCore.Qt.RightDockWidgetArea,panel)
    panel.show()
    return panel"""
PANEL_TAIL_NEW = """    panel=ElectricalPanel()
    Gui.getMainWindow().addDockWidget(QtCore.Qt.RightDockWidgetArea,panel)
    panel.show()
    ui_fit.stack_dock(panel)
    return panel"""
DRAFT_TAIL_OLD = "panel=DraftingPanel();Gui.getMainWindow().addDockWidget(QtCore.Qt.RightDockWidgetArea,panel);panel.show();Gui.getMainWindow().resizeDocks([panel],[400],QtCore.Qt.Horizontal);return panel"
DRAFT_TAIL_NEW = "panel=DraftingPanel();Gui.getMainWindow().addDockWidget(QtCore.Qt.RightDockWidgetArea,panel);panel.show();ui_fit.stack_dock(panel);Gui.getMainWindow().resizeDocks([panel],[ui_fit.dock_width()],QtCore.Qt.Horizontal);return panel"

IMPORT_NEW = "from . import ui_fit\n"
IMPORT_GUI = "from PySide import QtCore, QtWidgets\n"
IMPORT_DOCK = "from PySide import QtCore,QtWidgets\n"

PLAN = {
    'gui.py': [
        (IMPORT_GUI, IMPORT_GUI + IMPORT_NEW),
        (TOOLBARS_OLD, TOOLBARS_NEW),
        ('dialog.resize(940,500)', 'ui_fit.fit_dialog(dialog,940,500)'),
        ('dialog.resize(760,min(700,150+len(values)*30))', 'ui_fit.fit_dialog(dialog,760,min(700,150+len(values)*30))'),
    ],
    'panel.py': [
        (IMPORT_DOCK, IMPORT_DOCK + IMPORT_NEW),
        (DOCK_PANEL_OLD, DOCK_PANEL_NEW),
        (MINMAX_OLD, MINMAX_NEW),
        ('dialog.resize(740,460)', 'ui_fit.fit_dialog(dialog,740,460)'),
        (PANEL_TAIL_OLD, PANEL_TAIL_NEW),
    ],
    'drafting_panel.py': [
        (IMPORT_DOCK, IMPORT_DOCK + IMPORT_NEW),
        (DOCK_DRAFT_OLD, DOCK_DRAFT_NEW),
        (MINMAX_OLD, MINMAX_NEW),
        (DRAFT_TAIL_OLD, DRAFT_TAIL_NEW),
    ],
}


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def apply_one(name, text, old, new):
    if new in text:
        return text, False
    if old in text:
        return text.replace(old, new, 1), True
    raise SystemExit('anchor missing in %s: %r' % (name, old[:60]))


def main(argv):
    if len(argv) < 2:
        raise SystemExit('usage: apply_v246.py <addon-root> [patch-dir]')
    root = os.path.abspath(argv[1])
    here = os.path.abspath(argv[2]) if len(argv) > 2 else os.path.dirname(os.path.abspath(__file__))
    package = os.path.join(root, 'DeltaEngineering')
    if not os.path.isdir(package):
        raise SystemExit('not an addon root (no DeltaEngineering package): %s' % root)
    shutil.copyfile(os.path.join(here, 'ui_fit.py'), os.path.join(package, 'ui_fit.py'))
    print('copied ui_fit.py -> %s' % os.path.join(package, 'ui_fit.py'))
    for name, pairs in sorted(PLAN.items()):
        path = os.path.join(package, name)
        text = read(path)
        changed = 0
        for old, new in pairs:
            text, did = apply_one(name, text, old, new)
            changed += 1 if did else 0
        write(path, text)
        print('patched %s (%d of %d anchors)' % (name, changed, len(pairs)))
    initgui = os.path.join(root, 'InitGui.py')
    text = read(initgui)
    hook = read(os.path.join(here, 'initgui_append_uifit.txt'))
    if 'ui_fit.install()' in text:
        print('InitGui.py already hooked')
    else:
        if not text.endswith('\n'):
            text += '\n'
        write(initgui, text + hook)
        print('hooked InitGui.py')
    print('v246 screen-fit patch applied to %s' % root)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
