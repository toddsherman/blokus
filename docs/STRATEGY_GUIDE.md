# The Optimal 4-Player Blokus Strategy Guide

Distilled from **~2.49 million simulated standard 4-player Blokus games** (archetype tournaments, evolutionary phase optimization, causal feature ablations, piece telemetry, and tactical lookahead tests). Every rule below is empirically validated — our simplified human-playable implementation beats strong textbook human players at **40.9%** win rate (vs. 25% parity) and beats greedy/single-focus players at **48%–81%** win rate.

---

## The 8 Golden Rules (Ranked by Measured Impact)

| Priority | Strategic Rule | Empirical Evidence (Ablation / Study) |
| :---: | :--- | :--- |
| **1** | **Do a 1-Round Cut-Off Check Before Every Move** | **+25.1% WR** (50.1% vs. 3× Champions); triples All-21 clears |
| **2** | **Play Large Pieces First — Save Small Pieces for Last** | **−15.2% WR** if ignored; opening with `I2`/`I1` loses −17% to −20% WR |
| **3** | **Multiply Your Own Diagonal Corners Every Turn** | **−8.1% WR** if ignored; #1 single-focus archetype (`Corner_Maximizer`) |
| **4** | **Sprint Into the Center Immediately (Turns 1–5)** | **−7.6% WR** if ignored; stay off the outer walls early |
| **5** | **Directly Cover Opponents' Active Corners** | **−5.9% WR** if ignored; ramps up 6× from Opening to Endgame |
| **6** | **Crowd & Choke Squares Next to Opponent Corners** | **−4.8% WR** if ignored; denies room for their pentominoes |
| **7** | **Seal Borders Edge-to-Edge Against Opponents** | **−3.4% WR** if ignored; claims shared space without wasting own corners |
| **8** | **Shift Phases: Expand Outward Early, Clear Traps Mid, Retreat & Hunt Leader Late** | **−2.6% WR** each for wall/shape timing; **−1.8% WR** without phase shifts |

---

## Phase-by-Phase Playbook

### Phase 1: Opening (Turns 1–5) — *"Diagonal Sprint Through the Center"*

Your sole mission in the first 5 turns is to **project power into the center of the board** while spawning multiple diagonal expansion lanes — *not* to fill your own home corner!

- **Rule 1.1 — Open with a Diagonal-Branching Pentomino (Never a 1–3 Piece)**:
  - **Best Turn-1 Openers**: `W` (staircase — reaches inward and forks in both directions), `Z5`, `I5`, `X`, `U`, `Y`.
  - **Classic Champion 3-Move Opening**: **`W` (Turn 1) → `F` (Turn 2) → `X` (Turn 3) → `U` (Turn 4–5)**. This immediately drives straight into the center, clears `X` (the single hardest 3×3 shape) while the center is still open, and leaves branching corners facing all three opposing quadrants.
  - **Never Open With**: `I2` (5.4%–8.6% WR), `I1` (7.4%–14.7% WR), `I3` (14%–15% WR), or `V3` (15.6% WR). Small openings forfeit both central reach and your endgame survival tools.
- **Rule 1.2 — Drive Diagonally Outward, Stay OFF the Outer Walls**:
  - Every opening piece should step sharply toward `(9,9)–(10,10)`.
  - Avoid hugging the outer board edges (`wall_contact` is strictly negative in Turns 1–5): wall squares cut your available diagonal corners in half.
- **Rule 1.3 — Leave Your Home Quadrant Empty Behind You**:
  - Do *not* waste early turns neatly packing pieces behind your front line. That home space is your private endgame bank that opponents cannot easily reach.
- **Rule 1.4 — Ignore Blocking Unless It's Free**:
  - In Turns 1–5, building your own diagonal reach and corner count outweighs chasing opponents by >3:1. Only cover an opponent's corner if it lies naturally along your path into the center.

---

### Phase 2: Midgame (Turns 6–12) — *"Expand, Seal Borders, Clear Bulky Shapes"*

Now all four players meet in the middle of the board. This is where territory is partitioned and winners separate from the pack.

