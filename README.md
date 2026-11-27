# 2.5 Million Games of Blokus: What Actually Wins

**Interactive Webpage & Visual Strategy Guide:** [https://www.todd.sh/blokus](https://www.todd.sh/blokus)

A simulation-driven research project (**~2.49 million standard 4-player Blokus games**) built with a verified bitboard C++17 engine to discover, benchmark, ablate, and codify the best human-playable strategy for 4-player Blokus.

## Key Findings

- **1-Round Mental Cut-Off Check (+25.1% WR):** Checking whether an opponent can immediately cover your sole active corner next turn pushed win rate to **50.1%** against three evolved champions and tripled full 21-piece clears.
- **Phase Inversions:** Two independent evolutionary runs (~1.29M games) converged on sharp phase sign-flips — push diagonally outward off the outer walls in Turns 1–5 (`W → F → X → U`), seal opponent borders and claim walls in Turns 6–12, then **retreat back into preserved home pockets** while aggressively hunting the **1st-place leader's corners** in Turns 13–21.
- **Hidden Stranding Traps:** Across 40,000 elite mirror games, **`O4` (2×2 square) went unplaced 74.8% of the time**, followed by rigid straight bars **`I3` (56.6%)** and **`I4` (47.2%)**. Clear `O4` and straight bars proactively around Turns 10–13.
- **Validated Human Rules:** Our simplified rounded-rule `Human_Rulebook_v2` achieved **40.9% WR** against three strong textbook `Balanced_Human` opponents (parity = 25.0%) and **48%–81% WR** against all other archetypes.

## Project Documentation

- [**Strategy Guide (The 8 Winning Rules)**](docs/STRATEGY_GUIDE.md) — Complete human-playable strategy, phase-by-phase playbook, piece tier list, and quick-reference card
- [**Simulation Results**](docs/RESULTS.md) — Full quantitative tables with 95% confidence intervals across ~2.49M games
- [Chat Log](docs/CHAT_LOG.md) — Chronological record of conversation prompts, decisions, experiments, and milestones
- [Decisions](docs/DECISIONS.md) — Log of architectural, rules, methodology, and publishing decisions (`DEC-001`–`DEC-008`)
- [Open Questions](docs/OPEN_QUESTIONS.md) — Resolved scoping decisions and empirically answered research hypotheses (`RQ-001`–`RQ-006`)
- [Standard Blokus Rules](docs/RULES.md) — Formal 4-player Blokus rules specification
- [Methodology](docs/METHODOLOGY.md) — Bitboard engine architecture, 13-feature × 3-phase model, and experimental design

## Repository Structure

- `src/blokus.hpp` — Verified row-bitboard C++17 Blokus engine (21 polyominoes, 91 unique orientations, brute-force equivalence verifier)
- `src/strategies.hpp` — 13-feature × 3-phase bitboard evaluator, 12 named archetypes, and 1-round tactical lookahead
- `src/experiments.cpp` — Multi-threaded tournament, evolutionary search, ablation, seat-order, opening, rulebook, and game-export CLI
- `scripts/analyze.py` — Statistical analysis and Markdown summary generator
- `scripts/build_webpage.py` — Generates the self-contained interactive webpage (`web/index.html`) with legality-verified Blokus board SVGs
- `data/` — Raw CSV/JSON simulation datasets, evolved weights, and real `+20` sample game replay (`sample_game.json`)
- `web/index.html` — Self-contained interactive visual explainer served at [todd.sh/blokus](https://www.todd.sh/blokus)

## Reproducing Simulations & Webpage

```bash
mkdir -p bin data
g++ -O3 -std=c++17 -pthread -Wall -Wextra src/experiments.cpp -o bin/blokus_sim
./bin/blokus_sim --test
./bin/blokus_sim --stage1 120000
./bin/blokus_sim --stage2 70 40 240
./bin/blokus_sim --stage2_v2 35 32 480
./bin/blokus_sim --stage3
./bin/blokus_sim --seatcheck
./bin/blokus_sim --rulebook data/human_rulebook.txt
./bin/blokus_sim --export-game
python3 scripts/analyze.py
python3 scripts/build_webpage.py
```
