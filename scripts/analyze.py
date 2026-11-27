#!/usr/bin/env python3
"""
Statistical analysis & reporting script for Blokus 4-player simulation data.
Computes Wilson/normal 95% confidence intervals, rankings, ablation impacts,
piece play-order profiles, and prints Markdown-ready summary tables.
"""

import csv
import math
import os
import sys

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def ci95_prop(p, n):
    if n <= 0:
        return 0.0
    return 1.96 * math.sqrt(max(0.0, p * (1.0 - p)) / n)


def print_stage1():
    rows = read_csv("stage1_archetypes.csv")
    if not rows:
        return
    print("\n## Stage 1: Archetype Benchmark Summary")
    print("| Rank | Archetype | Games | Win Rate (95% CI) | Outright WR | Avg Score | Avg Rank | All-21 % | Mono-20 % |")
    print("| :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for idx, r in enumerate(rows, 1):
        n = int(r["games"])
        wr = float(r["win_rate"])
        ci = ci95_prop(wr, n)
        print(
            f"| {idx} | `{r['archetype']}` | {n:,} | "
            f"{wr*100:.2f}% ± {ci*100:.2f}% | {float(r['outright_win_rate'])*100:.2f}% | "
            f"{float(r['avg_score']):+.2f} | {float(r['avg_rank']):.3f} | "
            f"{float(r['all_placed_rate'])*100:.2f}% | {float(r['mono_last_rate'])*100:.2f}% |"
        )


def print_stage2():
    wrows = read_csv("evolved_champion_weights.csv")
    if wrows:
        print("\n## Stage 2: Evolved Champion Weights (L2=10 per phase)")
        print("| Feature | Opening (T1–5) | Midgame (T6–12) | Endgame (T13–21) |")
        print("| :--- | ---: | ---: | ---: |")
        for r in wrows:
            print(
                f"| `{r['feature']}` | {float(r['opening']):+.3f} | "
                f"{float(r['midgame']):+.3f} | {float(r['endgame']):+.3f} |"
            )


def print_stage3():
    gl = read_csv("stage3_grand_league.csv")
    if gl:
        print("\n## Stage 3A: Grand League (Evolved Champion + 12 Archetypes)")
        print("| Rank | Strategy | Games | Win Rate (95% CI) | Avg Score | Avg Rank | All-21 % | Mono-20 % |")
        print("| :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for idx, r in enumerate(gl, 1):
            n = int(r["games"])
            wr = float(r["win_rate"])
            ci = ci95_prop(wr, n)
            print(
                f"| {idx} | `{r['strategy']}` | {n:,} | {wr*100:.2f}% ± {ci*100:.2f}% | "
                f"{float(r['avg_score']):+.2f} | {float(r['avg_rank']):.3f} | "
                f"{float(r['all_placed_rate'])*100:.2f}% | {float(r['mono_last_rate'])*100:.2f}% |"
            )

    gt = read_csv("stage3_gauntlet_1v3.csv")
    if gt:
        print("\n## Stage 3A-ii: 1v3 Gauntlet (Champion vs 3x Archetype)")
        print("| Opponent (3x) | Games | Champ WR (95% CI) | Champ Score | Opp Score | Score Margin |")
        print("| :--- | ---: | ---: | ---: | ---: | ---: |")
        gt_sorted = sorted(gt, key=lambda r: float(r["champ_wr"]))
        for r in gt_sorted:
            n = int(r["games"])
            wr = float(r["champ_wr"])
            ci = ci95_prop(wr, n)
            cs, os_ = float(r["champ_avg_score"]), float(r["opp_avg_score"])
            print(
                f"| `{r['opponent']}` | {n:,} | {wr*100:.2f}% ± {ci*100:.2f}% | "
                f"{cs:+.2f} | {os_:+.2f} | {cs-os_:+.2f} |"
            )

    seats = read_csv("stage3_seat_order.csv")
    if seats:
        print("\n## Stage 3B: Seat-Order Advantage (4x Evolved Champion Mirror)")
        print("| Turn Order | Games | Win Rate (95% CI) | Delta vs 25.00% |")
        print("| :---: | ---: | ---: | ---: |")
        for r in seats:
            n = int(r["games"])
            wr = float(r["win_rate"])
            ci = ci95_prop(wr, n)
            print(
                f"| Seat {r['seat']} | {n:,} | {wr*100:.2f}% ± {ci*100:.2f}% | {(wr-0.25)*100:+.2f}% |"
            )

    pieces = read_csv("stage3_piece_order.csv")
    if pieces:
        print("\n## Stage 3B-ii: Piece Play-Order & Unplaced Rate (Champion Mirror)")
        print("| Piece | Size | Awkwardness | Avg Play Turn | Winner Avg Turn | Unplaced % | Winner Unplaced % |")
        print("| :--- | :---: | ---: | ---: | ---: | ---: | ---: |")
        p_sorted = sorted(pieces, key=lambda r: float(r["win_avg_play_turn"]))
        for r in p_sorted:
            print(
                f"| `{r['piece_name']}` | {r['size']} | {float(r['awkwardness']):.2f} | "
                f"{float(r['avg_play_turn']):.2f} | {float(r['win_avg_play_turn']):.2f} | "
                f"{float(r['unplaced_rate'])*100:.2f}% | {float(r['win_unplaced_rate'])*100:.2f}% |"
            )

    op = read_csv("stage3_opening_pieces.csv")
    if op:
        print("\n## Stage 3C: Turn-1 Opening Piece Study (Forced Turn-1 Piece vs 3x Champion)")
        print("| Rank | Piece | Size | Games | Win Rate (95% CI) | Delta vs 25% | Avg Score | All-21 % |")
        print("| :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: |")
        op_sorted = sorted(op, key=lambda r: float(r["win_rate"]), reverse=True)
        for idx, r in enumerate(op_sorted, 1):
            n = int(r["games"])
            wr = float(r["win_rate"])
            ci = ci95_prop(wr, n)
            print(
                f"| {idx} | `{r['piece_name']}` | {r['size']} | {n:,} | "
                f"{wr*100:.2f}% ± {ci*100:.2f}% | {(wr-0.25)*100:+.2f}% | "
                f"{float(r['avg_score']):+.2f} | {float(r['all_placed_rate'])*100:.2f}% |"
            )

    ab = read_csv("stage3_ablations.csv")
    if ab:
        print("\n## Stage 3D: Single-Feature Ablation Impact (1 Ablated vs 3x Full Champion)")
        print("| Ablated Component | Games | Win Rate (95% CI) | Impact (Delta WR) | Avg Score | All-21 % | Mono-20 % |")
        print("| :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        ab_sorted = sorted(ab, key=lambda r: float(r["delta_wr_vs_25"]))
        for r in ab_sorted:
            n = int(r["games"])
            wr = float(r["win_rate"])
            ci = ci95_prop(wr, n)
            dwr = float(r["delta_wr_vs_25"])
            print(
                f"| `{r['ablation']}` | {n:,} | {wr*100:.2f}% ± {ci*100:.2f}% | "
                f"{dwr*100:+.2f}% | {float(r['avg_score']):+.2f} | "
                f"{float(r['all_placed_rate'])*100:.2f}% | {float(r['mono_last_rate'])*100:.2f}% |"
            )

    la = read_csv("stage3_lookahead.csv")
    if la:
        print("\n## Stage 3E: Tactical 1-Round Lookahead vs 3x Evolved Champion")
        for r in la:
            n = int(r["games"])
            wr = float(r["lookahead_wr"])
            ci = ci95_prop(wr, n)
            print(
                f"- Games: {n:,} | Lookahead WR: **{wr*100:.2f}% ± {ci*100:.2f}%** "
                f"| Score: **{float(r['lookahead_score']):+.2f}** vs Champion **{float(r['champ_score']):+.2f}** "
                f"| All-21: {float(r['lookahead_all21'])*100:.2f}% | Mono-20: {float(r['lookahead_mono20'])*100:.2f}%"
            )

    rb = read_csv("stage3_rulebook_validation.csv")
    if rb:
        print("\n## Stage 3F: Distilled Human Rulebook Validation")
        print("| Matchup | Games | Human Rulebook WR (95% CI) | Human Score | Opp Score | All-21 % | Mono-20 % |")
        print("| :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for r in rb:
            n = int(r["games"])
            wr = float(r["human_wr"])
            ci = ci95_prop(wr, n)
            print(
                f"| `{r['matchup']}` | {n:,} | {wr*100:.2f}% ± {ci*100:.2f}% | "
                f"{float(r['human_score']):+.2f} | {float(r['opp_score']):+.2f} | "
                f"{float(r['human_all21'])*100:.2f}% | {float(r['human_mono20'])*100:.2f}% |"
            )


if __name__ == "__main__":
    print_stage1()
    print_stage2()
    print_stage3()
