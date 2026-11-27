# Open Questions

Tracks unresolved design, modeling, and experimental questions. Once answered, items move to **Resolved** and corresponding entries are added to [DECISIONS.md](DECISIONS.md) or [RESULTS.md](RESULTS.md).

---

## Active Questions

*(All initial scoping questions and empirical research questions have been resolved! Optional future follow-up directions are listed below.)*

### Optional Next Directions
- **FQ-001**: Should we explore **2-player Blokus Duo (14×14 board)** or **2-player 4-color Blokus** (each player controls 2 colors) to compare optimal strategy differences?
- **FQ-002**: Should we train a **neural / MCTS (Monte Carlo Tree Search)** superhuman Blokus AI and extract opening book tables for specific opponent responses?
- **FQ-003**: Should we build an interactive CLI or web visualizer to replay simulated champion games move-by-move?

---

## Resolved Questions

### Project Scoping Decisions
- **OQ-001** *(Resolved 2026-11-26 → [DEC-003](DECISIONS.md))*: Selected **Option a** — Hybrid (Archetype Benchmark + Evolutionary Heuristic Optimization + Lookahead & Rulebook Validation).
- **OQ-002** *(Resolved 2026-11-26 → [DEC-004](DECISIONS.md))*: Selected **Option a** — Multi-metric objective (Win Rate primary; Average Score, Rank, Completion Rate, and Seat Order secondary).
- **OQ-003** *(Resolved 2026-11-26 → [DEC-005](DECISIONS.md))*: Selected **Option a** — Multi-threaded C++17 engine + Python analysis scripts.

### Empirical Research Questions (Answered via ~2.49M Simulated Games)
- **RQ-001 (Turn-Order Advantage)**: Answered in [RESULTS.md §5](RESULTS.md#5-stage-3b-seat-order-dynamics-120000-mirror-games). Seat 1 holds a **+11% to +18%** win-rate advantage over Seat 4 in non-blocking play (`Center_Rush`: 34.1% vs. 16.5%), but active blocking & leader-hunting shrinks this to **+2.5%** (`Balanced_Human`: 26.7% vs. 24.2%).
- **RQ-002 (Optimal Turn-1 Opening Pieces)**: Answered in [RESULTS.md §6](RESULTS.md#turn-1-opening-piece-study-42000-games-per-champion-run). Diagonal-branching pentominoes (`W`, `Z5`, `I5`, `X`, `U`, `Y`) dominate (25%–29.5% WR), with signature sequence `W → F → X → U`. Opening with `I2` (5.4%–8.6%) or `I1` (7.4%–14.7%) is catastrophic.
- **RQ-003 (Own Corners vs. Blocking Across Phases)**: Answered in [RESULTS.md §3 & §7](RESULTS.md#3-stage-2-evolutionary-optimization-129-million-games). Own expansion & center control dominate Opening/Midgame (`+1.8` own corners vs. `+0.6` opp blocking in Opening), while blocking ramps 6× into the Endgame (`+3.4` general + `+4.4` leader).
- **RQ-004 (Leader-Hunting vs. Indiscriminate Blocking)**: Answered in [RESULTS.md §2 & §3](RESULTS.md#2-stage-1-archetype-benchmark-tournament-120000-games). `Leader_Hunter` beat `Aggressive_Blocker` in Stage 1 (+1.04% WR over 80k games), and both evolutionary runs independently spiked `leader_corners_blocked` from ~0 in Opening to **+4.41** in Endgame.
- **RQ-005 (Saving `I1` & Avoiding Stranding Traps)**: Answered in [RESULTS.md §6](RESULTS.md#piece-play-order--stranding-rates-40000-elite-champion-mirror-games). Winners hold `I1` until Turn 19.2 (0.00% unplaced) and `I2` until Turn 18.0. Meanwhile, **`O4` (74.8% unplaced)**, **`I3` (56.6%)**, and **`I4` (47.2%)** are hidden stranding traps that should be cleared earlier.
- **RQ-006 (Human Rulebook vs. Evolved Champion & Lookahead)**: Answered in [RESULTS.md §8 & §9](RESULTS.md#9-stage-3f-distilled-human-rulebook-validation-112000-games). Our concise `Human_Rulebook_v2` matched or slightly beat Champion v2 against all 6 human archetypes (**40.87%** vs. 3× `Balanced_Human`), while 1-round tactical lookahead added a massive **+25.1% WR** (`50.10%` vs. 3× Champions).
