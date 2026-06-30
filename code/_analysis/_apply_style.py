"""
Patch all analysis notebooks to use _plot_style:
  - Prepend 'import _plot_style; _plot_style.setup()' to the first imports cell.
  - Normalise dpi in every plt.savefig call to dpi=300.
  - Update figsize for the key presentation figures.
Run once from code/_analysis/:  python _apply_style.py
"""
import json, re, copy
from pathlib import Path

HERE = Path(__file__).parent

# ── figsize replacements ──────────────────────────────────────────────────────
# Key: substring that uniquely identifies the savefig line in the cell.
# Value: (new_w, new_h)  — only cells that contain the key savefig filename are patched.
FIGSIZES = {
    # CBI
    'cbi_transverse_profile':         (6.5, 4.0),
    'cbi_transverse_vs_longitudinal': (10.0, 4.0),
    'cbi_baselines_comparison':       (6.5, 4.0),
    'cbi_filling_constraint':         (6.5, 4.0),
    'cbi_combined_constraints':       (10.0, 4.5),
    # Filling (spectrum_trains height stays dynamic; others fixed)
    'filling_uniform':                (9.0,  4.0),
    'filling_spectrum_uniform':       (7.0,  4.0),
    'filling_accumulation':           (10.0, 4.5),
    'filling_cycle_overview':         (7.0,  5.5),
    'filling_patterns':               (10.0, 8.0),
    'filling_timeview':               (7.0,  7.0),
    'filling_cbi_spectrum':           (10.0, 7.0),
    'filling_impedance':              (10.0, 4.5),
    'filling_cbi_growth':             (10.0, 4.5),
    'filling_cbi_threshold':          (6.5,  4.0),
    'filling_nbxnp_tradeoff':         (10.0, 4.5),
    'filling_ecloud_patterns':        (10.0, 10.0),
    'filling_ecloud_fraction':        (6.5,  4.0),
    'filling_hom_coupling':           (7.0,  4.0),
    # Interplay
    'interplay_emittance':            (10.0, 6.5),
    'interplay_centroid':             (10.0, 3.8),
    'interplay_tunes':                (10.0, 4.0),
    'interplay_final':                (10.0, 3.8),
    'interplay_map_emittance':        (10.0, 6.5),
    # Space charge
    'sc_tune_footprint':              (5.5,  5.0),
    'sc_per_particle_tunes':          (10.0, 4.0),
    'sc_emittance':                   (10.0, 3.8),
    # Ramp
    'ramp_emittance':                 (7.0,  4.5),
    'ramp_cycle':                     (7.0,  3.5),
    'ramp_longitudinal':              (7.0,  4.0),
    'ramp_emittance_norm':            (7.0,  4.0),
}

IMPORT_LINE = 'import _plot_style; _plot_style.setup()\n'


def _normalize_source(src) -> list:
    """Ensure source is a proper list of lines (handles str and char-list cases)."""
    if isinstance(src, str):
        return [line + '\n' for line in src.splitlines()]
    joined = ''.join(src)
    # If items are single characters (corrupted by prior bad iteration), rebuild
    if src and len(src) > 1 and all(len(s) <= 2 for s in src[:20]):
        return [line + '\n' for line in joined.splitlines()]
    return src


def _patch_cell_source(src_lines, savefig_key: str) -> list:
    """Update figsize and savefig dpi in a cell's source lines."""
    src_lines = _normalize_source(src_lines)
    w, h = FIGSIZES[savefig_key]
    out = []
    for line in src_lines:
        # Replace figsize=(...) — handles both tuple and keyword forms
        line = re.sub(
            r'figsize\s*=\s*\([^)]*\)',
            f'figsize=({w}, {h})',
            line
        )
        # Normalise savefig dpi: replace any dpi=NNN or add it
        if 'savefig' in line:
            if re.search(r'dpi\s*=', line):
                line = re.sub(r'dpi\s*=\s*\d+', 'dpi=300', line)
            else:
                line = line.rstrip()
                # inject before closing paren if present
                if line.endswith(')'):
                    line = line[:-1] + ', dpi=300)'
                line += '\n'
        out.append(line)
    return out


def _add_style_import(cell_source) -> list:
    """Prepend the style import to a cell's source if not already present."""
    if isinstance(cell_source, str):
        cell_source = [line + '\n' for line in cell_source.splitlines()]
    full = ''.join(cell_source)
    if '_plot_style' in full:
        return cell_source
    return [IMPORT_LINE] + cell_source


def patch_notebook(path: Path):
    nb = json.loads(path.read_text())
    cells = nb['cells']

    # ── 1. Inject import into the first code cell that has imports ────────────
    for cell in cells:
        if cell['cell_type'] != 'code':
            continue
        src = ''.join(cell['source'])
        if 'import matplotlib' in src or 'import numpy' in src or 'import pandas' in src:
            cell['source'] = _add_style_import(cell['source'])
            break

    # ── 2. Patch figsize + savefig dpi in each relevant cell ─────────────────
    for cell in cells:
        if cell['cell_type'] != 'code':
            continue
        src = ''.join(cell['source'])
        if 'savefig' not in src:
            continue
        # Find which key (savefig filename) this cell belongs to
        matched_key = None
        for key in FIGSIZES:
            if key in src:
                matched_key = key
                break
        if matched_key is None:
            # Just fix dpi in any savefig line
            cell['source'] = [
                re.sub(r'dpi\s*=\s*\d+', 'dpi=300', line)
                if 'savefig' in line else line
                for line in _normalize_source(cell['source'])
            ]
            continue
        cell['source'] = _patch_cell_source(cell['source'], matched_key)

    # ── 3. Write back (clear outputs to avoid stale previews) ────────────────
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False))
    print(f'  Patched: {path.name}')


if __name__ == '__main__':
    notebooks = sorted(HERE.glob('analysis_*.ipynb'))
    # Skip executed copies — patch the source notebooks only
    notebooks = [p for p in notebooks if '_executed' not in p.name]
    print(f'Patching {len(notebooks)} notebooks ...')
    for nb_path in notebooks:
        patch_notebook(nb_path)
    print('Done.')