- **Rule 2.1 — Keep Pushing Outward Into Contested Space**:
  - Continue expanding outward (`reach_outward` remains at peak weight `+6.0` through Turn 12) to claim neutral and opponent-adjacent space *before* retreating to your own back quadrant.
- **Rule 2.2 — Protect Your Net Corner Count**:
  - Midgame is the one phase where self-blocking your own corners (`own_corners_lost`) is heavily punished. Avoid bridging two of your own branches together unless it seals off a huge private pocket or blocks a critical opponent spearhead.
- **Rule 2.3 — Clear All Remaining Pentominoes + Early Stranding Traps**:
  - Finish placing all 12 pentominoes by ~Turn 12 (`N`, `Y`, `T5`, `Z5`, `L5`, `V5`, `P`, `I5`).
  - **Watch the `O4` (2×2 Square) Trap!** Across 40,000 elite games, `O4` was the **#1 most stranded piece (74.8% unplaced overall; 54.8% even among winners!)**. Because `O4` needs an unbroken 2×2 void, **play `O4` proactively around Turns 10–13 whenever a clean 2×2 spot appears**, even ahead of more flexible 4-pieces (`L4`, `T4`, `Z4`).
  - **Watch Rigid Straight Bars (`I5`, `I4`, `I3`)**: Straight bars (`I3` stranded 56.6%, `I4` stranded 47.2%) are much harder to fit late than bent pieces (`L4`, `V3`). Look for clean straight lanes or outer-wall runs to dump them before the grid fragments.
- **Rule 2.4 — Shift Onto Walls & Seal Opponent Borders**:
  - Starting around Turn 6, `wall_contact` flips from negative to **positive**: running pieces into the outer edges now seals off side pockets as private territory.
  - Press orthogonally against opponent pieces (`opp_edge_contact`, worth +3.4% WR) and place squares adjacent to opponent corners (`opp_corner_choke`, worth +4.8% WR) so their remaining pentominoes cannot fit.
- **Rule 2.5 — Strictly Save `I1` (and `I2`)**:
  - Never spend `I1` (monomino) or `I2` (domino) in the midgame unless it is literally your only move preventing total lockout.

---

### Phase 3: Endgame (Turns 13–21) — *"Maximize Squares, Hunt the Leader, Retreat Home"*

Once the central board locks up, priorities invert sharply:

- **Rule 3.1 — Piece Size Dominates Above Everything Else**:
  - Weight on `piece_size` more than **doubles** (`+2.3 → +5.8`). Every unplaced square is `−1` point — prioritize fitting your largest remaining 4- and 3-square pieces (`O4`, `I4`, `T4`, `Z4`, `L4`, `I3`, `V3`) before spending `I2` or `I1`.
- **Rule 3.2 — Ruthlessly Hunt the Leading Opponent's Corners**:
  - Endgame blocking weight explodes by **6×**, and **leader-specific blocking spikes from ~0 to `+4.4`** (combined `+7.8` per leader corner covered!).
  - **Crucial 4-Player Rule**: Identify who has the *fewest remaining squares* (the current leader) among active opponents. Covering a 4th-place player's corner wastes your move and hands victory to 1st place; covering the *leader's* last 1–2 open corners directly steals the win.
  - **Never waste moves blocking an opponent who has already passed** (their corners are permanently dead).
- **Rule 3.3 — Retreat Into Your Preserved Home Pockets**:
  - `reach_outward` flips **negative** in the endgame! Once contested space dries up, pivot back into the safe home-quadrant pockets and perimeter niches you preserved during Turns 1–12 and cash in your remaining pieces unopposed.
- **Rule 3.4 — Keep Open Lifeline Corners Alive**:
  - Favor placements that leave at least one corner opening into empty 3×3 space (`open_corner_quality` rises to `+1.2` in the endgame) so a single opponent piece cannot end your game.
