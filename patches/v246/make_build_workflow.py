# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the v246 build workflow from the v245 one.

The v245 workflow is the proven chain: it unzips the v58 source, applies the
v12/v16/v17 patch chains and the v240 pump catalogue set, stages FreeCAD
1.1.4, builds the Inno Setup installer, gates it, publishes a prerelease and
uploads to the file host. This script copies that chain and changes only what
the v246 screen-fit build needs: the release tag, the asset name, the release
wording, one patch step, one screen-fit probe step and one evidence step.
Nothing in the engineering chain is touched.

Usage: python make_build_workflow.py <repo-root>
"""
import io
import os
import sys

SOURCE = '.github/workflows/gate-pumpcat-v245.yml'
TARGET = '.github/workflows/gate-uifit-v246.yml'

PATCH_STEP = """      - name: Apply the v246 screen-fit patch set (interface only, no engineering change)
        shell: bash
        run: |
          M=C:/delta/DeltaEngineering/package/Mod/DeltaEngineering
          python patches/v246/apply_v246.py $M patches/v246
          python -m py_compile $M/DeltaEngineering/ui_fit.py $M/DeltaEngineering/gui.py $M/DeltaEngineering/panel.py $M/DeltaEngineering/drafting_panel.py && echo 'screen fit modules compile ok'
          grep -n 'ui_fit' $M/InitGui.py
          ls -l $M/DeltaEngineering/ui_fit.py
"""

PROBE_STEP = """      - name: Screen fit probe v246 (installed app, five resolutions, real screenshots)
        shell: pwsh
        run: |
          pwsh -NoProfile -File patches/v246/probe_ui.ps1 -Prefix build
"""

EVIDENCE_STEP = """      - name: Store screen fit evidence
        if: always()
        shell: bash
        run: |
          mkdir -p dist/v246/ui-probe
          cp /c/seed/ui-build-* dist/v246/ui-probe/ 2>/dev/null || true
          cp /c/seed/screen-build-* dist/v246/ui-probe/ 2>/dev/null || true
          cp /c/seed/probe-build.txt dist/v246/ui-probe/ 2>/dev/null || true
          ls -l dist/v246/ui-probe | head -40
"""

TITLE_OLD = "'name': 'Delta Engineering v21 offline installer (unsigned, experimental, unverified, pump catalogue with published Wilo curves; AppVersion 21)',"
TITLE_NEW = "'name': 'Delta Engineering v21 offline installer (unsigned, experimental, unverified, screen fit for any display size; AppVersion 21)',"

BODY_OLD = "'body': 'Private. Built from the repo revision in dist/v245/pumpcat/source-revision.txt. Not certified; item acceptance still open. The pump catalogue carries only curves published in a licence-permitted source, with provenance in pump_catalogue_manifest.json; pumps with no published curve ship without one.',"
BODY_NEW = "'body': 'Private. Built from the repo revision in dist/v246/pumpcat/source-revision.txt. Not certified; item acceptance still open. This build changes the interface only: at startup the window reads the work area of the screen it is on and fits inside it, the dock panels scroll instead of clipping, toolbar icons and the interface font follow the available space, and the smallest supported screen is 1024x768. The pump catalogue and every calculation are unchanged from r74. Screen fit evidence is in dist/v246/ui-probe/.',"

ANCHOR_PATCH = '      - name: Import check of patched package with plain python syntax compile'
ANCHOR_PROBE = '      - name: Pump catalogue gate v246 (installed app, headless FreeCAD)'
ANCHOR_EVIDENCE = '      - name: Store pump catalogue evidence and commit'


def once(text, old, new, label):
    if old not in text:
        raise SystemExit('anchor missing (%s): %r' % (label, old[:70]))
    if text.count(old) != 1:
        raise SystemExit('anchor not unique (%s): %d hits' % (label, text.count(old)))
    return text.replace(old, new, 1)


def main(root):
    path = os.path.join(root, SOURCE)
    with io.open(path, encoding='utf-8') as handle:
        text = handle.read()
    text = once(text, 'name: Gate pump catalogue v245 (installed app, place a pump, save and reopen, DXF export, selection)',
                'name: Build v246 screen fit (same engineering chain as v245, interface fit to the real screen)', 'name')
    text = once(text, TITLE_OLD, TITLE_NEW, 'release title')
    text = once(text, BODY_OLD, BODY_NEW, 'release body')
    text = text.replace('pumpcat245', 'pumpcat246')
    text = text.replace('v245', 'v246')
    text = text.replace('-pump-catalogue', '-screen-fit')
    text = text.replace('r74', 'r75')
    text = once(text, ANCHOR_PATCH, PATCH_STEP + ANCHOR_PATCH, 'patch step')
    text = once(text, ANCHOR_PROBE, PROBE_STEP + ANCHOR_PROBE, 'probe step')
    text = once(text, ANCHOR_EVIDENCE, EVIDENCE_STEP + ANCHOR_EVIDENCE, 'evidence step')
    out = os.path.join(root, TARGET)
    with io.open(out, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    print('wrote %s (%d bytes)' % (out, len(text.encode('utf-8'))))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))
