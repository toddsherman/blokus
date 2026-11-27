# Standard 4-Player Blokus Rules Specification

This document defines the exact rule set enforced by the simulator.

## Board & Players
- **Board**: 20 × 20 square grid (400 cells, coordinates `(0, 0)` through `(19, 19)`).
- **Players**: 4 players (Blue, Yellow, Red, Green), acting in fixed cyclic turn order (`P0 → P1 → P2 → P3 → P0 ...`).
- **Seat Randomization**: In experiments, strategies are systematically rotated across all 4 seat positions (`4! = 24` permutations or uniform random permutations) so turn-order advantage does not bias strategy rankings.

## Piece Set (21 Polyominoes, 89 Squares per Player)
Each player begins with one copy of each free polyomino of size 1 to 5:

| Size | Count | Total Squares | Pieces (Standard Names) |
| :--- | :---: | :---: | :--- |
| 1 (Monomino) | 1 | 1 | `I1` |
| 2 (Domino) | 1 | 2 | `I2` |
| 3 (Trominoes) | 2 | 6 | `I3`, `V3` |
| 4 (Tetrominoes) | 5 | 20 | `I4`, `O4`, `T4`, `L4`, `Z4` |
| 5 (Pentominoes) | 12 | 60 | `F`, `I5`, `L5`, `N`, `P`, `T5`, `U`, `V5`, `W`, `X`, `Y`, `Z5` |
| **Total** | **21** | **89** | |

Pieces may be freely rotated in 90° increments and reflected (up to 8 distinct symmetries per piece; deduplicated per piece for fast move generation).

## Placement Rules
- **Opening Move**: Each player's first piece must cover their assigned board corner:
  - Player 0 (Blue): `(0, 0)`
  - Player 1 (Yellow): `(0, 19)`
  - Player 2 (Red): `(19, 19)`
  - Player 3 (Green): `(19, 0)`
- **Subsequent Moves**:
  - Every cell of the placed piece must lie within the 20 × 20 board and be currently unoccupied.
  - At least one cell of the placed piece must be diagonally adjacent (`(±1, ±1)`) to at least one cell already occupied by **the same player**.
  - No cell of the placed piece may be orthogonally adjacent (`(±1, 0)` or `(0, ±1)`) to any cell already occupied by **the same player**.
  - Orthogonal and diagonal contact with **opponents'** pieces is unrestricted.
- **Passing**:
  - A player with at least one legal move must play (voluntary passing is not allowed).
  - A player with no legal moves passes for the remainder of the game (since subsequent opponent placements only consume empty squares and can never restore a legal move).

## End of Game & Scoring
The game ends when none of the 4 players has a legal move remaining.

- **Base Score**: `-1` point for each square remaining in the player's unplaced pieces (maximum base score is `0`).
- **Completion Bonus**: `+15` points if the player placed all 21 pieces.
- **Monomino-Last Bonus**: Additional `+5` points (`+20` total) if the player placed all 21 pieces **and** the 1-square monomino (`I1`) was their final move.
- **Winner**: Highest score wins. In simulation metrics, `k`-way ties for 1st place award `1/k` win credit (and outright vs. tied wins are tracked separately).