- **Rule 3.5 — Finish with `I2` Penultimate and `I1` Dead Last**:
  - Winners place `I2` around Turn 18–20 and hold `I1` for their final turn (Turn 21 if clearing all pieces, capturing `+15` completion + `+5` monomino-last = **`+20` total**). Even when you can't clear all 21 pieces, `I1` fits into any single surviving diagonal square (`0.00%` unplaced rate across 40,000 elite games!).

---

## The Single Biggest Human Edge: The 1-Round Tactical Check (+25% WR)

Our simulation proved that even a fully optimized 39-weight heuristic gets crushed (**50.1% vs. 25% parity**) by the exact same heuristic equipped with a simple **1-round opponent-reply check**. Humans can replicate this exact advantage in 5–10 seconds per turn:

Before setting down your top candidate piece, scan your **2–3 best moves** and ask:
1. **"Does this leave me with only ONE active corner (a single point of failure)?"** If so, check whether any opponent has a corner within 1–4 squares that can immediately cover it on their very next turn. If they can, pick the alternative move that opens **two separated corners** instead.
2. **"Am I opening a race for a big private pocket?"** If an opponent can seal off a large empty region on their next turn, place the sealing piece *this* turn — even if it's a slightly smaller piece — because locking in a 15-square private pocket guarantees placing 3–4 more pieces later.
3. **"Can I kill an opponent's *last* remaining corner?"** Ending the leader's game 2–3 turns early is worth 8–12 points of net swing — far more than 1 extra square on your own piece.

---

## Piece Deployment Tier List (When to Play All 21 Pieces)

| Window | Pieces | Why |
| :--- | :--- | :--- |
| **Turns 1–5 (Opening)** | `W`, `F`, `X`, `U`, `Y` *(or `Z5`)* | Maximum diagonal reach into center + multiple branching corners + clears `X` early |
| **Turns 6–10 (Early Midgame)** | `N`, `T5`, `Z5`, `L5`, `V5`, `P` | Cleans out all remaining 5-square pentominoes while board still has open pockets |
| **Turns 10–13 (Trap Window)** | **`I5`, `O4`, `I4`** | **Priority trap-clearing**: play `O4` (75% stranding risk!) and long straight bars (`I5`, `I4`) before pockets fragment |
| **Turns 13–16 (Early Endgame)** | `Z4`, `T4`, `L4`, **`I3`** | Clear remaining tetrominoes and rigid 3-bar (`I3`, 57% stranding risk) |
| **Turns 16–20 (Late Endgame)** | `V3`, `I2` | Nimble 3- and 2-square pieces squeeze into tight cracks |
| **Turn 21 / Final Move** | **`I1`** | Always last — 100% placeable on any single open corner + triggers `+5` bonus on full clear |

---

## Turn-Order Adjustments (Seat 1 vs. Seat 4)

Our 120,000-game seat-order audit proved that **Seat 1 holds a +11% to +18% win-rate advantage** in passive games, which drops to just **+2.5%** when players block effectively:

- **If you go 1st or 2nd**: Play aggressively into the center (`W → F → X`) to seize central corridors first; expect later players to target you once you look like the leader, so keep *two* separated escape lanes back toward your home quadrant.
- **If you go 3rd or 4th**: Do *not* play passively! Because earlier seats arrive at the center 1 ply ahead of you, use your reactive timing to **cut across the Seat 1/2 leader's front corners** and claim the uncontested flank adjacent to whichever neighbor over-extended into the center.

---

## Table-Side Quick Reference Card

1. **Turns 1–5**: Big branching pentominoes (`W, F, X, U`) diagonally into the center; stay off walls; leave home corner empty.
2. **Turns 6–12**: Keep pushing outward; guard your net corners; finish all pentominoes; dump **`O4` (2×2)** and straight bars (**`I5`, `I4`, `I3`**) early; hug opponent edges & choke their corners.
3. **Turns 13–21**: Largest piece that fits; **block the 1st-place leader's corners**; ignore passed players; retreat home to cash in private pockets; play **`I2` second-to-last and `I1` dead last**.
4. **Every Turn**: Never rely on a single exposed corner that an opponent can immediately cover on the next turn.
