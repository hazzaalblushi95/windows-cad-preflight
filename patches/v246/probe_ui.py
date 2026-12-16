# SPDX-License-Identifier: GPL-3.0-or-later
"""Screen-fit probe for the installed Delta app (runs inside FreeCAD's GUI).

Reads the real work area, the main window frame, its minimum size, every
visible toolbar and every visible dock, saves one screenshot per stage and
writes a JSON record. Exit code 0 when nothing is clipped, 2 when something is.

Environment: PROBE_TAG (file name tag), PROBE_OUT (output directory).
"""
import json
import os
import traceback

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets

TAG = os.environ.get('PROBE_TAG', 'run')
OUT = os.environ.get('PROBE_OUT', r'C:\seed')
result = {'tag': TAG, 'stages': [], 'shots': [], 'warnings': []}


def _screen():
    mw = FreeCADGui.getMainWindow()
    app = QtWidgets.QApplication.instance()
    try:
        scr = mw.screen()
    except Exception:
        scr = None
    if scr is None:
        scr = app.primaryScreen()
    return mw, scr


def measure(stage):
    mw, scr = _screen()
    avail = scr.availableGeometry()
    full = scr.geometry()
    frame = mw.frameGeometry()
    hint = mw.minimumSizeHint()
    bar = mw.menuBar()
    record = {'stage': stage,
              'screen': [full.width(), full.height()],
              'work_area': [avail.width(), avail.height()],
              'window': [frame.x(), frame.y(), frame.width(), frame.height()],
              'client': [mw.width(), mw.height()],
              'window_inside_work_area': bool(avail.contains(frame)),
              'minimum_hint': [hint.width(), hint.height()],
              'minimum_size': [mw.minimumSize().width(), mw.minimumSize().height()],
              'maximized': bool(mw.isMaximized()),
              'font_point_size': float(QtWidgets.QApplication.instance().font().pointSizeF()),
              'menu_bar_width': bar.sizeHint().width() if bar is not None else 0,
              'toolbars': [], 'docks': [], 'problems': []}
    if not record['window_inside_work_area']:
        record['problems'].append('window %dx%d at %d,%d does not fit the work area %dx%d' % (
            frame.width(), frame.height(), frame.x(), frame.y(), avail.width(), avail.height()))
    if hint.width() > avail.width() or hint.height() > avail.height():
        record['problems'].append('window cannot shrink into the work area: needs %dx%d, work area %dx%d' % (
            hint.width(), hint.height(), avail.width(), avail.height()))
    if bar is not None and bar.sizeHint().width() > mw.width() + 1:
        record['problems'].append('menu bar needs %d px, window is %d px' % (bar.sizeHint().width(), mw.width()))
    for bar_widget in mw.findChildren(QtWidgets.QToolBar):
        if not bar_widget.isVisible():
            continue
        bar_hint = bar_widget.minimumSizeHint()
        item = {'name': bar_widget.objectName(),
                'size': [bar_widget.width(), bar_widget.height()],
                'minimum': [bar_hint.width(), bar_hint.height()],
                'icon': bar_widget.iconSize().width(),
                'actions': len(bar_widget.actions())}
        if bar_hint.width() > bar_widget.width() + 1:
            item['overflow'] = True
            result['warnings'].append('%s: toolbar %s needs %d px, has %d px' % (
                stage, bar_widget.objectName(), bar_hint.width(), bar_widget.width()))
        record['toolbars'].append(item)
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if not dock.isVisible():
            continue
        dock_hint = dock.minimumSizeHint()
        item = {'name': dock.objectName(),
                'geometry': [dock.x(), dock.y(), dock.width(), dock.height()],
                'minimum': [dock_hint.width(), dock_hint.height()],
                'floating': bool(dock.isFloating())}
        if dock_hint.width() > dock.width() + 1 or dock_hint.height() > dock.height() + 1:
            item['clipped'] = True
            record['problems'].append('panel %s clips its content: needs %dx%d, has %dx%d' % (
                dock.objectName(), dock_hint.width(), dock_hint.height(), dock.width(), dock.height()))
        record['docks'].append(item)
    if stage in ('startup', 'electrical'):
        shot = os.path.join(OUT, 'ui-%s-%s.jpg' % (TAG, stage))
        try:
            mw.grab().save(shot, 'JPEG', 85)
            result['shots'].append(shot)
        except Exception as exc:
            record['problems'].append('screenshot failed: %s' % exc)
    result['stages'].append(record)
    return record


def step_startup():
    measure('startup')


def step_workbench():
    FreeCADGui.activateWorkbench('DeltaWorkbench')


def step_measure_workbench():
    measure('workbench')


def step_open_document():
    if FreeCAD.ActiveDocument is None:
        FreeCAD.newDocument('ScreenFitProbe')


def step_drafting():
    FreeCADGui.runCommand('Delta_DraftingEditor')


def step_measure_drafting():
    measure('drafting')


def step_electrical():
    FreeCADGui.runCommand('Delta_ElectricalEditor')


def step_measure_electrical():
    measure('electrical')


def finish():
    bad = [s['stage'] for s in result['stages'] if s['problems']]
    result['verdict'] = {'stages': len(result['stages']), 'bad_stages': bad, 'ok': not bad,
                         'warnings': len(result['warnings'])}
    path = os.path.join(OUT, 'ui-%s.json' % TAG)
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)
    os._exit(0 if not bad else 2)


def guarded(function):
    def run():
        try:
            function()
        except Exception:
            result['error'] = traceback.format_exc()
            result.setdefault('stages', []).append({'stage': 'error', 'problems': [result['error']]})
            finish()
    return run


for delay, function in ((5000, step_startup),
                        (5500, step_workbench),
                        (11000, step_measure_workbench),
                        (11500, step_open_document),
                        (12000, step_drafting),
                        (17500, step_measure_drafting),
                        (18000, step_electrical),
                        (23500, step_measure_electrical),
                        (24500, finish)):
    QtCore.QTimer.singleShot(delay, guarded(function))
