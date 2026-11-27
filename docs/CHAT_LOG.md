# Chat Log

A structured chronological record of this conversation, capturing user requests, decisions, open questions, implementation milestones, and findings.

---

## Session 1 — 2026-11-26

### Turn 1 — User Request & Documentation Initialization
- **User Request**: Maintain Markdown records for decisions, open questions, and chat history; run many standard 4-player Blokus simulations; identify and detail the rules for the best strategy.
- **Actions**: Inspected workspace (`/Users/toddsherman/Projects/blockus`, 10 CPU cores, `g++`, `python3`, `node`), initialized `README.md`, `docs/CHAT_LOG.md`, `docs/DECISIONS.md`, `docs/OPEN_QUESTIONS.md`, `docs/RULES.md`, and posed `OQ-001`–`OQ-003`.

### Turn 2 — Scoping Decisions Confirmed & Engine Built
- **User Selection**: `1a` (Hybrid methodology), `2a` (Multi-metric with Win Rate primary), `3a` (Multi-threaded C++17 engine + Python analysis).
- **Actions**:
  - Logged `DEC-003`–`DEC-005`, resolved `OQ-001`–`OQ-003`, wrote `docs/METHODOLOGY.md`.
  - Built bitboard C++17 Blokus engine (`src/blokus.hpp`, `src/strategies.hpp`, `src/experiments.cpp`) and Python analysis suite (`scripts/analyze.py`).
  - Passed full verification suite: 21 polyominoes (89 squares, 91 unique fixed orientations), official scoring, and 100% move-generator equivalence against brute force across 12,735 board states (2,081,082 legal moves) at ~2,907–4,960 games/sec across 10 cores.

### Stage 1–3 Simulation Milestones (~2.49 Million Total Games)
- **Stage 1 (120,000 games)**: Benchmarked 12 human archetypes. `Balanced_Human` led at **62.04% WR**, followed by `Corner_Maximizer` (39.05%), `Center_Rush` (37.24%), and `Leader_Hunter` (28.60% > `Aggressive_Blocker` 27.56%).
- **Stage 2 v1 (702,000 games)**: Evolved 39 phase-aware weights across 70 generations, hitting ~38.8% WR vs. 3× `Balanced_Human` and revealing phase sign-flips (outward reach early → home retreat late; off walls early → on walls mid/late; leader-hunting spike in endgame).
- **Stage 3 v1 Diagnostics (365,000 games) + Seat Audit (120,000 games)**: Caught noisy minor weights in v1, proved Seat 1 holds a +11%–18% edge in passive games that shrinks to +2.5% under strong blocking, and showed 1-round lookahead jumps WR to 46.1%.
- **Stage 2 v2 High-Precision Refinement (585,600 games)**: Re-evolved with 480 games/eval, L2 shrinkage, and elite-heavy self-play; independently reproduced all key phase laws.
- **Stage 3 v2 Final Validation (365,000 games) + Human Rulebook Validation (224,000 games)**:
  - `Evolved_Champion` dominated the Grand League (**62.42% WR**, −4.83 avg score, 17.02% All-21).
  - Ablations quantified exact causal importance: Piece Size (−15.2%), Own Corners Gained (−8.1%), Center Proximity (−7.6%), Opponent Corners Blocked (−5.9%), Opponent Corner Choke (−4.8%), Border Sealing (−3.4%), Wall/Shape Timing (−2.6%), Phase Adaptation (−1.8%).
  - Piece telemetry uncovered the **`O4` (74.8% unplaced)** and straight-bar (**`I3` 56.6%**, **`I4` 47.2%**) stranding traps alongside the signature **`W → F → X → U`** opening.
  - 1-round tactical lookahead scored **50.10% WR** vs. 3× Champions (+25.1% over parity).
  - Distilled `Human_Rulebook_v2` achieved **40.87% WR** vs. 3× `Balanced_Human` and **48%–81% WR** vs. all other human archetypes.

### Final Deliverables Authored
- Published [RESULTS.md](RESULTS.md) (full quantitative report with 95% CIs).
- Published [STRATEGY_GUIDE.md](STRATEGY_GUIDE.md) (complete human-playable rules, phase playbook, piece tier list, and quick-reference card).
- Updated [DECISIONS.md](DECISIONS.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md), [CHAT_LOG.md](CHAT_LOG.md), and [README.md](../README.md).

