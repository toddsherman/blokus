# Simulation & Strategy Discovery Methodology

## 1. Engine Architecture (`src/blokus_engine.hpp` & `src/main.cpp`)
- **Row-Bitboard State Representation**: Each 20-column row of the 20×20 board is stored in the low 20 bits of a `uint32_t`.
  - `all_occ[20]`: union of all players' occupied cells.
  - `p_occ[4][20]`: occupied cells per player.
  - `p_blocked[4][20]`: cells illegal for player `p` (occupied by any player OR orthogonally adjacent to player `p`).
  - `p_corners[4][20]`: valid diagonal anchor cells for player `p` (diagonally adjacent to `p_occ[p]` and not in `p_blocked[p]`; initialized to player `p`'s corner on turn 0).
- **Precomputed Polyomino Library**: All 21 free polyominoes (89 squares) expanded into all 91 unique fixed orientations, with precomputed cell masks, orthogonal-exclusion masks, diagonal-corner masks, bounding boxes, and center/corner metadata.
- **Correctness Verification Suite**: Automated unit tests verifying:
  - Exact polyomino counts (21 pieces, 89 squares, 91 fixed orientations), 4-connectivity, and pairwise non-isomorphism.
  - Exhaustive move-generator equivalence against an independent brute-force 20×20 rule checker across 200 full random 4-player games (over 12,000 board states).
  - Exact official scoring (`-1` per unplaced square, `+15` completion bonus, `+5` monomino-last bonus).

## 2. Human-Interpretable Strategic Features
Every candidate move is evaluated by fast bitboard features grouped across three game phases:
- **Opening** (`pieces_placed < 5`, turns 1–5)
- **Midgame** (`5 <= pieces_placed < 12`, turns 6–12)
- **Endgame** (`pieces_placed >= 12`, turns 13–21)

Features computed per move:
1. `piece_size`: Number of squares in the placed piece (1–5).
2. `save_monomino`: Indicator (`1` if piece is `I1` and not the last piece remaining).
3. `awkwardness`: Structural difficulty of placing the piece later (bounding-box span / symmetry / compactness penalty for `X`, `V5`, `W`, `T5`, `I5`, `F`, `Z5`, `U`, etc.).
4. `own_corners_gained`: Number of brand-new valid own diagonal corners created by the placement.
5. `own_corners_lost`: Number of existing own diagonal corners consumed or self-blocked by the placement.
6. `open_corner_quality`: Number of newly created own corners surrounded by open empty space (low local congestion).
7. `opp_corners_blocked`: Number of opponents' active diagonal corners directly covered by this placement.
8. `leader_corners_blocked`: Subset of `opp_corners_blocked` belonging to the currently leading opponent(s).
9. `opp_corner_choke`: Number of squares placed orthogonally adjacent to opponents' active corners (crowding their expansion).
10. `center_proximity`: Mean closeness of placed cells to the board center `(9.5, 9.5)`.
11. `reach_outward`: Mean distance pushed outward from the player's own starting corner.
12. `wall_contact`: Number of placed cells touching the outer perimeter of the 20×20 board.
13. `opp_edge_contact`: Number of orthogonal edges shared with opponent pieces (border sealing / space denial).

*(Total: 13 features × 3 phases = 39 interpretable parameters.)*

## 3. Experimental Pipeline
- **Stage 1 — Archetype Benchmark Tournament**: 12 distinct human-playable strategies tested across 60,000+ 4-player games with balanced seat assignments, measuring win rate, official score, rank, completion rate, and seat-order bias.
- **Stage 2 — Evolutionary Optimization (CMA-style / Elitist ES + League Evaluation)**: Evolve a population of 39-parameter phase-aware strategies against a rotating Hall-of-Fame + strong archetype league + self-play pool over 100+ generations (hundreds of thousands of simulated games) using 10 parallel threads.
- **Stage 3 — Validation, Ablation & Human Rulebook Distillation**:
  - **Head-to-Head League**: Benchmark the Evolved Champion vs. all archetypes AND vs. a 2-ply / tactical lookahead bot (which simulates top candidate moves + opponents' best immediate replies).
  - **Single-Feature Ablation**: Zero out each strategic principle (overall and by phase) across 20,000+ games each to quantify exact win-rate impact.
  - **Opening & Piece-Order Telemetry**: Record per-piece average play turn, Turn-1 piece win rates, and monomino-last bonus rates across 50,000+ elite games.
  - **Human Rulebook Bot**: Translate the discovered weights into a concise, memorizable set of human priority rules and benchmark it head-to-head against both the Evolved Champion and all archetypes.
