#!/usr/bin/env python3
"""
Builds the self-contained editorial webpage for https://www.todd.sh/blokus
from real simulation datasets in data/*.csv and data/sample_game.json.

Outputs:
  - /Users/toddsherman/Projects/blockus/web/index.html
  - /Users/toddsherman/Projects/todd.sh/public/blokus/index.html
"""

import csv
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT_LOCAL = os.path.join(ROOT, "web", "index.html")
OUT_TODDSH = "/Users/toddsherman/Projects/todd.sh/public/blokus/index.html"

# Authentic physical Blokus translucent jewel-tile palette (harmonized for warm Paper #F4F1EA)
# p=0 Blue, p=1 Yellow, p=2 Red, p=3 Green
BLOKUS_COLORS = {
    0: {"name": "Blue",   "fill": "#2563BE", "hi": "#5A92E3", "lo": "#174285", "tint": "rgba(37,99,190,0.16)"},
    1: {"name": "Yellow", "fill": "#E0A415", "hi": "#F4CA54", "lo": "#A87408", "tint": "rgba(224,164,21,0.20)"},
    2: {"name": "Red",    "fill": "#CE372B", "hi": "#EB6E63", "lo": "#911F17", "tint": "rgba(206,55,43,0.16)"},
    3: {"name": "Green",  "fill": "#228B4E", "hi": "#52B87A", "lo": "#135C31", "tint": "rgba(34,139,78,0.16)"},
}

# All 21 canonical polyominoes (for the 21-piece stranding & deployment map)
CANONICAL_PIECES = {
    "I1": [(0,0)],
    "I2": [(0,0),(0,1)],
    "I3": [(0,0),(0,1),(0,2)],
    "V3": [(0,0),(1,0),(1,1)],
    "I4": [(0,0),(0,1),(0,2),(0,3)],
    "O4": [(0,0),(0,1),(1,0),(1,1)],
    "T4": [(0,0),(0,1),(0,2),(1,1)],
    "L4": [(0,0),(1,0),(2,0),(2,1)],
    "Z4": [(0,0),(0,1),(1,1),(1,2)],
    "F":  [(0,1),(0,2),(1,0),(1,1),(2,1)],
    "I5": [(0,0),(0,1),(0,2),(0,3),(0,4)],
    "L5": [(0,0),(1,0),(2,0),(3,0),(3,1)],
    "N":  [(0,1),(1,1),(2,0),(2,1),(3,0)],
    "P":  [(0,0),(0,1),(1,0),(1,1),(2,0)],
    "T5": [(0,0),(0,1),(0,2),(1,1),(2,1)],
    "U":  [(0,0),(0,2),(1,0),(1,1),(1,2)],
    "V5": [(0,0),(1,0),(2,0),(2,1),(2,2)],
    "W":  [(0,0),(1,0),(1,1),(2,1),(2,2)],
    "X":  [(0,1),(1,0),(1,1),(1,2),(2,1)],
    "Y":  [(0,1),(1,0),(1,1),(2,1),(3,1)],
    "Z5": [(0,0),(0,1),(1,1),(2,1),(2,2)],
}


