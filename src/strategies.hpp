#pragma once

#include "blokus.hpp"
#include <array>
#include <cmath>
#include <limits>
#include <string>
#include <vector>

namespace blokus {

constexpr int NUM_FEATURES = 13;
constexpr int NUM_PHASES = 3; // 0: Opening (<5), 1: Midgame (5..11), 2: Endgame (>=12)
constexpr int NUM_WEIGHTS = NUM_FEATURES * NUM_PHASES;

inline const char* FEATURE_NAMES[NUM_FEATURES] = {
    "piece_size",
    "save_monomino",
    "awkwardness",
    "own_corners_gained",
    "own_corners_lost",
    "open_corner_quality",
    "opp_corners_blocked",
    "leader_corners_blocked",
    "opp_corner_choke",
    "center_proximity",
    "reach_outward",
    "wall_contact",
    "opp_edge_contact"
};

inline const char* PHASE_NAMES[NUM_PHASES] = {
    "opening",
    "midgame",
    "endgame"
};

// Typical scale of each feature (for balanced evolutionary mutation step sizes)
constexpr float FEATURE_MUT_SCALE[NUM_FEATURES] = {
    0.5f,  // piece_size (1..5)
    1.5f,  // save_monomino (0..1)
    0.8f,  // awkwardness (0.1..2.5)
    0.5f,  // own_corners_gained (0..7)
    0.5f,  // own_corners_lost (1..5)
    0.5f,  // open_corner_quality (0..6)
    0.6f,  // opp_corners_blocked (0..5)
    0.7f,  // leader_corners_blocked (0..3)
    0.5f,  // opp_corner_choke (0..5)
    2.0f,  // center_proximity (0..1)
    2.0f,  // reach_outward (0..1)
    0.5f,  // wall_contact (0..5)
    0.5f   // opp_edge_contact (0..5)
};

struct Policy {
    std::string name;
    float w[NUM_PHASES][NUM_FEATURES];
    bool is_random = false;
    bool use_lookahead = false;
    int lookahead_top_k = 6;
    float lookahead_surv_weight = 0.35f;

    Policy() {
        std::memset(w, 0, sizeof(w));
    }

    explicit Policy(const std::string& n) : name(n) {
        std::memset(w, 0, sizeof(w));
    }

    void set_all_phases(int feat, float val) {
        for (int ph = 0; ph < NUM_PHASES; ++ph) w[ph][feat] = val;
    }

    void set_phases(int feat, float w0, float w1, float w2) {
        w[0][feat] = w0;
        w[1][feat] = w1;
        w[2][feat] = w2;
    }