### Turn 3 — Public GitHub Repo & `https://www.todd.sh/blokus` Webpage
- **User Request**: Create a webpage at `https://www.todd.sh/blokus`, open a new public GitHub repository, explain what we did and what we learned, and generate Blokus-authentic visuals explaining each rule.
- **Actions**:
  - Inspected `/Users/toddsherman/Projects/todd.sh` design system (`project-page-design-system.md`, `thumbnail-art-direction.md`, `next.config.ts`, `app/projects.ts`).
  - Exported a real simulated `+20` Champion game (`data/sample_game.json`, Seed #1309, 72 moves) for an interactive 20×20 Canvas board replay.
  - Built `scripts/build_webpage.py` to generate a self-contained editorial webpage (`web/index.html` and `todd.sh/public/blokus/index.html`) featuring authentic recessed-grid, beveled translucent-tile Blokus SVG visuals for all 8 rules (100% programmatically verified legal), an interactive 21-piece stranding & deployment map, Grand League / Ablation / Phase Heatmap / Seat-Order charts, and a table-side cheat sheet.
  - Generated the unified editorial 16:10 homepage thumbnail (`todd.sh/public/project-previews/blokus-palette.webp`, 1586×992) and added Blokus to `todd.sh/app/projects.ts`.
  - Verified `npm run build` in `todd.sh`, created & pushed public repo `https://github.com/toddsherman/blokus`, and pushed `todd.sh` to deploy `https://www.todd.sh/blokus`.

### Turn 4 — Animated Step-by-Step Rule Visuals & Warm Palette Refinement
- **User Request**: Animate the rules to show the progression of placing pieces so they are easy to follow, while preserving the warm editorial color palette of the page.
- **Actions**:
  - Harmonized card surfaces (`#FAF8F3`), molded board wells (`#E6E0D3` / `#F7F4ED`), and all four Blokus tile pigments (`#31566B` Deep Blue, `#C4943D` Warm Ochre, `#B64832` Signal Red, `#466E53` Sage Green) directly with `todd.sh`'s warm Paper foundation palette.
  - Replaced static rule SVGs with 8 synchronized step-by-step Retina Canvas animations (41 frames total, 100% programmatically verified legal under standard Blokus rules) with tactile drop-in tile physics, pulsing corner diamonds, live step captions, step pills, Play/Pause/Prev/Next controls, and scroll-triggered playback.
  - Reduced self-contained page size from 714 KB to 162 KB, verified `next build`, and pushed updates to both `toddsherman/blokus` and `toddsherman/todd.sh`.

### Turn 5 — Dark Cheat-Sheet Contrast Fix & 1080p Narrated Strategy Video
- **User Requests**:
  - Fixed white-on-white `<code>` pills inside the dark `.cheatsheet` card on `https://www.todd.sh/blokus` (warm gold `#DFB668` on translucent dark pills) and redeployed live.
  - Generated a 1920×1080 @ 30fps narrated explainer video (`video/blokus_optimal_strategy.mp4`, 3:04, 6.9 MB) with neural voiceover (`en-US-AndrewNeural`), synced subtitles, and animated warm-palette Blokus visuals covering every rule, the `W → F → X → U` opener, the `O4` stranding trap, leader-hunting, and the `+20` endgame finish.
- **Actions**: Authored `scripts/generate_voiceover.py` and `scripts/render_video.mjs`, visually inspected 6 rendered frames across the MP4, fixed a minor title/card spacing touch on Scene 7 and legend spacing on Scene 1, logged `DEC-010`, and embedded the 1080p video (`blokus-strategy.mp4` + WebP poster) at the top of `https://www.todd.sh/blokus`.

### Turn 6 — Duplicate-Piece Audit & Strict Verification
- **User Request**: Double-check all visual examples for duplicate pieces.
- **Actions**:
  - Audited every example board in `scripts/build_webpage.py` and `scripts/render_video.mjs` against all 21 canonical polyominoes.
  - Found and fixed two duplicate-piece setups plus one label mismatch: in Rule 1 (Cut-Off Check), changed Green's upper `L4` to `U` (`[[0,3],[0,4],[1,3],[2,3],[2,4]]`) and fixed Red's reply label `L4 → Z4`; in Rule 5 (Hunt the Leader), changed Blue's starting `T4` to `F` (`[[0,0],[0,1],[1,1],[1,2],[2,1]]`).
  - Upgraded `verify_board_frame()` permanently to assert valid polyominoes, zero duplicate pieces per player, exact shape labels, and legal Blokus placement across all 41 animated frames.
  - Rebuilt `/blokus`, re-rendered the 1080p video, verified `next build`, and pushed both `toddsherman/todd.sh` and `toddsherman/blokus`.