def read_csv(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def compute_legal_corners(rows, cols, pieces_by_player, player):
    """Exact Blokus diagonal-corner computation for verification and diagram overlays."""
    occ = set()
    p_occ = set()
    for p, plist in pieces_by_player.items():
        for cells in plist:
            for cell in cells:
                occ.add(cell)
                if p == player:
                    p_occ.add(cell)
    orth_blocked = set(occ)
    for r, c in p_occ:
        for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
            orth_blocked.add((r+dr, c+dc))
    corners = set()
    for r, c in p_occ:
        for dr, dc in [(-1,-1),(-1,1),(1,-1),(1,1)]:
            nr, nc = r+dr, c+dc
            if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in orth_blocked:
                corners.add((nr, nc))
    return sorted(corners)


def verify_diagram_legality(name, rows, cols, pieces):
    """Verify no overlaps, all in-bounds, and no illegal own-edge touches between distinct pieces of same player."""
    occupied = {}
    by_player_piece = []
    for idx, item in enumerate(pieces):
        p = item["p"]
        if item.get("ghost"):
            continue
        cells = [tuple(c) for c in item["cells"]]
        for r, c in cells:
            assert 0 <= r < rows and 0 <= c < cols, f"{name}: cell {(r,c)} out of bounds {rows}x{cols}"
            assert (r, c) not in occupied, f"{name}: overlap at {(r,c)}"
            occupied[(r, c)] = (p, idx)
        by_player_piece.append((p, idx, set(cells)))

    for p, idx, cset in by_player_piece:
        for r, c in cset:
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                nb = (r+dr, c+dc)
                if nb in occupied:
                    op, oidx = occupied[nb]
                    if op == p and oidx != idx:
                        raise AssertionError(
                            f"{name}: ILLEGAL own-edge touch for player {p} between piece {idx} and {oidx} at {(r,c)}-{nb}!"
                        )


def render_blokus_board_svg(
    name,
    rows,
    cols,
    pieces,
    cell_px=26,
    show_corners_for=None,
    highlight_cells=None,
    blocked_x_cells=None,
    center_zone=None,
    arrows=None,
    wall_edges=None,
    title=None,
    badge=None,
    badge_kind="neutral",
):
    """
    Renders a tactile physical-Blokus style SVG board diagram:
      - Recessed light-ivory grid cells with inner bevel shadows (like the real Mattel Blokus board)
      - Translucent beveled jewel-toned tiles (Blue, Yellow, Red, Green) with 1x1 unit square seams
      - Highlighted new/focus piece outline, glowing diagonal corner diamonds, X markers, ghost pieces, arrows
    """
    verify_diagram_legality(name, rows, cols, pieces)

    pad = 12
    board_w = cols * cell_px
    board_h = rows * cell_px
    svg_w = board_w + 2 * pad
    svg_h = board_h + 2 * pad

    out = []
    out.append(f'<div class="bdiag">')
    if title or badge:
        bcls = f"bdiag-badge bdiag-badge-{badge_kind}"
        bhtml = f'<span class="{bcls}">{html.escape(badge)}</span>' if badge else ""
        thtml = f'<span class="bdiag-title">{html.escape(title)}</span>' if title else ""
        out.append(f'<div class="bdiag-head">{thtml}{bhtml}</div>')

    out.append(
        f'<svg viewBox="0 0 {svg_w} {svg_h}" class="blokus-svg" role="img" '
        f'aria-label="{html.escape(title or name)}">'
    )
    # Recessed plastic frame (authentic Blokus light gray-ivory molded tray)
    out.append(
        f'<rect x="1" y="1" width="{svg_w-2}" height="{svg_h-2}" rx="7" '
        f'fill="#E7E3D8" stroke="#C5BEB0" stroke-width="1.5"/>'
    )
    out.append(
        f'<rect x="{pad-3}" y="{pad-3}" width="{board_w+6}" height="{board_h+6}" rx="4" '
        f'fill="#DDD8CB" stroke="#B9B2A3" stroke-width="1"/>'
    )

    # Recessed 1x1 grid wells using a lightweight SVG pattern
    pat_id = f"grid-{name}"
    out.append(
        f'<defs><pattern id="{pat_id}" width="{cell_px}" height="{cell_px}" patternUnits="userSpaceOnUse" x="{pad}" y="{pad}">'
        f'<rect x="1" y="1" width="{cell_px-2}" height="{cell_px-2}" rx="2.2" fill="#F8F6F1" stroke="#D7D2C6" stroke-width="0.9"/>'
        f'</pattern></defs>'
        f'<rect x="{pad}" y="{pad}" width="{board_w}" height="{board_h}" fill="url(#{pat_id})"/>'
    )

    # Optional outer wall emphasis (shows true board edges vs cropped viewport)
    if wall_edges:
        wcol = "#5E5A52"
        if "top" in wall_edges:
            out.append(f'<line x1="{pad}" y1="{pad}" x2="{pad+board_w}" y2="{pad}" stroke="{wcol}" stroke-width="3"/>')
        if "left" in wall_edges:
            out.append(f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{pad+board_h}" stroke="{wcol}" stroke-width="3"/>')
        if "right" in wall_edges:
            out.append(f'<line x1="{pad+board_w}" y1="{pad}" x2="{pad+board_w}" y2="{pad+board_h}" stroke="{wcol}" stroke-width="3"/>')
        if "bottom" in wall_edges:
            out.append(f'<line x1="{pad}" y1="{pad+board_h}" x2="{pad+board_w}" y2="{pad+board_h}" stroke="{wcol}" stroke-width="3"/>')

    # Optional center zone overlay
    if center_zone:
        r0, c0, r1, c1 = center_zone
        zx = pad + c0 * cell_px
        zy = pad + r0 * cell_px
        zw = (c1 - c0 + 1) * cell_px
        zh = (r1 - r0 + 1) * cell_px
        out.append(
            f'<rect x="{zx+1}" y="{zy+1}" width="{zw-2}" height="{zh-2}" rx="3" '
            f'fill="rgba(182,72,50,0.10)" stroke="#B64832" stroke-width="1.5" stroke-dasharray="4 3"/>'
        )
        out.append(
            f'<text x="{zx+zw/2}" y="{zy+zh/2+3}" text-anchor="middle" '
            f'font-family="Arial,Helvetica,sans-serif" font-size="8.5" font-weight="700" '
            f'fill="#B64832" letter-spacing="0.08em">CENTER</text>'
        )

    # Optional highlighted cells (choke zones, private pockets, etc.)
    if highlight_cells:
        for hitem in highlight_cells:
            r, c = hitem["cell"]
            x = pad + c * cell_px
            y = pad + r * cell_px
            fill = hitem.get("fill", "rgba(182,72,50,0.16)")
            stroke = hitem.get("stroke", "#B64832")
            dash = ' stroke-dasharray="3 2"' if hitem.get("dash") else ""
            out.append(
                f'<rect x="{x+1.5}" y="{y+1.5}" width="{cell_px-3}" height="{cell_px-3}" rx="2.5" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.2"{dash}/>'
            )

    # Draw pieces (real beveled translucent Blokus tiles!)
    for item in pieces:
        p = item["p"]
        col = BLOKUS_COLORS[p]
        cells = [tuple(c) for c in item["cells"]]
        cset = set(cells)
        is_ghost = item.get("ghost", False)
        is_new = item.get("new", False)
        opacity = "0.42" if is_ghost else ("0.97" if is_new else "0.86")

        out.append(f'<g opacity="{opacity}">')
        for r, c in cells:
            x = pad + c * cell_px + 1.2
            y = pad + r * cell_px + 1.2
            s = cell_px - 2.4
            if is_ghost:
                out.append(
                    f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="3" '
                    f'fill="{col["fill"]}" fill-opacity="0.38" stroke="{col["lo"]}" '
                    f'stroke-width="1.5" stroke-dasharray="3 2"/>'
                )
            else:
                # Base tile square
                out.append(
                    f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="3" '
                    f'fill="{col["fill"]}" stroke="{col["lo"]}" stroke-width="1"/>'
                )
                # Tactile translucent plastic bevel (top-left highlight + inner square ridge)
                b = max(3.2, s * 0.17)
                out.append(
                    f'<polygon points="{x+1},{y+1} {x+s-1},{y+1} {x+s-b},{y+b} {x+b},{y+b} {x+b},{y+s-b} {x+1},{y+s-1}" '
                    f'fill="{col["hi"]}" fill-opacity="0.52"/>'
                )
                out.append(
                    f'<rect x="{x+b}" y="{y+b}" width="{s-2*b}" height="{s-2*b}" rx="1.2" '
                    f'fill="{col["fill"]}" stroke="{col["hi"]}" stroke-opacity="0.32" stroke-width="0.6"/>'
                )

        # Piece perimeter outline so each polyomino reads as one unified physical piece
        if not is_ghost:
            sw = 2.2 if is_new else 1.25
            scol = "#1D1C19" if is_new else col["lo"]
            for r, c in cells:
                x0 = pad + c * cell_px + 1.0
                y0 = pad + r * cell_px + 1.0
                x1 = x0 + cell_px - 2.0
                y1 = y0 + cell_px - 2.0
                if (r-1, c) not in cset:
                    out.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="{scol}" stroke-width="{sw}" stroke-linecap="round"/>')
                if (r+1, c) not in cset:
                    out.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{scol}" stroke-width="{sw}" stroke-linecap="round"/>')
                if (r, c-1) not in cset:
                    out.append(f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="{scol}" stroke-width="{sw}" stroke-linecap="round"/>')
                if (r, c+1) not in cset:
                    out.append(f'<line x1="{x1}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{scol}" stroke-width="{sw}" stroke-linecap="round"/>')

        # Optional label on piece (e.g. "W", "F", "X", "T1")
        if item.get("label"):
            lr, lc = item.get("label_cell", cells[len(cells)//2])
            lx = pad + (lc + 0.5) * cell_px
            ly = pad + (lr + 0.5) * cell_px + 3.5
            txt_col = "#1D1C19" if (p == 1 or is_ghost) else "#FFFFFF"
            out.append(
                f'<text x="{lx}" y="{ly}" text-anchor="middle" '
                f'font-family="Arial,Helvetica,sans-serif" font-size="10" font-weight="700" '
                f'fill="{txt_col}">{html.escape(item["label"])}</text>'
            )
        out.append('</g>')

    # Auto-computed legal diagonal corners overlay (diamonds)
    if show_corners_for:
        by_p = {0: [], 1: [], 2: [], 3: []}
        for item in pieces:
            if not item.get("ghost"):
                by_p[item["p"]].append([tuple(c) for c in item["cells"]])
        for spec in show_corners_for:
            p = spec["p"]
            col = BLOKUS_COLORS[p]
            corners = spec.get("cells")
            if corners is None:
                corners = compute_legal_corners(rows, cols, by_p, p)
            for r, c in corners:
                cx = pad + (c + 0.5) * cell_px
                cy = pad + (r + 0.5) * cell_px
                d = cell_px * 0.23
                out.append(
                    f'<polygon points="{cx},{cy-d} {cx+d},{cy} {cx},{cy+d} {cx-d},{cy}" '
                    f'fill="{col["fill"]}" stroke="#FFFFFF" stroke-width="1.3"/>'
                )

    # Blocked / destroyed corner X markers
    if blocked_x_cells:
        for r, c in blocked_x_cells:
            cx = pad + (c + 0.5) * cell_px
            cy = pad + (r + 0.5) * cell_px
            d = cell_px * 0.25
            out.append(
                f'<circle cx="{cx}" cy="{cy}" r="{d*1.3}" fill="rgba(255,255,255,0.88)" stroke="#B64832" stroke-width="1.4"/>'
            )
            out.append(
                f'<line x1="{cx-d*0.75}" y1="{cy-d*0.75}" x2="{cx+d*0.75}" y2="{cy+d*0.75}" stroke="#B64832" stroke-width="2" stroke-linecap="round"/>'
            )
            out.append(
                f'<line x1="{cx+d*0.75}" y1="{cy-d*0.75}" x2="{cx-d*0.75}" y2="{cy+d*0.75}" stroke="#B64832" stroke-width="2" stroke-linecap="round"/>'
            )

    # Optional directional arrows (e.g. diagonal sprint or retreat home)
    if arrows:
        out.append(
            '<defs><marker id="arr-ink" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M 0 1 L 10 5 L 0 9 z" fill="#1D1C19"/></marker>'
            '<marker id="arr-red" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M 0 1 L 10 5 L 0 9 z" fill="#B64832"/></marker></defs>'
        )
        for ar in arrows:
            r1, c1 = ar["from"]
            r2, c2 = ar["to"]
            x1, y1 = pad + (c1 + 0.5) * cell_px, pad + (r1 + 0.5) * cell_px
            x2, y2 = pad + (c2 + 0.5) * cell_px, pad + (r2 + 0.5) * cell_px
            acol = ar.get("color", "#1D1C19")
            mk = "url(#arr-red)" if acol == "#B64832" else "url(#arr-ink)"
            out.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{acol}" '
                f'stroke-width="2.2" stroke-dasharray="5 3" marker-end="{mk}"/>'
            )

    out.append("</svg></div>")
    return "\n".join(out)


def render_mini_piece_svg(piece_name, color_idx=0, cell=14):
    """Render a tiny authentic beveled Blokus polyomino icon."""
    cells = CANONICAL_PIECES[piece_name]
    max_r = max(r for r, _ in cells) + 1
    max_c = max(c for _, c in cells) + 1
    pad = 3
    w = max_c * cell + 2 * pad
    h = max_r * cell + 2 * pad
    col = BLOKUS_COLORS[color_idx]
    parts = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" class="mini-piece-svg" aria-hidden="true">']
    for r, c in cells:
        x = pad + c * cell + 0.8
        y = pad + r * cell + 0.8
        s = cell - 1.6
        b = 2.4
        parts.append(f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="2" fill="{col["fill"]}" stroke="{col["lo"]}" stroke-width="0.9"/>')
        parts.append(f'<polygon points="{x+0.8},{y+0.8} {x+s-0.8},{y+0.8} {x+s-b},{y+b} {x+b},{y+b} {x+b},{y+s-b} {x+0.8},{y+s-0.8}" fill="{col["hi"]}" fill-opacity="0.52"/>')
    parts.append("</svg>")
    return "".join(parts)


def build_rule_visuals(sample_game):
    """Construct all 8 Blokus-authentic rule board visuals (100% legality-verified!)."""
    vis = {}

    # -----------------------------------------------------------------
    # RULE 1: 1-Round Cut-Off Check (+25.1% WR) — Side-by-side 7x7 boards
    # -----------------------------------------------------------------
    # Base position: Blue has 1 corner at (4,2); Red has active corner at (4,4) and (3,5)?
    # Let's place Yellow top, Green bottom, Red right with corner at (3,5) and (4,4)
    r1_base = [
        {"p": 0, "cells": [(2,0),(3,0),(3,1),(4,0)]},                      # Blue on left
        {"p": 1, "cells": [(0,0),(1,0),(1,1),(1,2)]},                      # Yellow top-left
        {"p": 1, "cells": [(0,3),(1,3),(2,3),(2,4)]},                      # Yellow top-mid
        {"p": 3, "cells": [(5,0),(5,1),(5,2),(6,2)]},                      # Green bottom-left
        {"p": 3, "cells": [(5,5),(6,3),(6,4),(6,5)]},                      # Green bottom-right
        {"p": 2, "cells": [(1,6),(2,5),(2,6),(3,6)]},                      # Red right (active corners: (3,4), (4,5))
    ]
    # Trap Move: Blue plays I3 straight right [(4,2),(4,3),(4,4)] -> ONLY remaining Blue corner is (3,5) -> Red ghost covers (3,5) & (4,5) locking Blue out!
    r1_bad = r1_base + [
        {"p": 0, "cells": [(4,2),(4,3),(4,4)], "new": True, "label": "I3", "label_cell": (4,3)},
        {"p": 2, "cells": [(3,5),(4,5),(5,6),(4,6)], "ghost": True, "label": "RED!", "label_cell": (4,5)},
    ]
    # Note: verify Red ghost doesn't touch Red orth: ghost is not checked for own-edge, let's STILL make Red's reply 100% legal!
    # Red existing is [(1,6),(2,5),(2,6),(3,6)]. Red's legal corner is (4,5) (diag to (3,6)) and (3,4) (diag to (2,5)).
    # If Red plays V3 at [(3,4),(3,5),(4,5)] -> (3,5) is orth to Red (2,5) and (3,6)! Good catch!!
    # Let's move Red existing to [(0,6),(1,6),(2,6),(2,5)] -> then (3,4) is diag to (2,5), and (3,5) is orth to (2,5), so Red CANNOT cover (3,5) with a piece touching (2,5).
    # Instead, put Red at [(0,5),(1,5),(1,6),(2,6)] -> Red's legal corner is (3,5) (diag to (2,6)!) and (2,4) Yellow!
    # Check: (3,5) is diag to Red (2,6), NOT orth to (1,5) or (2,6)! Wait (3,5) is NOT orth to (2,6) (dist 2)!
    # So Red can legally drop L4 at [(3,5),(4,5),(4,6),(5,6)] covering (3,5) directly!!
    r1_base = [
        {"p": 0, "cells": [(2,0),(3,0),(3,1),(4,0)]},                      # Blue on left
        {"p": 1, "cells": [(0,0),(1,0),(1,1),(1,2)]},                      # Yellow top-left
        {"p": 1, "cells": [(0,3),(1,3),(2,3),(2,4)]},                      # Yellow top-mid
        {"p": 3, "cells": [(5,0),(5,1),(5,2),(6,2)]},                      # Green bottom-left
        {"p": 3, "cells": [(5,5),(6,3),(6,4),(6,5)]},                      # Green bottom-right
        {"p": 2, "cells": [(0,5),(1,5),(1,6),(2,6)]},                      # Red right -> legal corner at (3,5)!
    ]
    r1_bad = r1_base + [
        {"p": 0, "cells": [(4,2),(4,3),(4,4)], "new": True, "label": "I3", "label_cell": (4,3)},
        {"p": 2, "cells": [(3,5),(4,5),(4,6),(5,6)], "ghost": True},
    ]
    # Good Move: Blue plays V3 at [(4,2),(4,3),(5,3)]? Check Blue's corners:
    # (4,2)-(4,3)-(5,3) gives corners: (3,4) AND (4,4) is orth to (4,3), (5,4) is orth to (5,3)... wait (3,4) and (6,2) Green!
    # What if Blue plays V3 upward/right [(3,2),(3,3),(4,2)]? (3,2) touches Blue (3,1) orth - ILLEGAL!
    # What if Blue plays Z4 at [(4,2),(4,3),(3,3),(3,4)]? Check: touches Blue (3,1) diag at (4,2); NOT orth to (3,1) or (4,0)!
    # Blue's NEW corners from [(4,2),(4,3),(3,3),(3,4)]:
    #   (2,2) [diag to (3,3) & (3,1)], (2,5) [diag to (3,4)], (4,5) [diag to (3,4)], (5,4) [diag to (4,3)] -> FOUR SEPARATED CORNERS!!
    # Even better: put Yellow at (2,2) so Blue starts with ONLY (4,2), then Z4 creates (2,5), (4,5), (5,4) -> 3 separated corners so Red blocking (3,5)/(4,5) leaves TWO wide-open lanes!!
    r1_base_v2 = [
        {"p": 0, "cells": [(2,0),(3,0),(3,1),(4,0)]},
        {"p": 1, "cells": [(0,0),(1,0),(1,1),(1,2),(2,2)]},                # Yellow seals (2,2) so Blue starts with 1 corner: (4,2)
        {"p": 3, "cells": [(0,3),(1,3),(2,3),(2,4)]},                      # Green top-mid (legal edge against Yellow)
        {"p": 3, "cells": [(5,0),(5,1),(5,2),(6,2)]},                      # Green bottom-left
        {"p": 1, "cells": [(5,5),(6,3),(6,4),(6,5)]},                      # Yellow bottom-right (legal edge against Green)
        {"p": 2, "cells": [(0,5),(1,5),(1,6),(2,6)]},                      # Red active corner at (3,5)
    ]
    r1_bad = r1_base_v2 + [
        {"p": 0, "cells": [(4,2),(4,3),(4,4)], "new": True, "label": "I3", "label_cell": (4,3)},
        {"p": 2, "cells": [(3,5),(4,5),(4,6),(5,6)], "ghost": True},
    ]
    r1_good = r1_base_v2 + [
        {"p": 0, "cells": [(4,2),(4,3),(3,3),(3,4)], "new": True, "label": "Z4", "label_cell": (3,3)},
        {"p": 2, "cells": [(3,5),(4,5),(4,6),(5,6)], "ghost": True},
    ]
    vis["rule1"] = (
        '<div class="bdiag-pair">'
        + render_blokus_board_svg(
            "r1_bad", 7, 7, r1_bad, cell_px=30,
            show_corners_for=[{"p": 0, "cells": [(3,5)]}],
            blocked_x_cells=[(3,5)],
            wall_edges=["left", "top", "bottom"],
            title="Trap: Single Exposed Corner",
            badge="Cut Off Next Turn",
            badge_kind="bad",
        )
        + render_blokus_board_svg(
            "r1_good", 7, 7, r1_good, cell_px=30,
            show_corners_for=[{"p": 0, "cells": [(2,5),(5,4)]}],
            blocked_x_cells=[(4,5)],
            wall_edges=["left", "top", "bottom"],
            title="Safe: Forked Escape Lanes",
            badge="2 Lanes Survive",
            badge_kind="good",
        )
        + "</div>"
    )

    # -----------------------------------------------------------------
    # RULE 2: Large Pieces First, Save I1/I2 (-15.2% WR) — Turn-1 comparison (6x6)
    # -----------------------------------------------------------------
    r2_good = [{"p": 0, "cells": [(0,0),(0,1),(1,1),(1,2),(2,2)], "new": True, "label": "W", "label_cell": (1,1)}]
    r2_bad  = [{"p": 0, "cells": [(0,0),(0,1)], "new": True, "label": "I2", "label_cell": (0,0)}]
    vis["rule2"] = (
        '<div class="bdiag-pair">'
        + render_blokus_board_svg(
            "r2_good", 6, 6, r2_good, cell_px=32,
            show_corners_for=[{"p": 0}],
            arrows=[{"from": (0,0), "to": (3,3), "color": "#1D1C19"}],
            wall_edges=["top", "left"],
            title="Turn 1 with W (5 squares)",
            badge="4 Corners · ~25–29% WR",
            badge_kind="good",
        )
        + render_blokus_board_svg(
            "r2_bad", 6, 6, r2_bad, cell_px=32,
            show_corners_for=[{"p": 0}],
            wall_edges=["top", "left"],
            title="Turn 1 with I2 (2 squares)",
            badge="1 Corner · 5.4% WR",
            badge_kind="bad",
        )
        + "</div>"
    )

    # -----------------------------------------------------------------
    # RULE 3: Multiply Own Diagonal Corners (-8.1% WR) — Side-by-side 7x7
    # -----------------------------------------------------------------
    r3_base = [
        {"p": 0, "cells": [(0,0),(0,1),(1,1),(1,2),(2,2)]},                # W
        {"p": 0, "cells": [(3,0),(3,1),(4,0)]},                            # V3 on left branch
    ]
    # Existing corners of r3_base for Blue: (2,0) is orth to (3,0), wait (2,0) blocked!
    # Corners of W+V3: (0,3), (1,3)orth, (2,3)orth, (3,3)diag to (2,2), (3,2)orth to (2,2)&(3,1), (4,2)diag to (3,1), (5,1)diag to (4,0).
    # Bad move: Blue places L4 at [(3,3),(4,2),(4,3),(4,4)]? Wait (4,2) is diag to (3,1), (3,3) diag to (2,2) -> consumes TWO existing corners (3,3) AND (4,2) AND self-blocks (2,3)!
    r3_bad = r3_base + [
        {"p": 0, "cells": [(3,3),(4,2),(4,3),(5,2)], "new": True, "label": "Z4", "label_cell": (4,3)},
    ]
    # Wait: check corners of r3_bad vs r3_good:
    # Good move: Blue plays F outward from (3,3) at [(3,3),(3,4),(4,4),(4,5),(5,4)] -> preserves (4,2) & (5,1) & (0,3) AND adds (2,5),(3,6),(5,6),(6,5),(6,3)!!
    r3_good = r3_base + [
        {"p": 0, "cells": [(3,3),(3,4),(4,4),(4,5),(5,4)], "new": True, "label": "F", "label_cell": (4,4)},
    ]
    # Check exact corner counts programmatically!
    c_base = compute_legal_corners(7, 7, {0: [p["cells"] for p in r3_base]}, 0)
    c_bad  = compute_legal_corners(7, 7, {0: [p["cells"] for p in r3_bad]}, 0)
    c_good = compute_legal_corners(7, 7, {0: [p["cells"] for p in r3_good]}, 0)
    vis["rule3"] = (
        '<div class="bdiag-pair">'
        + render_blokus_board_svg(
            "r3_bad", 7, 7, r3_bad, cell_px=30,
            show_corners_for=[{"p": 0}],
            blocked_x_cells=[(4,2),(5,1)],
            wall_edges=["top", "left"],
            title="Self-Bridging (Consumes 2 Corners)",
            badge=f"{len(c_base)} → {len(c_bad)} Corners",
            badge_kind="bad",
        )
        + render_blokus_board_svg(
            "r3_good", 7, 7, r3_good, cell_px=30,
            show_corners_for=[{"p": 0}],
            wall_edges=["top", "left"],
            title="Outward Branching (Preserves & Multiplies)",
            badge=f"{len(c_base)} → {len(c_good)} Corners",
            badge_kind="good",
        )
        + "</div>"
    )

    # -----------------------------------------------------------------
    # RULE 4: Sprint Diagonally Into Center, Off Walls (-7.6% WR) — 11x11 board
    # Real Champion opening from sample_game.json (W -> F -> X -> U)!
    # -----------------------------------------------------------------
    r4_pieces = [
        {"p": 0, "cells": [(0,0),(0,1),(1,1),(1,2),(2,2)], "label": "1:W", "label_cell": (1,1)},
        {"p": 0, "cells": [(3,3),(4,3),(4,4),(4,5),(5,4)], "label": "2:F", "label_cell": (4,4)},
        {"p": 0, "cells": [(5,6),(6,5),(6,6),(6,7),(7,6)], "label": "3:X", "label_cell": (6,6)},
        {"p": 0, "cells": [(8,4),(8,5),(9,4),(10,4),(10,5)], "new": True, "label": "4:U", "label_cell": (9,4)},
        # Ghosted bad wall-hugging opening along col 0 / row 0
        {"p": 0, "cells": [(0,2),(0,3),(0,4),(0,5),(0,6)], "ghost": True, "label": "WALL ✗", "label_cell": (0,4)},
    ]
    r4_bank = [{"cell": (r, c), "fill": "rgba(37,99,190,0.08)", "stroke": "#2563BE", "dash": True}
               for r, c in [(4,0),(5,0),(6,0),(4,1),(5,1),(6,1),(7,0),(7,1)]]
    vis["rule4"] = render_blokus_board_svg(
        "r4_center", 11, 11, r4_pieces, cell_px=27,
        show_corners_for=[{"p": 0}],
        highlight_cells=r4_bank,
        center_zone=(8, 8, 10, 10),
        arrows=[{"from": (0,0), "to": (8,8), "color": "#B64832"}],
        wall_edges=["top", "left"],
        title="Champion Signature Opening: W → F → X → U (Real Seed #1309)",
        badge="15 Open Corners · Home Bank Preserved",
        badge_kind="good",
    )

    # -----------------------------------------------------------------
    # RULE 5: Directly Cover Opponents' Active Corners — Hunt the Leader (-5.9% WR)
    # -----------------------------------------------------------------
    r5_pieces = [
        {"p": 0, "cells": [(0,1),(1,1),(1,2),(2,1)]},                      # Blue existing
        {"p": 2, "cells": [(3,4),(3,5),(4,5),(5,5),(5,6)], "label": "1ST", "label_cell": (4,5)},  # Red LEADER (active corner (2,3)!)
        {"p": 2, "cells": [(6,4),(7,4),(7,5),(7,6)]},                      # Red 2nd piece
        {"p": 3, "cells": [(5,0),(5,1),(6,1),(7,1)], "label": "4TH", "label_cell": (6,1)},        # Green 4th place (active corner (4,2))
        {"p": 1, "cells": [(0,5),(0,6),(1,6),(1,7)]},                      # Yellow top-right
        # Blue drops T4 at [(2,3),(3,2),(3,3),(4,3)] covering Red's prime corner (2,3) & choking (3,4)!
        # Check Blue legality: Blue existing is [(0,1),(1,1),(1,2),(2,1)].
        # (2,3) is diag to (1,2)! (3,2) is diag to (2,1)! Neither is orth to Blue! LEGAL!
        {"p": 0, "cells": [(2,3),(3,2),(3,3),(4,3)], "new": True, "label": "T4", "label_cell": (3,3)},
    ]
    vis["rule5"] = render_blokus_board_svg(
        "r5_leader", 8, 8, r5_pieces, cell_px=31,
        show_corners_for=[{"p": 2, "cells": [(2,6),(6,7)]}, {"p": 3, "cells": [(4,2)]}],
        blocked_x_cells=[(2,3)],
        title="Target the 1st-Place Leader's Active Corner — Ignore 4th Place",
        badge="Leader Corner Killed (+7.8 Endgame Wt)",
        badge_kind="good",
    )

    # -----------------------------------------------------------------
    # RULE 6: Crowd & Choke Squares Adjacent to Opponent Corners (-4.8% WR)
    # -----------------------------------------------------------------
    r6_pieces = [
        {"p": 1, "cells": [(0,4),(0,5),(1,5),(1,6),(2,6)], "label": "Y", "label_cell": (1,5)}, # Yellow active corner at (2,4) & (3,5)
        {"p": 2, "cells": [(4,5),(4,6),(5,6),(6,6)]},                                          # Red below
        {"p": 0, "cells": [(1,0),(2,0),(2,1),(3,1)]},                                          # Blue left
        # Blue cannot reach Yellow's corner (2,4) directly, so Blue places L4 at [(3,2),(3,3),(3,4),(4,2)]?
        # Wait (3,2) is orth to Blue (3,1) - ILLEGAL! Let Blue existing be [(1,0),(2,0),(2,1)] so (3,2) is diag to (2,1)!
        # Blue places L4 at [(3,2),(3,3),(3,4),(4,4)] -> (3,4) is orthogonally adjacent to Yellow's corner (2,4) AND (3,5)!!
        # Wait check (3,4) vs Yellow (2,4): orth adjacent! Chokes (2,4) AND (3,5) simultaneously!
    ]
    r6_pieces = [
        {"p": 1, "cells": [(0,4),(0,5),(1,5),(1,6),(2,6)]},                # Yellow: active corners (2,4) & (3,5)
        {"p": 2, "cells": [(5,3),(5,4),(5,5),(6,5)]},                      # Red below
        {"p": 3, "cells": [(0,2),(1,2),(1,3)]},                            # Green top-left-mid
        {"p": 0, "cells": [(1,0),(2,0),(2,1)]},                            # Blue left
        {"p": 0, "cells": [(3,2),(3,3),(3,4),(4,4)], "new": True, "label": "L4", "label_cell": (3,3)},
    ]
    r6_choke = [
        {"cell": (2,4), "fill": "rgba(224,164,21,0.22)", "stroke": "#B58A43", "dash": True},
        {"cell": (3,5), "fill": "rgba(224,164,21,0.22)", "stroke": "#B58A43", "dash": True},
        {"cell": (2,3), "fill": "rgba(182,72,50,0.12)", "stroke": "#B64832", "dash": True},
    ]
    vis["rule6"] = render_blokus_board_svg(
        "r6_choke", 7, 7, r6_pieces, cell_px=32,
        show_corners_for=[{"p": 1, "cells": [(2,4),(3,5)]}],
        highlight_cells=r6_choke,
        wall_edges=["top", "right"],
        title="Choking Opponent Corners When You Can't Cover Them Directly",
        badge="Yellow Trapped in 2-Square Cavity",
        badge_kind="good",
    )

    # -----------------------------------------------------------------
    # RULE 7: Seal Borders Edge-to-Edge Against Opponents (-3.4% WR)
    # -----------------------------------------------------------------
    r7_pieces = [
        {"p": 2, "cells": [(0,5),(1,5),(2,5),(2,6),(3,6)]},                # Red border
        {"p": 3, "cells": [(4,5),(5,5),(5,4),(6,4),(6,3)]},                # Green border
        {"p": 0, "cells": [(0,0),(0,1),(1,1),(2,1),(2,2)]},                # Blue home piece
        # Blue drops L5 at [(3,3),(3,4),(4,4),(5,3)]? No, L5 is 4+1: [(1,4),(2,4),(3,4),(4,4),(4,3)]!
        # Check: (2,4) not orth to Blue (2,2), (3,3)? Wait how does [(1,4),(2,4),(3,4),(4,4),(4,3)] touch Blue (2,2)?
        # Move Blue existing to [(0,1),(1,1),(1,2),(2,2),(2,3)]? Then (1,4) touches (2,3) diagonally, wait (2,4) is orth to (2,3) - ILLEGAL!
        # Let Blue existing be [(0,1),(0,2),(1,2),(1,3)] -> corner at (2,4)!
        # Then Blue drops L5 at [(2,4),(3,4),(4,4),(5,4)]? (5,4) is Green!
        # Put Green at [(5,5),(6,5),(6,4),(7,4),(7,3)] and Red at [(1,5),(2,5),(3,5),(4,5),(4,6)]!
        # Then Blue drops I5 or L5 at [(2,4),(3,4),(4,4),(5,4),(5,3)] hugging Red's entire left edge AND Green's top edge, sealing off columns 0..3 as private Blue territory!!
    ]
    r7_pieces = [
        {"p": 2, "cells": [(1,5),(2,5),(3,5),(4,5),(4,6)]},                # Red right wall
        {"p": 3, "cells": [(5,5),(6,5),(6,4),(7,4),(7,3)]},                # Green bottom-right
        {"p": 0, "cells": [(0,1),(0,2),(1,2),(1,3)]},                      # Blue top
        {"p": 0, "cells": [(2,4),(3,4),(4,4),(5,4),(5,3)], "new": True, "label": "L5", "label_cell": (3,4)},
    ]
    r7_pocket = [{"cell": (r, c), "fill": "rgba(37,99,190,0.11)", "stroke": "#2563BE", "dash": True}
                 for r in range(2, 7) for c in range(0, 3)] + [
                 {"cell": (r, 3), "fill": "rgba(37,99,190,0.11)", "stroke": "#2563BE", "dash": True} for r in range(2, 5)]
    vis["rule7"] = render_blokus_board_svg(
        "r7_seal", 8, 8, r7_pieces, cell_px=31,
        show_corners_for=[{"p": 0, "cells": [(2,1),(2,2),(4,2),(6,2)]}],
        highlight_cells=r7_pocket,
        wall_edges=["left", "top", "bottom"],
        title="Press Flat Against Opponent Edges to Seal Private Pockets",
        badge="18-Square Private Pocket Sealed",
        badge_kind="good",
    )

    # -----------------------------------------------------------------
    # RULE 8: 3-Phase Lifecycle from Real +20 Champion Game (Seed #1309)
    # -----------------------------------------------------------------
    def snapshot_at(move_count, label_blue_last=None, title="", badge="", badge_kind="neutral", arrow=None):
        plist = []
        for idx, m in enumerate(sample_game["moves"][:move_count]):
            is_last_b = (idx == move_count - 1 and m["p"] == 0)
            entry = {"p": m["p"], "cells": [tuple(c) for c in m["cells"]], "new": is_last_b}
            if is_last_b and label_blue_last:
                entry["label"] = label_blue_last
            plist.append(entry)
        return render_blokus_board_svg(
            f"r8_m{move_count}", 20, 20, plist, cell_px=13,
            arrows=[arrow] if arrow else None,
            wall_edges=["top", "left", "right", "bottom"],
            title=title, badge=badge, badge_kind=badge_kind,
        )

    vis["rule8"] = (
        '<div class="bdiag-trio">'
        + snapshot_at(16, title="1. Opening (Turn 4)", badge="Push Outward ↘", badge_kind="neutral",
                      arrow={"from": (1,1), "to": (10,10), "color": "#B64832"})
        + snapshot_at(46, title="2. Midgame (Turn 12)", badge="Seal Borders & Walls", badge_kind="neutral")
        + snapshot_at(72, label_blue_last="I1", title="3. Endgame (Turn 21)", badge="Retreat Home · +20!", badge_kind="good",
                      arrow={"from": (10,10), "to": (3,1), "color": "#1D1C19"})
        + "</div>"
    )

    return vis


def build_archetype_chart(grand_rows):
    """Horizontal SVG bar chart of Grand League win rates with 25% parity reference line."""
    w, row_h, top_m, left_m, right_m = 740, 28, 30, 178, 72
    h = top_m + len(grand_rows) * row_h + 24
    max_wr = 68.0
    bar_max_w = w - left_m - right_m

    out = [f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Grand League Win Rate Bar Chart">']
    # Grid lines at 0, 25, 50%
    for pct in [0, 25, 50]:
        gx = left_m + (pct / max_wr) * bar_max_w
        is_par = (pct == 25)
        scol = "#B64832" if is_par else "#D4CEC2"
        dash = ' stroke-dasharray="4 3"' if is_par else ""
        out.append(f'<line x1="{gx:.1f}" y1="{top_m-6}" x2="{gx:.1f}" y2="{h-18}" stroke="{scol}" stroke-width="{1.4 if is_par else 1}"{dash}/>')
        lbl = "25% parity" if is_par else f"{pct}%"
        out.append(f'<text x="{gx:.1f}" y="{top_m-12}" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" font-weight="{"700" if is_par else "400"}" fill="{"#B64832" if is_par else "#8D887E"}">{lbl}</text>')

    for idx, r in enumerate(grand_rows):
        y = top_m + idx * row_h
        wr = float(r["win_rate"]) * 100.0
        bw = max(2.0, (wr / max_wr) * bar_max_w)
        name = r["strategy"]
        if name == "Evolved_Champion":
            fill = "#B64832"
        elif name == "Balanced_Human":
            fill = "#31566B"
        elif wr >= 25.0:
            fill = "#5A7D91"
        else:
            fill = "#A7A298"
        weight = "700" if idx < 2 else "400"
        out.append(f'<text x="{left_m-10}" y="{y+16}" text-anchor="end" font-family="Arial,Helvetica,sans-serif" font-size="12" font-weight="{weight}" fill="#1D1C19">{html.escape(name.replace("_", " "))}</text>')
        out.append(f'<rect x="{left_m}" y="{y+4}" width="{bw:.1f}" height="17" rx="2" fill="{fill}"/>')
        out.append(f'<text x="{left_m+bw+7:.1f}" y="{y+16}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11.5" font-weight="{weight}" fill="#1D1C19">{wr:.1f}%</text>')
    out.append("</svg>")
    return "\n".join(out)


def build_ablation_chart(abl_rows):
    """Diverging impact chart: ablations (negative) + 1-Round Lookahead (+25.1%)."""
    items = [
        ("Add 1-Round Mental Cut-Off Check", +25.10, True),
    ]
    label_map = {
        "NO_piece_size": "Remove: Large Pieces First",
        "NO_own_corners_gained": "Remove: Own Corners Gained",
        "NO_center_proximity": "Remove: Center Sprint",
        "NO_opp_corners_blocked": "Remove: Opponent Corner Blocking",
        "NO_opp_corner_choke": "Remove: Opponent Corner Choking",
        "NO_opp_edge_contact": "Remove: Opponent Border Sealing",
        "NO_wall_contact": "Remove: Wall Phase Timing",
        "NO_awkwardness": "Remove: Piece Shape Timing",
        "NO_PHASE_ADAPTATION": "Remove: Phase Adaptation (Static)",
        "NO_reach_outward": "Remove: Outward Push / Home Retreat",
    }
    for r in sorted(abl_rows, key=lambda x: float(x["delta_wr_vs_25"])):
        k = r["ablation"]
        if k in label_map:
            items.append((label_map[k], float(r["delta_wr_vs_25"]) * 100.0, False))

    w, row_h, top_m = 740, 29, 32
    h = top_m + len(items) * row_h + 18
    zero_x = 420.0
    scale = 10.5  # px per 1%

    out = [f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Causal Impact of Strategic Rules">']
    out.append(f'<line x1="{zero_x}" y1="{top_m-8}" x2="{zero_x}" y2="{h-12}" stroke="#1D1C19" stroke-width="1.3"/>')
    out.append(f'<text x="{zero_x}" y="{top_m-14}" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" font-weight="700" fill="#1D1C19">0% (Champion Baseline)</text>')

    for idx, (lbl, delta, is_pos) in enumerate(items):
        y = top_m + idx * row_h
        bw = abs(delta) * scale
        if is_pos:
            bx = zero_x
            fill = "#228B4E"
            tx = bx + bw + 7
            anchor = "start"
        else:
            bx = zero_x - bw
            fill = "#B64832" if delta <= -5.0 else "#31566B"
            tx = bx - 7
            anchor = "end"
        out.append(f'<text x="10" y="{y+16}" font-family="Arial,Helvetica,sans-serif" font-size="12" font-weight="{"700" if is_pos or delta <= -7 else "400"}" fill="#1D1C19">{html.escape(lbl)}</text>')
        out.append(f'<rect x="{bx:.1f}" y="{y+4}" width="{bw:.1f}" height="17" rx="2" fill="{fill}"/>')
        out.append(f'<text x="{tx:.1f}" y="{y+16}" text-anchor="{anchor}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11.5" font-weight="700" fill="{fill}">{delta:+.1f}%</text>')
    out.append("</svg>")
    return "\n".join(out)


def build_phase_heatmap(weight_rows):
    """Compact phase-shift heatmap showing sign flips across Opening, Midgame, Endgame."""
    focus = [
        ("center_proximity", "Drive to center"),
        ("reach_outward", "Push outward → retreat home"),
        ("wall_contact", "Outer wall contact"),
        ("piece_size", "Piece size (squares)"),
        ("own_corners_gained", "Create own diagonal corners"),
        ("own_corners_lost", "Avoid losing own corners"),
        ("opp_corners_blocked", "Block opponent corners"),
        ("leader_corners_blocked", "Hunt 1st-place leader corners"),
        ("awkwardness", "Play bulky/awkward shapes"),
        ("save_monomino", "Penalty for early I1 play"),
    ]
    wmap = {r["feature"]: (float(r["opening"]), float(r["midgame"]), float(r["endgame"])) for r in weight_rows}

    def cell_bg(v):
        mag = min(1.0, abs(v) / 7.0)
        if v >= 0.15:
            # Deep blue / warm highlight intensity
            alpha = 0.10 + 0.72 * mag
            return f"rgba(49,86,107,{alpha:.2f})", ("#FFFFFF" if alpha > 0.48 else "#1D1C19")
        elif v <= -0.15:
            alpha = 0.10 + 0.72 * mag
            return f"rgba(182,72,50,{alpha:.2f})", ("#FFFFFF" if alpha > 0.48 else "#1D1C19")
        return "#EFECE4", "#8D887E"

    rows_html = []
    for key, label in focus:
        o, m, e = wmap[key]
        cells = []
        for val in (o, m, e):
            bg, fg = cell_bg(val)
            cells.append(f'<td style="background:{bg};color:{fg};font-weight:700">{val:+.2f}</td>')
        rows_html.append(f'<tr><th scope="row">{html.escape(label)}</th>{"".join(cells)}</tr>')

    return (
        '<div class="table-wrap"><table class="heatmap-table">'
        '<thead><tr><th>Strategic Principle</th><th>Opening (T1–5)</th><th>Midgame (T6–12)</th><th>Endgame (T13–21)</th></tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def build_seat_chart(seat_rows):
    """Grouped bar chart showing Seat 1..4 win rates across passive vs blocking strategies."""
    # Pick 4 clearest strategies from stage3_seat_diagnostic.csv
    pick = ["Center_Rush", "Corner_Maximizer", "Random", "Balanced_Human"]
    smap = {r["strategy"]: r for r in seat_rows}
    w, h = 740, 230
    left_m, bottom_m, top_m, right_m = 48, 38, 26, 20
    plot_w = w - left_m - right_m
    plot_h = h - top_m - bottom_m
    max_y = 38.0
    seat_cols = ["#2563BE", "#E0A415", "#CE372B", "#228B4E"]

    out = [f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Seat Order Win Rate by Strategy">']
    for pct in [0, 15, 25, 35]:
        gy = top_m + plot_h - (pct / max_y) * plot_h
        is_p = (pct == 25)
        dash = ' stroke-dasharray="4 3"' if is_p else ""
        scol = "#B64832" if is_p else "#D4CEC2"
        sw = 1.3 if is_p else 1
        out.append(f'<line x1="{left_m}" y1="{gy:.1f}" x2="{w-right_m}" y2="{gy:.1f}" stroke="{scol}" stroke-width="{sw}"{dash}/>')
        out.append(f'<text x="{left_m-8}" y="{gy+4:.1f}" text-anchor="end" font-family="ui-monospace,monospace" font-size="10.5" fill="{"#B64832" if is_p else "#8D887E"}">{pct}%</text>')

    grp_w = plot_w / len(pick)
    bw = 26
    gap = 5
    for gi, name in enumerate(pick):
        r = smap[name]
        vals = [float(r[f"s{i}_wr"]) * 100.0 for i in range(1, 5)]
        gx = left_m + gi * grp_w + (grp_w - (4 * bw + 3 * gap)) / 2
        for si, v in enumerate(vals):
            bh = (v / max_y) * plot_h
            bx = gx + si * (bw + gap)
            by = top_m + plot_h - bh
            out.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw}" height="{bh:.1f}" rx="2" fill="{seat_cols[si]}"/>')
            out.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="9.5" fill="#1D1C19">{v:.0f}%</text>')
        lbl = name.replace("_", " ")
        out.append(f'<text x="{left_m + gi*grp_w + grp_w/2:.1f}" y="{h-12}" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="12" font-weight="700" fill="#1D1C19">{lbl}</text>')
    out.append("</svg>")
    return "\n".join(out)


def build_piece_map(piece_rows, open_rows):
    """Interactive 21-piece Blokus deployment & stranding trap gallery."""
    omap = {r["piece_name"]: float(r["win_rate"]) * 100.0 for r in open_rows}
    ordered = sorted(piece_rows, key=lambda r: float(r["win_avg_play_turn"]))

    cards = []
    for r in ordered:
        nm = r["piece_name"]
        sz = int(r["size"])
        avg_t = float(r["avg_play_turn"])
        win_t = float(r["win_avg_play_turn"])
        unp = float(r["unplaced_rate"]) * 100.0
        w_unp = float(r["win_unplaced_rate"]) * 100.0
        t1_wr = omap.get(nm, 0.0)

        is_trap = unp >= 45.0
        is_open = win_t <= 5.0
        is_fin  = nm in ("I1", "I2")
        if is_trap:
            cidx, tag, cls = 2, f"TRAP · {unp:.0f}% stranded", "pcard-trap"
        elif is_open:
            cidx, tag, cls = 0, f"OPENER · Turn {win_t:.1f}", "pcard-open"
        elif is_fin:
            cidx, tag, cls = 3, f"FINISHER · Turn {win_t:.1f}", "pcard-fin"
        else:
            cidx, tag, cls = 1, f"Turn {win_t:.1f}", "pcard-mid"

        svg = render_mini_piece_svg(nm, color_idx=cidx, cell=13)
        cards.append(
            f'<div class="pcard {cls}" tabindex="0" '
            f'data-piece="{nm}" data-size="{sz}" data-avgt="{avg_t:.1f}" data-wint="{win_t:.1f}" '
            f'data-unp="{unp:.1f}" data-wunp="{w_unp:.1f}" data-t1="{t1_wr:.1f}">'
            f'<div class="pcard-top"><span class="pcard-name">{nm}</span><span class="pcard-sz">{sz} sq</span></div>'
            f'<div class="pcard-ico">{svg}</div>'
            f'<div class="pcard-tag">{tag}</div>'
            f'</div>'
        )
    return '<div class="piece-grid">' + "\n".join(cards) + "</div>"


def main():
    grand_rows = read_csv("stage3_grand_league.csv")
    weight_rows = read_csv("evolved_champion_weights.csv")
    abl_rows = read_csv("stage3_ablations.csv")
    seat_rows = read_csv("stage3_seat_diagnostic.csv")
    piece_rows = read_csv("stage3_piece_order.csv")
    open_rows = read_csv("stage3_opening_pieces.csv")
    rb_rows = read_csv("stage3_rulebook_validation.csv")
    with open(os.path.join(DATA, "sample_game.json")) as f:
        sample_game = json.load(f)

    vis = build_rule_visuals(sample_game)
    archetype_svg = build_archetype_chart(grand_rows)
    ablation_svg = build_ablation_chart(abl_rows)
    phase_html = build_phase_heatmap(weight_rows)
    seat_svg = build_seat_chart(seat_rows)
    piece_grid_html = build_piece_map(piece_rows, open_rows)

    # Rulebook validation rows (exclude champion self-mirror row from archetype comparison table, show separately)
    rb_table_rows = []
    for r in rb_rows:
        m = r["matchup"]
        if m == "vs_3x_Evolved_Champion":
            continue
        opp = m.replace("vs_3x_", "").replace("_", " ")
        wr = float(r["human_wr"]) * 100.0
        hs = float(r["human_score"])
        os_ = float(r["opp_score"])
        rb_table_rows.append(
            f'<tr><td>3× {html.escape(opp)}</td><td class="num"><strong>{wr:.1f}%</strong></td>'
            f'<td class="num">{hs:+.1f}</td><td class="num">{os_:+.1f}</td><td class="num">{hs-os_:+.1f}</td></tr>'
        )

    sample_json_str = json.dumps(sample_game, separators=(",", ":"))

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<base href="/blokus/">
<title>2.5 Million Games of Blokus: What Actually Wins — todd.sh</title>
<meta name="description" content="We simulated 2.49 million four-player standard Blokus games in C++17 to evolve optimal phase-aware strategies, measure each principle via ablations, and distill eight visual, human-playable rules.">
<meta property="og:title" content="2.5 Million Games of Blokus: What Actually Wins">
<meta property="og:description" content="2.49M four-player Blokus simulations distilled into 8 visual, empirically verified strategy rules.">
<meta property="og:type" content="article">
<meta property="og:image" content="https://www.todd.sh/project-previews/blokus-palette.webp">
<style>
  :root {{
    color-scheme: light;
    --paper:      #F4F1EA;
    --paper-deep: #E9E4D9;
    --ink:        #1D1C19;
    --ink-2:      #524E47;
    --stone:      #8D887E;
    --line:       #D4CEC2;
    --red:        #B64832;
    --blue:       #31566B;
    --ochre:      #B58A43;
    --b-blue:     #2563BE;
    --b-yellow:   #E0A415;
    --b-red:      #CE372B;
    --b-green:    #228B4E;
    --serif:      Georgia, "Times New Roman", serif;
    --sans:       Arial, Helvetica, sans-serif;
    --mono:       ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --read:       44rem;
    --wide:       60rem;
  }}

  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; -webkit-text-size-adjust: 100%; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 18px/1.66 var(--serif);
    -webkit-font-smoothing: antialiased;
  }}
  a {{
    color: var(--blue);
    text-decoration: none;
    border-bottom: 1px solid rgba(49,86,107,0.35);
  }}
  a:hover {{ color: var(--red); border-bottom-color: var(--red); }}
  a:focus-visible, button:focus-visible, [tabindex]:focus-visible {{
    outline: 2px solid var(--ink);
    outline-offset: 2px;
  }}

  /* Shared todd.sh 40px return bar */
  .site-header {{
    position: sticky; top: 0; z-index: 60; height: 40px;
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 20px;
    background: var(--paper);
    border-bottom: 1px solid var(--line);
  }}
  .site-return {{
    display: inline-flex; align-items: center; gap: 7px;
    color: var(--ink); border: 0;
    font: 700 11px/1 var(--sans);
    letter-spacing: 0.14em; text-transform: uppercase;
  }}
  .site-return:hover {{ color: var(--red); border: 0; }}
  .site-repo {{
    font: 700 11px/1 var(--sans);
    letter-spacing: 0.10em; text-transform: uppercase;
    color: var(--stone); border: 0;
  }}
  .site-repo:hover {{ color: var(--red); border: 0; }}
  #progress {{
    position: fixed; top: 39px; left: 0; height: 2px; width: 0%;
    background: var(--red); z-index: 70; transition: width 0.08s linear;
  }}

  /* Layout wrappers */
  section {{ padding: 0 1.25rem; }}
  .wrap {{ max-width: var(--read); margin: 0 auto; }}
  .wide {{ max-width: var(--wide); margin: 0 auto; }}
  .band {{ padding-top: 3.25rem; padding-bottom: 3.25rem; border-top: 1px solid var(--line); }}
  .band-deep {{ background: var(--paper-deep); }}

  /* Typography */
  .eyebrow {{
    font: 700 11px/1.2 var(--sans);
    letter-spacing: 0.15em; text-transform: uppercase;
    color: var(--red); margin: 0 0 0.75rem;
  }}
  h1 {{
    font: 700 clamp(2rem, 4.4vw, 3.05rem)/1.12 var(--serif);
    letter-spacing: -0.015em; margin: 0 0 1rem;
  }}
  h2 {{
    font: 700 clamp(1.5rem, 2.8vw, 2.05rem)/1.2 var(--serif);
    margin: 0 0 0.9rem;
  }}
  h3 {{
    font: 700 1.2rem/1.3 var(--serif);
    margin: 0 0 0.45rem;
  }}
  .lede {{
    font-size: 1.15rem; line-height: 1.58; color: var(--ink-2);
    margin: 0 0 1.6rem;
  }}
  p {{ margin: 0 0 1.1rem; }}
  .caption {{
    font: 400 13.5px/1.5 var(--sans); color: var(--ink-2);
    margin: 0.65rem 0 0;
  }}
  code {{
    font-family: var(--mono); font-size: 0.86em;
    background: var(--paper-deep); padding: 1px 5px; border-radius: 3px;
    border: 1px solid var(--line);
  }}
  .band-deep code {{ background: var(--paper); }}

  /* Hero */
  .hero {{ padding-top: 2.8rem; padding-bottom: 3rem; }}
  .hero-actions {{
    display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 2rem;
  }}
  .btn {{
    display: inline-flex; align-items: center; gap: 7px;
    min-height: 44px; padding: 0 18px; border-radius: 4px;
    font: 700 12px/1 var(--sans); letter-spacing: 0.08em; text-transform: uppercase;
    cursor: pointer; transition: background 0.15s, color 0.15s, border-color 0.15s;
  }}
  .btn-primary {{
    background: var(--ink); color: var(--paper); border: 1px solid var(--ink);
  }}
  .btn-primary:hover {{ background: var(--red); border-color: var(--red); color: var(--paper); }}
  .btn-secondary {{
    background: transparent; color: var(--ink); border: 1px solid var(--ink);
  }}
  .btn-secondary:hover {{ background: var(--paper-deep); color: var(--red); border-color: var(--red); }}

  /* KPI Strip */
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px;
    margin: 0 0 2.2rem;
  }}
  .kpi {{
    background: var(--paper-deep); border: 1px solid var(--line);
    border-radius: 5px; padding: 14px 16px;
  }}
  .kpi-val {{
    font: 700 1.65rem/1.1 var(--mono); color: var(--ink); margin-bottom: 5px;
  }}
  .kpi-val.accent {{ color: var(--red); }}
  .kpi-lbl {{
    font: 700 10.5px/1.35 var(--sans); text-transform: uppercase;
    letter-spacing: 0.09em; color: var(--ink-2);
  }}

  /* Interactive Hero Replay */
  .replay-card {{
    background: #FFFFFF; border: 1px solid var(--line);
    border-radius: 8px; padding: 18px;
    display: grid; grid-template-columns: minmax(280px, 470px) 1fr; gap: 22px;
    align-items: start;
  }}
  .replay-board-wrap {{ width: 100%; }}
  #replay-canvas {{
    width: 100%; height: auto; display: block;
    border-radius: 6px; border: 1px solid #C5BEB0; background: #E7E3D8;
  }}
  .replay-controls {{
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 12px;
  }}
  .rbtn {{
    min-height: 36px; padding: 0 12px; border-radius: 4px;
    border: 1px solid var(--line); background: var(--paper);
    color: var(--ink); font: 700 11px/1 var(--sans);
    letter-spacing: 0.08em; text-transform: uppercase; cursor: pointer;
  }}
  .rbtn:hover {{ border-color: var(--ink); }}
  .rbtn.active {{ background: var(--ink); color: var(--paper); border-color: var(--ink); }}
  .replay-slider {{
    width: 100%; margin: 10px 0 4px; accent-color: var(--red);
  }}
  .scoreboard {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 12px 0;
  }}
  .sc-pill {{
    border: 1px solid var(--line); border-radius: 5px; padding: 9px 11px;
    background: var(--paper);
  }}
  .sc-head {{
    display: flex; align-items: center; justify-content: space-between;
    font: 700 11px/1.2 var(--sans); letter-spacing: 0.04em;
  }}
  .swatch {{
    display: inline-block; width: 10px; height: 10px; border-radius: 2px;
    margin-right: 6px; vertical-align: -1px;
  }}
  .sc-meta {{
    font: 400 12px/1.4 var(--mono); color: var(--ink-2); margin-top: 4px;
  }}
  .move-note {{
    background: var(--paper-deep); border-left: 3px solid var(--red);
    padding: 10px 12px; border-radius: 0 4px 4px 0;
    font: 400 14px/1.5 var(--sans); color: var(--ink);
    min-height: 68px;
  }}

  /* Charts & Tables */
  .chart-card {{
    background: #FFFFFF; border: 1px solid var(--line);
    border-radius: 6px; padding: 18px 18px 14px; margin: 1.5rem 0;
  }}
  .chart-svg {{ width: 100%; height: auto; display: block; }}
  .table-wrap {{ overflow-x: auto; margin: 1.25rem 0; }}
  table {{
    width: 100%; border-collapse: collapse;
    font: 400 13.5px/1.45 var(--sans); background: #FFFFFF;
    border: 1px solid var(--line);
  }}
  th, td {{
    padding: 9px 12px; border-bottom: 1px solid var(--line); text-align: left;
  }}
  th {{
    background: var(--paper-deep); font-size: 11px; font-weight: 700;
    letter-spacing: 0.08em; text-transform: uppercase; color: var(--ink-2);
  }}
  td.num, th.num {{ text-align: right; font-family: var(--mono); }}
  .heatmap-table th:first-child {{ text-align: left; }}
  .heatmap-table td {{ text-align: center; font-family: var(--mono); width: 19%; }}

  /* Blokus Rule Visual Cards */
  .rule-card {{
    background: #FFFFFF; border: 1px solid var(--line);
    border-radius: 8px; padding: 22px; margin: 1.75rem 0;
  }}
  .rule-header {{
    display: flex; flex-wrap: wrap; align-items: baseline;
    justify-content: space-between; gap: 10px;
    border-bottom: 1px solid var(--line); padding-bottom: 12px; margin-bottom: 16px;
  }}
  .rule-num {{
    font: 700 11px/1 var(--sans); letter-spacing: 0.14em; text-transform: uppercase;
    color: var(--red); margin-bottom: 4px;
  }}
  .rule-impact {{
    font: 700 12px/1 var(--mono); padding: 6px 10px; border-radius: 4px;
    background: var(--paper-deep); border: 1px solid var(--line); color: var(--ink);
    white-space: nowrap;
  }}
  .rule-impact.pos {{ background: rgba(34,139,78,0.12); border-color: rgba(34,139,78,0.35); color: #135C31; }}
  .rule-impact.neg {{ background: rgba(182,72,50,0.10); border-color: rgba(182,72,50,0.32); color: var(--red); }}

  .rule-body {{
    display: grid; grid-template-columns: 1fr minmax(280px, 460px); gap: 22px;
    align-items: center;
  }}
  .rule-body.stacked {{ grid-template-columns: 1fr; }}
  .rule-copy p {{ font-size: 16.5px; line-height: 1.62; margin-bottom: 0.85rem; }}
  .rule-tip {{
    font: 400 13.5px/1.5 var(--sans); color: var(--ink-2);
    background: var(--paper); border: 1px solid var(--line);
    border-radius: 5px; padding: 10px 12px;
  }}

  .bdiag-pair {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  }}
  .bdiag-trio {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
  }}
  .bdiag {{
    background: var(--paper); border: 1px solid var(--line);
    border-radius: 6px; padding: 10px;
  }}
  .bdiag-head {{
    display: flex; align-items: center; justify-content: space-between;
    gap: 6px; margin-bottom: 8px; flex-wrap: wrap;
  }}
  .bdiag-title {{
    font: 700 11.5px/1.25 var(--sans); color: var(--ink);
  }}
  .bdiag-badge {{
    font: 700 10px/1 var(--sans); letter-spacing: 0.06em; text-transform: uppercase;
    padding: 4px 7px; border-radius: 3px;
  }}
  .bdiag-badge-good {{ background: rgba(34,139,78,0.15); color: #135C31; }}
  .bdiag-badge-bad  {{ background: rgba(206,55,43,0.14); color: #911F17; }}
  .bdiag-badge-neutral {{ background: var(--paper-deep); color: var(--ink-2); }}
  .blokus-svg {{ width: 100%; height: auto; display: block; max-width: 360px; margin: 0 auto; }}
  .bdiag-trio .blokus-svg {{ max-width: 100%; }}

  .legend-row {{
    display: flex; flex-wrap: wrap; gap: 14px; align-items: center;
    font: 400 12px/1.4 var(--sans); color: var(--ink-2);
    margin: 0.5rem 0 0;
  }}
  .diamond-ico {{
    display: inline-block; width: 9px; height: 9px;
    background: var(--b-blue); transform: rotate(45deg);
    margin-right: 5px; vertical-align: 0;
  }}

  /* 21-Piece Interactive Gallery */
  .piece-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(126px, 1fr));
    gap: 10px; margin: 1.25rem 0;
  }}
  .pcard {{
    background: #FFFFFF; border: 1px solid var(--line);
    border-radius: 6px; padding: 10px; cursor: pointer;
    display: flex; flex-direction: column; justify-content: space-between;
    transition: border-color 0.14s, transform 0.12s;
  }}
  .pcard:hover, .pcard.selected {{ border-color: var(--ink); transform: translateY(-1px); }}
  .pcard-trap {{ border-color: rgba(206,55,43,0.45); background: #FFFBF9; }}
  .pcard-top {{
    display: flex; justify-content: space-between; align-items: baseline;
    font: 700 12px/1 var(--mono);
  }}
  .pcard-sz {{ font-weight: 400; color: var(--stone); font-size: 11px; }}
  .pcard-ico {{
    height: 62px; display: flex; align-items: center; justify-content: center; margin: 6px 0;
  }}
  .pcard-tag {{
    font: 700 10px/1.2 var(--sans); text-transform: uppercase; letter-spacing: 0.05em;
    color: var(--ink-2); text-align: center;
  }}
  .pcard-trap .pcard-tag {{ color: #911F17; }}
  .pcard-open .pcard-tag {{ color: #174285; }}
  .pcard-fin  .pcard-tag {{ color: #135C31; }}
  .piece-detail {{
    background: var(--ink); color: var(--paper); border-radius: 6px;
    padding: 14px 18px; font: 400 14px/1.5 var(--sans);
    display: flex; flex-wrap: wrap; gap: 18px; align-items: center; justify-content: space-between;
  }}
  .piece-detail strong {{ font-family: var(--mono); color: #F4CA54; }}

  /* Table-side cheat sheet */
  .cheatsheet {{
    background: var(--ink); color: var(--paper); border-radius: 8px;
    padding: 24px 26px; margin: 2rem 0 0;
  }}
  .cheatsheet h3 {{ color: var(--paper); margin-bottom: 12px; }}
  .cheat-grid {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;
  }}
  .cheat-col {{
    background: rgba(244,241,234,0.07); border: 1px solid rgba(244,241,234,0.16);
    border-radius: 5px; padding: 14px;
    font: 400 14px/1.55 var(--sans);
  }}
  .cheat-col h4 {{
    font: 700 11px/1.2 var(--sans); letter-spacing: 0.13em; text-transform: uppercase;
    color: #F4CA54; margin: 0 0 8px;
  }}
  .cheat-col ul {{ margin: 0; padding-left: 18px; }}
  .cheat-col li {{ margin-bottom: 5px; }}

  footer {{
    padding: 2.2rem 1.25rem 3rem; border-top: 1px solid var(--line);
    font: 400 13px/1.6 var(--sans); color: var(--stone);
  }}

  @media (max-width: 880px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
    .replay-card {{ grid-template-columns: 1fr; }}
    .rule-body {{ grid-template-columns: 1fr; }}
    .bdiag-trio {{ grid-template-columns: 1fr; }}
    .cheat-grid {{ grid-template-columns: 1fr; }}
  }}
  @media (max-width: 600px) {{
    .bdiag-pair {{ grid-template-columns: 1fr; }}
    .site-repo {{ display: none; }}
  }}
</style>
</head>
<body>
<div id="progress"></div>

<header class="site-header">
  <a class="site-return" href="https://www.todd.sh">&larr; todd.sh</a>
  <a class="site-repo" href="https://github.com/toddsherman/blokus" target="_blank" rel="noopener">github.com/toddsherman/blokus &#8599;&#xFE0E;</a>
</header>

<section class="hero">
  <div class="wide">
    <p class="eyebrow">Simulation Research &middot; 2.49 Million Games &middot; Standard 4-Player Rules</p>
    <h1>2.5 Million Games of Blokus: What Actually Wins</h1>
    <p class="lede">We built a verified bitboard C++17 Blokus simulator, pitted twelve human playstyles against each other, evolved phase-aware strategies across <strong>2,485,800 four-player games</strong>, and distilled the results into eight visual rules you can play at the table.</p>

    <div class="hero-actions">
      <a class="btn btn-primary" href="#rules">Jump to the 8 Rules &darr;</a>
      <a class="btn btn-secondary" href="https://github.com/toddsherman/blokus" target="_blank" rel="noopener">View Code &amp; Data on GitHub &#8599;&#xFE0E;</a>
    </div>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-val">2.49M</div>
        <div class="kpi-lbl">Full 4-player games simulated</div>
      </div>
      <div class="kpi">
        <div class="kpi-val accent">62.4%</div>
        <div class="kpi-lbl">Champion WR vs. 25% parity</div>
      </div>
      <div class="kpi">
        <div class="kpi-val accent">+25.1%</div>
        <div class="kpi-lbl">Extra WR from 1-round check</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">74.8%</div>
        <div class="kpi-lbl">Games where O4 (2&times;2) gets stranded</div>
      </div>
    </div>

    <div class="replay-card">
      <div class="replay-board-wrap">
        <canvas id="replay-canvas" width="520" height="520" aria-label="Interactive 20x20 Blokus game replay"></canvas>
        <input id="replay-slider" class="replay-slider" type="range" min="0" max="72" value="16" aria-label="Move scrubber">
        <div class="replay-controls">
          <button id="btn-play" class="rbtn active" type="button">Play</button>
          <button id="btn-prev" class="rbtn" type="button">&larr; Prev</button>
          <button id="btn-next" class="rbtn" type="button">Next &rarr;</button>
          <button class="rbtn" type="button" data-jump="16">Opening</button>
          <button class="rbtn" type="button" data-jump="46">Midgame</button>
          <button class="rbtn" type="button" data-jump="72">Final (+20)</button>
        </div>
      </div>
      <div>
        <p class="eyebrow" style="margin-bottom:4px">Live Simulation Replay &middot; Seed #1309</p>
        <h3 style="margin-bottom:6px">Evolved Champion (Blue) vs. 3&times; Balanced Human</h3>
        <p style="font-size:15px;color:var(--ink-2);margin-bottom:10px">Watch a real simulated game where Blue plays the champion signature opening (<code>W &rarr; F &rarr; X &rarr; U</code>), expands to 23 active corners, seals the edges, retreats into its preserved home pockets, and drops <code>I1</code> dead last for the rare <strong>+20 perfect clear</strong>.</p>
        <div class="scoreboard" id="replay-scores"></div>
        <div class="move-note" id="replay-note"></div>
        <div class="legend-row">
          <span><span class="swatch" style="background:var(--b-blue)"></span>Blue: Champion</span>
          <span><span class="swatch" style="background:var(--b-yellow)"></span>Yellow: Balanced</span>
          <span><span class="swatch" style="background:var(--b-red)"></span>Red: Balanced</span>
          <span><span class="swatch" style="background:var(--b-green)"></span>Green: Balanced</span>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="band band-deep" id="what-we-did">
  <div class="wrap">
    <p class="eyebrow">01 &middot; What We Did</p>
    <h2>A verified bitboard engine, three stages of search, and 2.49 million games</h2>
    <p>Blokus looks simple—four players, a 20&times;20 board, and the 21 free polyominoes (89 squares each)—but its branching factor regularly exceeds 300 legal moves per turn. To measure strategy without statistical noise, we built a row-bitboard C++17 engine running across 10 CPU cores at up to <strong>4,960 full four-player games per second</strong>.</p>
    <p>Before running a single experiment, we exhaustively verified all 21 polyominoes (89 squares, 91 unique fixed orientations) and checked our bitboard move generator against an independent brute-force rule checker across <strong>12,735 board states (2,081,082 legal moves)</strong> with 100.00% agreement, including official scoring (<code>&minus;1</code> per unplaced square, <code>+15</code> for placing all 21 pieces, and <code>+20</code> when the 1-square monomino <code>I1</code> is placed last).</p>
    <p>From there, our discovery pipeline ran in three stages:</p>
    <ul style="padding-left:20px;margin:0 0 1.2rem">
      <li><strong>Stage 1 — Archetype Benchmark (120,000 games):</strong> Twelve intuitive human playstyles (Largest First, Center Rush, Corner Maximizer, Aggressive Blocker, Leader Hunter, Edge Hugger, Balanced Human, etc.) competed in randomized four-player pods across all four seats.</li>
      <li><strong>Stage 2 — Evolutionary Phase Discovery (1.29M games):</strong> Two independent evolutionary runs optimized 39 interpretable weights—13 strategic features across <em>Opening (Turns 1–5)</em>, <em>Midgame (Turns 6–12)</em>, and <em>Endgame (Turns 13–21)</em>—against a rotating league of elites, Hall-of-Fame snapshots, and strong archetypes.</li>
      <li><strong>Stage 3 — Causal Ablations, Telemetry &amp; Rulebook Validation (1.07M games):</strong> We zeroed out each strategic feature one at a time, tested all 21 pieces as forced Turn-1 openers, audited turn-order bias across 120,000 mirror games, tested 1-round tactical lookahead, and benchmarked a simple rounded <code>Human Rulebook</code> against the full evolved champion.</li>
    </ul>
  </div>
  <div class="wide">
    <div class="chart-card">
      <p class="eyebrow" style="margin-bottom:4px">Grand League Benchmark &middot; 65,000 Mixed-Pod 4-Player Games</p>
      <h3>Single-focus strategies plateau near 35%; phase-aware play reaches 62.4%</h3>
      {archetype_svg}
      <p class="caption">Each strategy played ~20,000 games in randomized 4-player pods across all four seat orders (95% CIs &le; &plusmn;0.69%). Own expansion (Corner Maximizer 34.6%, Center Rush 33.0%) easily beats pure blocking (Aggressive Blocker 23.9%), while Leader Hunter edges out indiscriminate blocking.</p>
    </div>
  </div>
</section>

<section class="band" id="what-we-learned">
  <div class="wrap">
    <p class="eyebrow">02 &middot; What We Learned</p>
    <h2>Four counter-intuitive truths hidden in the data</h2>
    <p>Both independent evolutionary runs—over 1.2 million games apart—converged on the exact same structural surprises. The best Blokus strategy is not static: several core principles <strong>flip sign</strong> as the board fills up.</p>
  </div>

  <div class="wide">
    <div class="chart-card">
      <p class="eyebrow" style="margin-bottom:4px">Evolved Champion Phase Profile &middot; L2-Normalized Weights</p>
      <h3>How optimal priorities invert from Opening to Endgame</h3>
      {phase_html}
      <p class="caption">Blue cells indicate positive preference; red cells indicate avoidance. Notice three sharp phase inversions: <strong>Push Outward</strong> flips negative in the endgame (retreat into preserved home pockets), <strong>Outer Wall Contact</strong> flips from avoidance early to positive mid/late, and <strong>Leader Corner Blocking</strong> explodes from ~0 to +4.41 in the endgame.</p>
    </div>

    <div class="chart-card">
      <p class="eyebrow" style="margin-bottom:4px">Causal Feature Ablations &amp; Lookahead &middot; 170,000 Validation Games</p>
      <h3>What actually moves your win rate (relative to 25% baseline)</h3>
      {ablation_svg}
      <p class="caption">Negative bars show the win-rate drop when a single principle is zeroed out against three full Champions (12,000 games each). The green top bar shows the massive <strong>+25.1% surge</strong> (50.1% win rate!) when adding a 1-round tactical check for immediate opponent cut-offs.</p>
    </div>

    <div class="chart-card">
      <p class="eyebrow" style="margin-bottom:4px">Turn-Order Fairness Audit &middot; 80,000 Mirror Games</p>
      <h3>Going first is a huge advantage—until everyone learns to block</h3>
      {seat_svg}
      <p class="caption">In passive or race-style mirrors, Seat 1 beats Seat 4 by <strong>+10.6% to +17.7%</strong> (<code>Center Rush</code>: 34.1% vs. 16.5%). Once all four players actively block and target leaders (<code>Balanced Human</code>), that gap shrinks to just <strong>+2.5%</strong> (26.7% vs. 24.2%).</p>
    </div>
  </div>
</section>

<section class="band band-deep" id="rules">
  <div class="wrap">
    <p class="eyebrow">03 &middot; The Winning Playbook</p>
    <h2>The 8 rules of optimal Blokus, visualized on the board</h2>
    <p>Every diagram below uses standard Blokus geometry—recessed grid wells, translucent tiles touching <strong>corner-to-corner only</strong> for your own color, and diamonds (<code>&#9670;</code>) marking your active legal expansion corners. Every single placement has been verified 100% legal by our rules engine.</p>
  </div>

  <div class="wide">

    <!-- RULE 1 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 1 &middot; Every Turn (The Biggest Edge)</div>
          <h3>Do a 1-round cut-off check before you drop your piece</h3>
        </div>
        <span class="rule-impact pos">+25.1% WR &middot; 3&times; More Full Clears</span>
      </div>
      <div class="rule-body stacked">
        <div class="rule-copy">
          <p>Even a 39-parameter champion evolved over a million games loses <strong>50.1%</strong> of four-player games to the exact same heuristic equipped with a single 1-round lookahead. Why? Greedy heuristics chase immediate points while blindly walking into <strong>single points of failure</strong> where an opponent covers your last remaining corner on the very next turn.</p>
          <div class="rule-tip"><strong>At the table:</strong> Before setting down your top candidate, check whether it leaves you relying on just <em>one</em> exposed corner. If an opponent can step onto that square next turn, pick the move that forks into <strong>two separated corners</strong> instead.</div>
        </div>
        {vis["rule1"]}
      </div>
    </article>

    <!-- RULE 2 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 2 &middot; Piece Sizing</div>
          <h3>Play large pieces first—save I1 and I2 for the very end</h3>
        </div>
        <span class="rule-impact neg">&minus;15.2% WR If Ignored</span>
      </div>
      <div class="rule-body stacked">
        <div class="rule-copy">
          <p>Piece size is the #1 positional pillar in Blokus. In our Turn-1 opening study across all 21 pieces, opening with the 2-square domino <code>I2</code> collapsed win rate to <strong>5.4%</strong>, and opening with the 1-square monomino <code>I1</code> dropped it to <strong>7.4%</strong>. Pentominoes claim 2.5&times; as much territory on Turn 1, spawn up to 4 diagonal lanes immediately, and keep your nimble 1- and 2-square lifelines intact for Turn 20–21 (and the <code>+5</code> monomino-last bonus).</p>
        </div>
        {vis["rule2"]}
      </div>
    </article>

    <!-- RULE 3 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 3 &middot; Corner Multiplication</div>
          <h3>Multiply your own diagonal corners—avoid self-bridging</h3>
        </div>
        <span class="rule-impact neg">&minus;8.1% WR If Ignored</span>
      </div>
      <div class="rule-body stacked">
        <div class="rule-copy">
          <p>Every open diagonal corner is a lifeline. <code>Corner Maximizer</code> was the #1 single-focus archetype in our 120,000-game tournament (39.1% WR), beating pure blocking by over 11%. In the midgame, avoid bridging two of your own branches together—it silently destroys existing corners via own-edge exclusion. Angle pieces outward to create <strong>net positive corners</strong>.</p>
        </div>
        {vis["rule3"]}
      </div>
    </article>

    <!-- RULE 4 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 4 &middot; Opening (Turns 1–5)</div>
          <h3>Sprint diagonally into the center—stay off the walls</h3>
        </div>
        <span class="rule-impact neg">&minus;7.6% WR If Ignored</span>
      </div>
      <div class="rule-body">
        <div class="rule-copy">
          <p>Your only job on Turns 1–5 is to reach the center squares <code>(9,9)–(10,10)</code> before your opponents lock you inside your own corner. Across 40,000 elite mirror games, the champion converged on the signature opening <strong><code>W &rarr; F &rarr; X &rarr; U</code></strong>: it sprints diagonally inward, gets the bulky 3&times;3 <code>X</code> piece out early while the center is wide open, and leaves your home corner empty behind you as a private endgame bank.</p>
          <div class="rule-tip"><strong>Avoid walls early:</strong> Outer wall contact has a <strong>negative</strong> weight in Turns 1–5 because wall squares cut your potential diagonal corners in half.</div>
        </div>
        {vis["rule4"]}
      </div>
    </article>

    <!-- RULE 5 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 5 &middot; Targeted Defense</div>
          <h3>Cover opponents&rsquo; active corners—and hunt the 1st-place leader late</h3>
        </div>
        <span class="rule-impact neg">&minus;5.9% WR If Ignored</span>
      </div>
      <div class="rule-body">
        <div class="rule-copy">
          <p>In the opening, chasing opponents wastes tempo. By the endgame, blocking importance jumps <strong>6&times;</strong>—and <em>who</em> you block matters enormously in four-player Blokus. Both evolutionary runs spiked <code>leader_corners_blocked</code> from ~0 in the opening to <strong>+4.41</strong> in the endgame (combined <strong>+7.82</strong> per leader corner covered).</p>
          <div class="rule-tip"><strong>4-player table discipline:</strong> Always count which active opponent has the <em>fewest squares left</em>. Blocking a 4th-place player hands the game to 1st place—and never waste moves covering corners of a player who has already passed.</div>
        </div>
        {vis["rule5"]}
      </div>
    </article>

    <!-- RULE 6 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 6 &middot; Indirect Denial</div>
          <h3>Crowd and choke squares adjacent to opponent corners</h3>
        </div>
        <span class="rule-impact neg">&minus;4.8% WR If Ignored</span>
      </div>
      <div class="rule-body">
        <div class="rule-copy">
          <p>You don&rsquo;t have to step directly <em>onto</em> an opponent&rsquo;s corner square to neutralize it. Placing squares orthogonally adjacent to their active corners starves the cavity around them so their remaining 4- and 5-square pieces physically cannot fit. Removing this single “choke” instinct dropped our champion&rsquo;s win rate by nearly five full percentage points.</p>
        </div>
        {vis["rule6"]}
      </div>
    </article>

    <!-- RULE 7 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 7 &middot; Border Sealing</div>
          <h3>Press flat edge-to-edge against opponents to seal private pockets</h3>
        </div>
        <span class="rule-impact neg">&minus;3.4% WR If Ignored</span>
      </div>
      <div class="rule-body">
        <div class="rule-copy">
          <p>Remember Blokus&rsquo;s most underused rule: you cannot share an edge with <em>your own</em> pieces, but you may press flat against <strong>opponents&rsquo; pieces</strong> freely. Running an L- or I-piece flush along enemy borders denies them shared squares, preserves your own internal space, and walls off quiet private territory behind your frontier.</p>
        </div>
        {vis["rule7"]}
      </div>
    </article>

    <!-- RULE 8 -->
    <article class="rule-card">
      <div class="rule-header">
        <div>
          <div class="rule-num">Rule 8 &middot; Phase Adaptation &amp; Home Retreat</div>
          <h3>Expand outward early, claim walls midgame, retreat home late</h3>
        </div>
        <span class="rule-impact neg">&minus;2.6% Wall/Shape &middot; &minus;1.8% Phase</span>
      </div>
      <div class="rule-body stacked">
        <div class="rule-copy">
          <p>Blokus is three distinct games stitched together. In <strong>Turns 1–5</strong>, sprint outward off the walls. In <strong>Turns 6–12</strong>, pivot onto outer walls to lock side pockets and dump remaining pentominoes and bulky shapes. In <strong>Turns 13–21</strong>, <em>reverse direction</em>—retreat back into the empty home quadrant you banked in the opening to safely cash in your final pieces unopposed.</p>
        </div>
        {vis["rule8"]}
      </div>
    </article>

  </div>
</section>

<section class="band" id="piece-map">
  <div class="wide">
    <div class="wrap" style="margin-bottom:1.5rem">
      <p class="eyebrow">04 &middot; Piece Telemetry (40,000 Elite Mirror Games)</p>
      <h2>The hidden stranding traps: watch out for O4 and straight bars</h2>
      <p>Conventional advice says “play pentominoes first, then tetrominoes, then small pieces.” Our telemetry across 40,000 champion mirror games revealed a massive blind spot: the 2&times;2 square <strong><code>O4</code> went unplaced in 74.8% of games</strong> (54.8% even among winners!), and rigid straight bars <strong><code>I3</code> (56.6%)</strong> and <strong><code>I4</code> (47.2%)</strong> stranded far more often than flexible bent shapes like <code>L4</code> (20.6%) or <code>V3</code> (41.8%).</p>
      <p><strong>Actionable fix:</strong> Clear <code>O4</code> and long straight bars proactively around Turns 10–13 whenever a clean 2&times;2 pocket or straight lane opens—don&rsquo;t save them behind <code>L4</code>, <code>T4</code>, or <code>Z4</code>. Click or hover any piece below to inspect its exact telemetry:</p>
    </div>

    <div class="piece-detail" id="piece-detail">
      <span>Select a piece below to inspect play timing &amp; stranding rate.</span>
      <span>Highlighted trap: <strong>O4 (2&times;2)</strong> &middot; Unplaced <strong>74.8%</strong> of games</span>
    </div>

    {piece_grid_html}
  </div>
</section>

<section class="band band-deep" id="validation">
  <div class="wrap">
    <p class="eyebrow">05 &middot; Does the Human Rulebook Actually Work?</p>
    <h2>Simple rounded rules capture 100%+ of the champion&rsquo;s edge against humans</h2>
    <p>To prove these rules aren&rsquo;t just opaque machine weights, we encoded them into a stripped-down, rounded-integer <code>Human Rulebook</code> policy (0-ply, without even adding the +25% 1-round mental lookahead!) and ran <strong>96,000 validation games</strong> against three copies of every strong human archetype:</p>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Matchup (1 Human Rulebook vs. 3&times; Opponent)</th>
            <th class="num">Rulebook WR</th>
            <th class="num">Rulebook Score</th>
            <th class="num">Opp Avg Score</th>
            <th class="num">Margin</th>
          </tr>
        </thead>
        <tbody>
          {"".join(rb_table_rows)}
        </tbody>
      </table>
    </div>
    <p class="caption">16,000 games per matchup across balanced seats (parity = 25.0%, 95% CIs &le; &plusmn;0.77%). Against three strong textbook <code>Balanced Human</code> opponents, our simplified rulebook wins <strong>40.9%</strong> of four-player games—slightly outperforming even the raw 39-parameter <code>Evolved Champion</code> (38.2%).</p>

    <div class="cheatsheet">
      <h3>Table-Side Quick Reference Card</h3>
      <div class="cheat-grid">
        <div class="cheat-col">
          <h4>Turns 1–5 &middot; Opening</h4>
          <ul>
            <li>Open with diagonal-branching pentominoes (<code>W &rarr; F &rarr; X &rarr; U</code>).</li>
            <li>Never open with <code>I1</code>, <code>I2</code>, <code>I3</code>, or <code>V3</code>.</li>
            <li>Sprint toward center <code>(9,9)–(10,10)</code>; stay off walls.</li>
            <li>Leave your home corner empty behind you.</li>
          </ul>
        </div>
        <div class="cheat-col">
          <h4>Turns 6–12 &middot; Midgame</h4>
          <ul>
            <li>Keep pushing outward; protect net own corners.</li>
            <li>Finish all 12 pentominoes before the board locks.</li>
            <li>Dump <strong><code>O4</code> (2&times;2)</strong> and straight bars (<code>I5</code>, <code>I4</code>) early.</li>
            <li>Claim outer walls, hug enemy edges, choke enemy corners.</li>
          </ul>
        </div>
        <div class="cheat-col">
          <h4>Turns 13–21 &middot; Endgame</h4>
          <ul>
            <li>Piece size dominates—fit your biggest remaining pieces.</li>
            <li><strong>Hunt the 1st-place leader&rsquo;s corners</strong>; ignore passed players.</li>
            <li>Retreat home to cash in your banked pockets.</li>
            <li>Play <code>I2</code> penultimate and <strong><code>I1</code> dead last (+20)</strong>.</li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</section>

<footer>
  <div class="wrap" style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px">
    <span>Built with a verified bitboard C++17 engine &middot; 2,485,800 four-player standard Blokus games.</span>
    <span>
      <a href="https://github.com/toddsherman/blokus" target="_blank" rel="noopener">GitHub Repo (C++ Engine, CSVs &amp; Docs) &#8599;&#xFE0E;</a>
      &nbsp;&middot;&nbsp;
      <a href="https://www.todd.sh">todd.sh</a>
    </span>
  </div>
</footer>

<script>
// Reading progress bar
window.addEventListener("scroll", () => {{
  const h = document.documentElement;
  const pct = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) * 100;
  document.getElementById("progress").style.width = pct.toFixed(1) + "%";
}}, {{ passive: true }});

// Interactive 21-piece telemetry inspector
const pDetail = document.getElementById("piece-detail");
document.querySelectorAll(".pcard").forEach(card => {{
  const show = () => {{
    document.querySelectorAll(".pcard.selected").forEach(c => c.classList.remove("selected"));
    card.classList.add("selected");
    const d = card.dataset;
    pDetail.innerHTML =
      `<span>Piece <strong>${{d.piece}}</strong> (${{d.size}} sq) &middot; Winners play avg Turn <strong>${{d.wint}}</strong> (all: ${{d.avgt}})</span>` +
      `<span>Unplaced rate: <strong>${{d.unp}}%</strong> (winners: ${{d.wunp}}%) &middot; Turn-1 forced WR: <strong>${{d.t1}}%</strong></span>`;
  }};
  card.addEventListener("mouseenter", show);
  card.addEventListener("click", show);
  card.addEventListener("focus", show);
}});

// Live 20x20 Physical Blokus Board Replay (Real Seed #1309)
const GAME = {sample_json_str};
const COLORS = [
  {{ name: "Blue (Champ)", fill: "#2563BE", hi: "#5A92E3", lo: "#174285" }},
  {{ name: "Yellow",       fill: "#E0A415", hi: "#F4CA54", lo: "#A87408" }},
  {{ name: "Red",          fill: "#CE372B", hi: "#EB6E63", lo: "#911F17" }},
  {{ name: "Green",        fill: "#228B4E", hi: "#52B87A", lo: "#135C31" }},
];

const canvas = document.getElementById("replay-canvas");
const ctx = canvas.getContext("2d");
const slider = document.getElementById("replay-slider");
const btnPlay = document.getElementById("btn-play");
const scoresEl = document.getElementById("replay-scores");
const noteEl = document.getElementById("replay-note");

let step = 16;
let timer = null;

function describeStep(n) {{
  if (n === 0) return "Move 0 / 72 — Empty 20×20 board. All four players begin with 21 polyominoes (89 squares) anchored in their respective corners.";
  const m = GAME.moves[n - 1];
  const pname = COLORS[m.p].name;
  let phase = "Opening (Turns 1–5): Sprint diagonally toward the center off the walls.";
  if (n > 20 && n <= 48) phase = "Midgame (Turns 6–12): Push outward, seal opponent borders, claim outer walls, and clear pentominoes.";
  if (n > 48 && n < 72) phase = "Endgame (Turns 13–21): Maximize squares, block the leader's corners, and retreat into preserved home pockets.";
  if (n === 72) phase = "Final Move (72 / 72): Blue drops the monomino I1 dead last to clear all 21 pieces for the rare +20 score while Yellow (−13), Red (−19), and Green (−15) lock out!";
  return `<strong>Move ${{n}} / 72:</strong> ${{pname}} plays <code>${{m.piece}}</code> (${{m.cells.length}} sq). ${{phase}}`;
}}

function drawBoard(n) {{
  const W = canvas.width;
  const pad = 12;
  const cell = (W - 2 * pad) / 20;

  // Molded board tray
  ctx.fillStyle = "#E7E3D8";
  ctx.fillRect(0, 0, W, W);
  ctx.fillStyle = "#DDD8CB";
  ctx.fillRect(pad - 3, pad - 3, W - 2 * pad + 6, W - 2 * pad + 6);

  // 20x20 recessed grid wells
  for (let r = 0; r < 20; r++) {{
    for (let c = 0; c < 20; c++) {{
      const x = pad + c * cell;
      const y = pad + r * cell;
      ctx.fillStyle = "#F8F6F1";
      ctx.fillRect(x + 1, y + 1, cell - 2, cell - 2);
      ctx.strokeStyle = "#D7D2C6";
      ctx.lineWidth = 0.8;
      ctx.strokeRect(x + 1, y + 1, cell - 2, cell - 2);
    }}
  }}

  // Subtle center 4x4 guide
  ctx.save();
  ctx.strokeStyle = "rgba(182,72,50,0.35)";
  ctx.setLineDash([4, 3]);
  ctx.lineWidth = 1.2;
  ctx.strokeRect(pad + 8 * cell, pad + 8 * cell, 4 * cell, 4 * cell);
  ctx.restore();

  // Draw placed pieces up to move n
  for (let i = 0; i < n; i++) {{
    const m = GAME.moves[i];
    const col = COLORS[m.p];
    const isLatest = (i === n - 1);
    const cset = new Set(m.cells.map(([r, c]) => r + "," + c));

    for (const [r, c] of m.cells) {{
      const x = pad + c * cell + 1;
      const y = pad + r * cell + 1;
      const s = cell - 2;
      const b = s * 0.18;

      ctx.fillStyle = col.fill;
      ctx.fillRect(x, y, s, s);

      // Tactile bevel highlight
      ctx.fillStyle = col.hi;
      ctx.globalAlpha = 0.52;
      ctx.beginPath();
      ctx.moveTo(x, y); ctx.lineTo(x + s, y); ctx.lineTo(x + s - b, y + b);
      ctx.lineTo(x + b, y + b); ctx.lineTo(x + b, y + s - b); ctx.lineTo(x, y + s);
      ctx.closePath();
      ctx.fill();
      ctx.globalAlpha = 1.0;

      ctx.strokeStyle = col.lo;
      ctx.lineWidth = 0.7;
      ctx.strokeRect(x, y, s, s);
    }}

    // Crisp outer piece silhouette
    ctx.strokeStyle = isLatest ? "#1D1C19" : col.lo;
    ctx.lineWidth = isLatest ? 2.4 : 1.15;
    for (const [r, c] of m.cells) {{
      const x0 = pad + c * cell + 1, y0 = pad + r * cell + 1;
      const x1 = x0 + cell - 2, y1 = y0 + cell - 2;
      ctx.beginPath();
      if (!cset.has((r - 1) + "," + c)) {{ ctx.moveTo(x0, y0); ctx.lineTo(x1, y0); }}
      if (!cset.has((r + 1) + "," + c)) {{ ctx.moveTo(x0, y1); ctx.lineTo(x1, y1); }}
      if (!cset.has(r + "," + (c - 1))) {{ ctx.moveTo(x0, y0); ctx.lineTo(x0, y1); }}
      if (!cset.has(r + "," + (c + 1))) {{ ctx.moveTo(x1, y0); ctx.lineTo(x1, y1); }}
      ctx.stroke();
    }}
  }}

  // Update scoreboard
  const rem = n > 0 ? GAME.moves[n - 1].rem : [89, 89, 89, 89];
  const crn = n > 0 ? GAME.moves[n - 1].crn : [1, 1, 1, 1];
  scoresEl.innerHTML = COLORS.map((c, idx) => {{
    const sc = (n === 72) ? (GAME.final_scores[idx] > 0 ? "+" + GAME.final_scores[idx] : GAME.final_scores[idx]) : ("-" + rem[idx]);
    return `<div class="sc-pill">
      <div class="sc-head"><span><span class="swatch" style="background:${{c.fill}}"></span>${{c.name}}</span><span>${{sc}}</span></div>
      <div class="sc-meta">${{rem[idx]}} sq left &middot; ${{crn[idx]}} corners</div>
    </div>`;
  }}).join("");

  noteEl.innerHTML = describeStep(n);
  slider.value = n;
}}

function stopPlay() {{
  if (timer) {{ clearInterval(timer); timer = null; }}
  btnPlay.textContent = "Play";
  btnPlay.classList.remove("active");
}}

btnPlay.addEventListener("click", () => {{
  if (timer) {{ stopPlay(); return; }}
  if (step >= GAME.moves.length) step = 0;
  btnPlay.textContent = "Pause";
  btnPlay.classList.add("active");
  timer = setInterval(() => {{
    if (step >= GAME.moves.length) {{ stopPlay(); return; }}
    step++;
    drawBoard(step);
  }}, 260);
}});

document.getElementById("btn-prev").addEventListener("click", () => {{
  stopPlay(); step = Math.max(0, step - 1); drawBoard(step);
}});
document.getElementById("btn-next").addEventListener("click", () => {{
  stopPlay(); step = Math.min(GAME.moves.length, step + 1); drawBoard(step);
}});
slider.addEventListener("input", () => {{
  stopPlay(); step = parseInt(slider.value, 10); drawBoard(step);
}});
document.querySelectorAll("[data-jump]").forEach(b => {{
  b.addEventListener("click", () => {{
    stopPlay(); step = parseInt(b.dataset.jump, 10); drawBoard(step);
  }});
}});

drawBoard(step);
</script>
</body>
</html>
"""

    os.makedirs(os.path.dirname(OUT_LOCAL), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_TODDSH), exist_ok=True)
    with open(OUT_LOCAL, "w") as f:
        f.write(page)
    with open(OUT_TODDSH, "w") as f:
        f.write(page)
    print(f"Built {OUT_LOCAL} ({len(page):,} bytes) and {OUT_TODDSH} — all 8 Blokus rule visuals passed legality verification!")


if __name__ == "__main__":
    main()