    inline int phase_for_turn(int pieces_placed) const {
        if (pieces_placed < 5) return 0;
        if (pieces_placed < 12) return 1;
        return 2;
    }
};

// Per-turn precomputed board context for fast bitboard feature evaluation
struct TurnContext {
    uint32_t open_space[BOARD_SIZE];      // empty squares with >= 3 empty orthogonal neighbors
    uint32_t opp_adj[BOARD_SIZE];         // empty squares orthogonally adjacent to opponent pieces
    uint32_t opp_corner_adj[BOARD_SIZE];  // empty squares orthogonally adjacent to active opponent corners
    uint32_t opp_corners[3][BOARD_SIZE];  // active opponents' corner masks
    bool opp_is_leader[3];
    int num_active_opps;
    int player;
};

inline void build_turn_context(const GameState& st, int p, TurnContext& ctx) {
    ctx.player = p;
    uint32_t empty[BOARD_SIZE];
    uint32_t opp_occ[BOARD_SIZE];

    for (int r = 0; r < BOARD_SIZE; ++r) {
        empty[r] = (~st.all_occ[r]) & ROW_MASK;
        opp_occ[r] = st.all_occ[r] & ~st.p_occ[p][r];
    }

    // Find minimum remaining squares among active opponents to identify leader(s)
    int min_opp_sq = 1000;
    for (int q = 0; q < NUM_PLAYERS; ++q) {
        if (q != p && !st.passed[q]) {
            if (st.rem_squares[q] < min_opp_sq) min_opp_sq = st.rem_squares[q];
        }
    }

    ctx.num_active_opps = 0;
    uint32_t any_opp_c[BOARD_SIZE];
    std::memset(any_opp_c, 0, sizeof(any_opp_c));

    for (int q = 0; q < NUM_PLAYERS; ++q) {
        if (q != p && !st.passed[q]) {
            int idx = ctx.num_active_opps++;
            ctx.opp_is_leader[idx] = (st.rem_squares[q] == min_opp_sq);
            for (int r = 0; r < BOARD_SIZE; ++r) {
                uint32_t c = st.p_corners[q][r];
                ctx.opp_corners[idx][r] = c;
                any_opp_c[r] |= c;
            }
        }
    }

    for (int r = 0; r < BOARD_SIZE; ++r) {
        // Open space: >= 3 empty orthogonal neighbors
        uint32_t up = (r > 0) ? empty[r - 1] : 0u;
        uint32_t dn = (r < BOARD_SIZE - 1) ? empty[r + 1] : 0u;
        uint32_t lf = (empty[r] << 1) & ROW_MASK;
        uint32_t rt = (empty[r] >> 1) & ROW_MASK;
        uint32_t ge3 = (up & dn & (lf | rt)) | (lf & rt & (up | dn));
        ctx.open_space[r] = empty[r] & ge3;

        // Orthogonal neighbors of opponent pieces
        uint32_t ou = (r > 0) ? opp_occ[r - 1] : 0u;
        uint32_t od = (r < BOARD_SIZE - 1) ? opp_occ[r + 1] : 0u;
        uint32_t ol = (opp_occ[r] << 1) & ROW_MASK;
        uint32_t or_ = (opp_occ[r] >> 1) & ROW_MASK;
        ctx.opp_adj[r] = (ou | od | ol | or_) & empty[r];

        // Orthogonal neighbors of any active opponent corner
        uint32_t cu = (r > 0) ? any_opp_c[r - 1] : 0u;
        uint32_t cd = (r < BOARD_SIZE - 1) ? any_opp_c[r + 1] : 0u;
        uint32_t cl = (any_opp_c[r] << 1) & ROW_MASK;
        uint32_t cr = (any_opp_c[r] >> 1) & ROW_MASK;
        ctx.opp_corner_adj[r] = (cu | cd | cl | cr) & empty[r];
    }
}

inline float evaluate_move(const GameState& st, const TurnContext& ctx, const Policy& pol,
                           const Move& mv, int phase) {
    const auto& lib = PieceLibrary::instance();
    const PieceDef& pd = lib.pieces[mv.piece_id];
    const Orientation& ori = pd.orientations[mv.ori_idx];
    const float* wf = pol.w[phase];

    const int p = ctx.player;
    const int r0 = mv.r0;
    const int c0 = mv.c0;
    const int h = ori.height;
    const int sz = ori.size;

    // 0: piece_size, 1: save_monomino, 2: awkwardness
    float score = wf[0] * static_cast<float>(sz)
                + wf[2] * pd.awkwardness;
    if (mv.piece_id == 0 && st.pieces_placed[p] < NUM_PIECES - 1) {
        score += wf[1];
    }

    // 3: own_corners_gained, 4: own_corners_lost, 5: open_corner_quality
    if (wf[3] != 0.0f || wf[4] != 0.0f || wf[5] != 0.0f) {
        int gained = 0;
        int lost = 0;
        int open_gained = 0;
        const uint32_t* p_blk = st.p_blocked[p];
        const uint32_t* p_crn = st.p_corners[p];

        for (int r_off = 0; r_off <= h + 1; ++r_off) {
            int br = r0 + r_off - 1;
            if (br < 0 || br >= BOARD_SIZE) continue;
            uint32_t o_sh = shift_ext_mask(ori.orth_mask[r_off], c0);
            uint32_t d_sh = shift_ext_mask(ori.diag_mask[r_off], c0);
            uint32_t old_b = p_blk[br];
            uint32_t old_c = p_crn[br];

            uint32_t g_mask = (d_sh & ~old_b) & ~old_c;
            uint32_t l_mask = old_c & o_sh;
            gained += __builtin_popcount(g_mask);
            lost += __builtin_popcount(l_mask);
            if (wf[5] != 0.0f && g_mask) {
                open_gained += __builtin_popcount(g_mask & ctx.open_space[br]);
            }
        }
        score += wf[3] * static_cast<float>(gained)
               + wf[4] * static_cast<float>(lost)
               + wf[5] * static_cast<float>(open_gained);
    }

    // 6: opp_corners_blocked, 7: leader_corners_blocked, 8: opp_corner_choke, 12: opp_edge_contact
    if (wf[6] != 0.0f || wf[7] != 0.0f || wf[8] != 0.0f || wf[12] != 0.0f) {
        int opp_blk = 0;
        int ldr_blk = 0;
        int choke = 0;
        int opp_edge = 0;

        for (int dr = 0; dr < h; ++dr) {
            int br = r0 + dr;
            uint32_t pm = ori.mask[dr] << c0;
            if (wf[6] != 0.0f || wf[7] != 0.0f) {
                for (int oi = 0; oi < ctx.num_active_opps; ++oi) {
                    uint32_t hit = pm & ctx.opp_corners[oi][br];
                    if (hit) {
                        int cnt = __builtin_popcount(hit);
                        opp_blk += cnt;
                        if (ctx.opp_is_leader[oi]) ldr_blk += cnt;
                    }
                }
            }
            if (wf[8] != 0.0f) {
                choke += __builtin_popcount(pm & ctx.opp_corner_adj[br]);
            }
            if (wf[12] != 0.0f) {
                opp_edge += __builtin_popcount(pm & ctx.opp_adj[br]);
            }
        }
        score += wf[6] * static_cast<float>(opp_blk)
               + wf[7] * static_cast<float>(ldr_blk)
               + wf[8] * static_cast<float>(choke)
               + wf[12] * static_cast<float>(opp_edge);
    }

    // 9: center_proximity
    if (wf[9] != 0.0f) {
        float csum = 0.0f;
        for (int k = 0; k < sz; ++k) {
            csum += lib.center_table[r0 + ori.cells[k].r][c0 + ori.cells[k].c];
        }
        score += wf[9] * (csum / static_cast<float>(sz));
    }

    // 10: reach_outward (normalized 0..1 Manhattan distance from own starting corner)
    if (wf[10] != 0.0f) {
        int sum_r = sz * r0 + ori.sum_r;
        int sum_c = sz * c0 + ori.sum_c;
        int dist_r = (START_R[p] == 0) ? sum_r : (19 * sz - sum_r);
        int dist_c = (START_C[p] == 0) ? sum_c : (19 * sz - sum_c);
        float reach = static_cast<float>(dist_r + dist_c) / static_cast<float>(38 * sz);
        score += wf[10] * reach;
    }

    // 11: wall_contact
    if (wf[11] != 0.0f) {
        int wall = 0;
        for (int dr = 0; dr < h; ++dr) {
            int br = r0 + dr;
            uint32_t pm = ori.mask[dr] << c0;
            if (br == 0 || br == BOARD_SIZE - 1) {
                wall += __builtin_popcount(pm);
            } else {
                wall += (pm & 1u) ? 1 : 0;
                wall += (pm & (1u << (BOARD_SIZE - 1))) ? 1 : 0;
            }
        }
        score += wf[11] * static_cast<float>(wall);
    }

    return score;
}

inline Move choose_move_greedy(const GameState& st, int p, const Policy& pol,
                               const std::vector<Move>& moves, FastRNG& rng) {
    if (pol.is_random) {
        return moves[rng.next_int(static_cast<int>(moves.size()))];
    }
    TurnContext ctx;
    build_turn_context(st, p, ctx);
    int phase = pol.phase_for_turn(st.pieces_placed[p]);

    float best_score = -std::numeric_limits<float>::infinity();
    int best_idx = 0;
    int tie_count = 0;

    for (int i = 0; i < static_cast<int>(moves.size()); ++i) {
        float sc = evaluate_move(st, ctx, pol, moves[i], phase);
        if (sc > best_score + 1e-6f) {
            best_score = sc;
            best_idx = i;
            tie_count = 1;
        } else if (sc >= best_score - 1e-6f) {
            tie_count++;
            if (rng.next_int(tie_count) == 0) {
                best_idx = i;
            }
        }
    }
    return moves[best_idx];
}

// 1-round tactical lookahead: takes top-K candidates from base policy,
// simulates the next 3 opponents' greedy replies using the same strong evaluation,
// and combines immediate heuristic value + surviving own corner advantage after replies.
inline Move choose_move_lookahead(const GameState& st, int p, const Policy& pol,
                                  const std::vector<Move>& moves, FastRNG& rng) {
    if (moves.size() <= 1) return moves[0];

    TurnContext ctx;
    build_turn_context(st, p, ctx);
    int phase = pol.phase_for_turn(st.pieces_placed[p]);

    struct ScoredMove {
        int idx;
        float score;
    };
    std::vector<ScoredMove> scored;
    scored.reserve(moves.size());
    for (int i = 0; i < static_cast<int>(moves.size()); ++i) {
        float sc = evaluate_move(st, ctx, pol, moves[i], phase);
        // Tiny random jitter for tie-breaking
        sc += static_cast<float>(rng.next_double() * 1e-5);
        scored.push_back({i, sc});
    }

    int k = std::min(pol.lookahead_top_k, static_cast<int>(scored.size()));
    std::partial_sort(scored.begin(), scored.begin() + k, scored.end(),
                      [](const ScoredMove& a, const ScoredMove& b) { return a.score > b.score; });

    float best_total = -std::numeric_limits<float>::infinity();
    int best_move_idx = scored[0].idx;
    std::vector<Move> reply_moves;
    reply_moves.reserve(256);

    for (int ci = 0; ci < k; ++ci) {
        GameState sim = st;
        sim.apply_move(p, moves[scored[ci].idx]);

        // Simulate next 3 opponents taking their best greedy replies
        for (int step = 1; step < NUM_PLAYERS; ++step) {
            int q = (p + step) % NUM_PLAYERS;
            if (sim.passed[q]) continue;
            sim.generate_moves(q, reply_moves);
            if (reply_moves.empty()) {
                sim.passed[q] = true;
                continue;
            }
            Move rm = choose_move_greedy(sim, q, pol, reply_moves, rng);
            sim.apply_move(q, rm);
        }

        // Evaluate surviving position for player p
        int own_corners = 0;
        int opp_corners_sum = 0;
        for (int r = 0; r < BOARD_SIZE; ++r) {
            own_corners += __builtin_popcount(sim.p_corners[p][r]);
            for (int q = 0; q < NUM_PLAYERS; ++q) {
                if (q != p && !sim.passed[q]) {
                    opp_corners_sum += __builtin_popcount(sim.p_corners[q][r]);
                }
            }
        }

        // Check if we still have legal moves (if pieces remain)
        float next_best = 0.0f;
        if (!sim.passed[p]) {
            sim.generate_moves(p, reply_moves);
            if (reply_moves.empty()) {
                next_best = -25.0f; // Getting completely cut off is catastrophic
            } else {
                TurnContext next_ctx;
                build_turn_context(sim, p, next_ctx);
                int next_phase = pol.phase_for_turn(sim.pieces_placed[p]);
                float nb = -std::numeric_limits<float>::infinity();
                for (const auto& nm : reply_moves) {
                    float v = evaluate_move(sim, next_ctx, pol, nm, next_phase);
                    if (v > nb) nb = v;
                }
                next_best = nb;
            }
        } else {
            // Finished all 21 pieces! Huge bonus
            next_best = static_cast<float>(sim.score(p));
        }

        float total = scored[ci].score
                    + pol.lookahead_surv_weight * (next_best + 0.4f * static_cast<float>(own_corners)
                                                   - 0.15f * static_cast<float>(opp_corners_sum));
        if (total > best_total) {
            best_total = total;
            best_move_idx = scored[ci].idx;
        }
    }

    return moves[best_move_idx];
}

inline Move choose_move(const GameState& st, int p, const Policy& pol,
                        const std::vector<Move>& moves, FastRNG& rng) {
    if (pol.use_lookahead) {
        return choose_move_lookahead(st, p, pol, moves, rng);
    }
    return choose_move_greedy(st, p, pol, moves, rng);
}

// Build the 12 named human-playable archetype policies for Stage 1
inline std::vector<Policy> build_archetypes() {
    std::vector<Policy> list;

    // 1. Random
    {
        Policy p("Random");
        p.is_random = true;
        list.push_back(p);
    }

    // 2. Largest_First
    {
        Policy p("Largest_First");
        p.set_all_phases(0, 10.0f); // piece_size
        list.push_back(p);
    }

    // 3. Smallest_First (anti-pattern control)
    {
        Policy p("Smallest_First");
        p.set_all_phases(0, -10.0f);
        list.push_back(p);
    }

    // 4. Center_Rush
    {
        Policy p("Center_Rush");
        p.set_all_phases(0, 4.0f);   // piece_size
        p.set_all_phases(9, 10.0f);  // center_proximity
        p.set_phases(10, 4.0f, 1.0f, 0.0f); // reach_outward early
        list.push_back(p);
    }

    // 5. Corner_Maximizer
    {
        Policy p("Corner_Maximizer");
        p.set_all_phases(0, 3.0f);
        p.set_all_phases(3, 2.5f);  // own_corners_gained
        p.set_all_phases(4, -2.5f); // own_corners_lost
        list.push_back(p);
    }

    // 6. Open_Corner_Expander
    {
        Policy p("Open_Corner_Expander");
        p.set_all_phases(0, 3.0f);
        p.set_all_phases(3, 1.5f);
        p.set_all_phases(4, -2.0f);
        p.set_all_phases(5, 3.0f);  // open_corner_quality
        list.push_back(p);
    }

    // 7. Aggressive_Blocker
    {
        Policy p("Aggressive_Blocker");
        p.set_all_phases(0, 3.0f);
        p.set_all_phases(6, 5.0f);  // opp_corners_blocked
        p.set_all_phases(8, 1.5f);  // opp_corner_choke
        list.push_back(p);
    }

    // 8. Leader_Hunter
    {
        Policy p("Leader_Hunter");
        p.set_all_phases(0, 3.0f);
        p.set_all_phases(6, 2.0f);  // opp_corners_blocked
        p.set_all_phases(7, 6.0f);  // leader_corners_blocked
        p.set_all_phases(8, 1.0f);
        list.push_back(p);
    }

    // 9. Edge_Hugger
    {
        Policy p("Edge_Hugger");
        p.set_all_phases(0, 4.0f);
        p.set_all_phases(11, 3.0f); // wall_contact
        p.set_all_phases(3, 1.0f);
        list.push_back(p);
    }

    // 10. Awkward_First
    {
        Policy p("Awkward_First");
        p.set_all_phases(0, 4.0f);
        p.set_all_phases(2, 4.0f);  // awkwardness
        p.set_all_phases(1, -6.0f); // save_monomino
        list.push_back(p);
    }

    // 11. Opponent_Hugger (border sealing)
    {
        Policy p("Opponent_Hugger");
        p.set_all_phases(0, 3.5f);
        p.set_all_phases(12, 3.0f); // opp_edge_contact
        p.set_all_phases(6, 2.0f);
        list.push_back(p);
    }

    // 12. Balanced_Human (classic textbook strategy)
    {
        Policy p("Balanced_Human");
        p.set_phases(0, 3.5f, 4.0f, 5.0f);   // piece_size
        p.set_phases(1, -6.0f, -6.0f, -8.0f); // save_monomino
        p.set_phases(2, 1.5f, 2.0f, 1.0f);   // awkwardness
        p.set_phases(3, 2.0f, 2.0f, 1.5f);   // own_corners_gained
        p.set_phases(4, -1.5f, -2.0f, -1.5f); // own_corners_lost
        p.set_phases(5, 1.5f, 1.5f, 0.5f);   // open_corner_quality
        p.set_phases(6, 1.0f, 3.0f, 3.5f);   // opp_corners_blocked
        p.set_phases(7, 0.5f, 1.5f, 2.5f);   // leader_corners_blocked
        p.set_phases(8, 0.3f, 0.8f, 0.8f);   // opp_corner_choke
        p.set_phases(9, 8.0f, 3.0f, 0.0f);   // center_proximity
        p.set_phases(10, 4.0f, 1.0f, 0.0f);  // reach_outward
        p.set_phases(11, -1.5f, -0.5f, 0.5f); // wall_contact
        p.set_phases(12, 0.2f, 0.8f, 0.5f);  // opp_edge_contact
        list.push_back(p);
    }

    return list;
}

} // namespace blokus
