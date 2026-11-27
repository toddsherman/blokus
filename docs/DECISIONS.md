# Decisions Log

Tracks all confirmed project decisions, rationale, and superseding changes.

---

## DEC-001: Standard 4-Player Blokus Rules
- **Date**: 2026-11-26
- **Status**: Confirmed
- **Decision**: Simulate standard 4-player Blokus on a 20×20 board with all 21 canonical polyominoes (89 squares per player), standard corner-to-corner / no-own-edge placement rules, permanent passing when no legal moves remain, and official scoring (`-1` per unplaced square, `+15` for placing all 21 pieces, `+5` additional bonus if the monomino is placed last).
- **Rationale**: Explicitly requested by user ("Assume 4 players and all the standard rules"). Full specification in [RULES.md](RULES.md).

## DEC-002: Markdown Documentation Structure
- **Date**: 2026-11-26
- **Status**: Confirmed
- **Decision**: Store project records under `docs/` (`CHAT_LOG.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`, `RULES.md`, `METHODOLOGY.md`, `RESULTS.md`, `STRATEGY_GUIDE.md`) indexed from root `README.md`.
- **Rationale**: Keeps the workspace root clean alongside C++ source, compiled binaries, and CSV/JSON datasets while preserving a full chronological record.

## DEC-003: Hybrid Strategy Discovery Methodology (Resolves OQ-001)
- **Date**: 2026-11-26
- **Status**: Confirmed (User selected `1a`)
- **Decision**: Use a multi-stage hybrid discovery pipeline:
  1. Benchmark 12 named human-playable strategy archetypes.
  2. Run multi-threaded evolutionary optimization over phase-aware (Opening / Midgame / Endgame) human-interpretable strategic features.
  3. Validate the evolved champion via single-feature ablations, tactical lookahead benchmarks, piece-ordering telemetry, and a distilled Human Rulebook Bot.
- **Rationale**: Combines interpretable baselines with large-scale optimization and directly translates quantitative weights into clear strategic rules.

## DEC-004: Multi-Metric Evaluation Objective (Resolves OQ-002)
- **Date**: 2026-11-26
- **Status**: Confirmed (User selected `2a`)
- **Decision**: Optimize primarily for 4-player 1st-place Win Rate (splitting exact `k`-way ties as `1/k` win credit), while also recording mean official score, average finish rank (1st–4th), all-pieces completion rate, monomino-last bonus rate, outright vs. tied wins, and turn-order (seat 1–4) fairness.
- **Rationale**: Win rate reflects true Blokus victory conditions while secondary metrics expose margins, bonuses, and seating bias.

## DEC-005: Multi-Threaded C++17 Simulator + Python Analysis (Resolves OQ-003)
- **Date**: 2026-11-26
- **Status**: Confirmed (User selected `3a`)
- **Decision**: Implement a bitboard-accelerated C++17 simulation engine compiled with `g++ -O3 -std=c++17 -pthread` utilizing all 10 CPU cores, exporting CSV/JSON data analyzed via Python 3 scripts.
- **Rationale**: Achieved 2,900–4,960 full 4-player games/sec, enabling ~2.49 million simulated games in minutes.

## DEC-006: Second-Round High-Precision Self-Play Refinement (Champion v2)
- **Date**: 2026-11-26
- **Status**: Confirmed & Executed
- **Decision**: Following Stage 3 v1 ablations (which showed noisy minor weights from 240-game evaluations), ran a high-precision Stage 2 v2 self-play refinement (35 gens × 32 pop × 480 games/eval, L2 shrinkage, elite-heavy league) plus a 120,000-game seat-order mirror audit.
- **Rationale**: Eliminated Monte Carlo overfitting, confirmed that both independent evolutionary runs converged to identical phase-switching laws, and produced a cleaner Champion v2 where 10 of 13 features + phase adaptation all showed positive causal ablation value.

## DEC-007: Distilled Human Rulebook Validation
- **Date**: 2026-11-26
- **Status**: Confirmed & Executed
- **Decision**: Translated Champion v2's 39 weights into a simple rounded-weight `Human_Rulebook_v2` policy (`data/human_rulebook.txt`) and validated it across 112,000 1v3 games against strong human archetypes.
- **Rationale**: Proved that humans applying the concise rules in [STRATEGY_GUIDE.md](STRATEGY_GUIDE.md) capture 100%+ of Champion v2's edge against all human archetypes (40.87% WR vs. 3× `Balanced_Human`).

## DEC-008: Public GitHub Repository & Interactive Webpage at `https://www.todd.sh/blokus`
- **Date**: 2026-11-26
- **Status**: Confirmed & Executed (per user request)
- **Decision**:
  - Publish this project as a new public GitHub repository (`https://github.com/toddsherman/blokus`).
  - Publish a self-contained interactive visual explainer under `todd.sh/public/blokus/index.html` (auto-routed to `https://www.todd.sh/blokus` via `next.config.ts`) plus an editorial 16:10 WebP homepage card (`public/project-previews/blokus-palette.webp`) listed in `todd.sh/app/projects.ts`.
  - Generate all 8 rule visuals programmatically in `scripts/build_webpage.py` as authentic beveled-tile Blokus boards with automated legality verification, paired with an interactive 20×20 Canvas replay of real simulated `+20` game `Seed #1309`.
- **Rationale**: Matches `todd.sh`'s exact editorial design system (`docs/project-page-design-system.md` & `docs/thumbnail-art-direction.md`) while keeping every rule diagram visually faithful to physical Blokus and guaranteed 100% rules-legal.

## DEC-009: Animated Step-by-Step Rule Progressions & Warm-Harmonized Blokus Palette
- **Date**: 2026-11-26
- **Status**: Confirmed & Executed (per user request)
- **Decision**: Upgraded all 8 rule visuals to interactive, auto-playing step-by-step Retina Canvas animations (41 programmatically legality-verified frames total) with tactile piece drop-in physics, pulsing diagonal corner diamonds (`◆`), cut-off `✕` animations, clickable step pills, Play/Pause/Prev/Next controls, and `prefers-reduced-motion` support. Harmonized all board surfaces (`#FAF8F3`, `#F7F4ED`, `#E6E0D3`) and 4-player Blokus tiles (`#31566B` Deep Blue, `#C4943D` Warm Ochre, `#B64832` Signal Red, `#466E53` Warm Sage Green) directly into `todd.sh`'s warm Paper palette.
- **Rationale**: Makes the causal progression of each rule (setup → move → opponent reply / corner count shift → payoff) effortless to follow while keeping the entire page visually cohesive and cutting page size from 714 KB to 162 KB.

## DEC-010: Narrated 1080p Blokus Strategy Explainer Video
- **Date**: 2026-11-26
- **Status**: Confirmed & Executed (per user request)
- **Decision**: Built a reproducible 1920×1080 @ 30fps narrated MP4 explainer (`video/blokus_optimal_strategy.mp4`, ~3:04, 6.9 MB) using `edge-tts` (`en-US-AndrewNeural`) voiceover (`scripts/generate_voiceover.py`) synchronized to programmatic SVG→RGB24 board animations (`scripts/render_video.mjs`) piped into `ffmpeg` H.264/AAC.
- **Rationale**: Programmatic rendering guarantees 100% Blokus-legal polyomino shapes, crisp editorial typography, exact warm-palette visual alignment, and tight audio-to-animation sync (avoiding the shape/grid hallucinations of raw generative video models).
