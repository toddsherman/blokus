#include "blokus.hpp"
#include "strategies.hpp"

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <numeric>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

using namespace blokus;

struct PlayerStats {
    uint64_t games = 0;
    double win_credit = 0.0;
    uint64_t outright_wins = 0;
    uint64_t tied_wins = 0;
    double score_sum = 0.0;
    double score_sq_sum = 0.0;
    double rank_sum = 0.0;
    uint64_t all_placed = 0;
    uint64_t mono_last = 0;
    uint64_t pieces_placed_sum = 0;
    uint64_t seat_games[4] = {0, 0, 0, 0};
    double seat_wins[4] = {0.0, 0.0, 0.0, 0.0};

    void merge(const PlayerStats& o) {
        games += o.games;
        win_credit += o.win_credit;
        outright_wins += o.outright_wins;
        tied_wins += o.tied_wins;
        score_sum += o.score_sum;
        score_sq_sum += o.score_sq_sum;
        rank_sum += o.rank_sum;
        all_placed += o.all_placed;
        mono_last += o.mono_last;
        pieces_placed_sum += o.pieces_placed_sum;
        for (int s = 0; s < 4; ++s) {
            seat_games[s] += o.seat_games[s];
            seat_wins[s] += o.seat_wins[s];
        }
    }
};

struct PieceTelemetry {
    uint64_t played_count[NUM_PIECES] = {};
    uint64_t turn_sum[NUM_PIECES] = {};
    uint64_t unplaced_count[NUM_PIECES] = {};
    uint64_t win_played_count[NUM_PIECES] = {};
    uint64_t win_turn_sum[NUM_PIECES] = {};
    uint64_t win_unplaced_count[NUM_PIECES] = {};
    uint64_t total_player_games = 0;
    uint64_t total_winner_games = 0;

    void merge(const PieceTelemetry& o) {
        for (int i = 0; i < NUM_PIECES; ++i) {
            played_count[i] += o.played_count[i];
            turn_sum[i] += o.turn_sum[i];
            unplaced_count[i] += o.unplaced_count[i];
            win_played_count[i] += o.win_played_count[i];
            win_turn_sum[i] += o.win_turn_sum[i];
            win_unplaced_count[i] += o.win_unplaced_count[i];
        }
        total_player_games += o.total_player_games;
        total_winner_games += o.total_winner_games;
    }
};

struct GameResult {
    int scores[4];
    double win_credit[4];
    double rank[4]; // 1.0 = best, 4.0 = worst (averaged on ties)
    bool outright_win[4];
    bool tied_win[4];
    bool all_placed[4];
    bool mono_last[4];
    uint8_t pieces_placed[4];
    int8_t play_turn[4][NUM_PIECES]; // 1..21 when placed, 0 if never placed
};

GameResult play_game(const Policy* seat_pol[4], FastRNG& rng,
                     int forced_seat = -1, int forced_t1_piece = -1) {
    GameState st;
    st.reset();

    GameResult res{};
    std::memset(res.play_turn, 0, sizeof(res.play_turn));

    std::vector<Move> moves;
    moves.reserve(512);
    std::vector<Move> filtered;
    filtered.reserve(64);

    int turn_idx = 0;
    while (!st.is_game_over()) {
        int p = turn_idx & 3;
        turn_idx++;
        if (st.passed[p]) continue;

        st.generate_moves(p, moves);
        if (moves.empty()) {
            st.passed[p] = true;
            continue;
        }

        Move mv;
        if (p == forced_seat && st.pieces_placed[p] == 0 && forced_t1_piece >= 0) {
            filtered.clear();
            for (const auto& m : moves) {
                if (m.piece_id == forced_t1_piece) filtered.push_back(m);
            }
            mv = choose_move(st, p, *seat_pol[p], filtered.empty() ? moves : filtered, rng);
        } else {
            mv = choose_move(st, p, *seat_pol[p], moves, rng);
        }

        st.apply_move(p, mv);
        res.play_turn[p][mv.piece_id] = static_cast<int8_t>(st.pieces_placed[p]);
    }

    int max_sc = -1000;
    for (int p = 0; p < 4; ++p) {
        res.scores[p] = st.score(p);
        if (res.scores[p] > max_sc) max_sc = res.scores[p];
        res.all_placed[p] = (st.rem_pieces[p] == 0);
        res.mono_last[p] = (st.rem_pieces[p] == 0 && st.last_piece[p] == 0);
        res.pieces_placed[p] = st.pieces_placed[p];
    }

    int winners = 0;
    for (int p = 0; p < 4; ++p) {
        if (res.scores[p] == max_sc) winners++;
    }

    for (int p = 0; p < 4; ++p) {
        if (res.scores[p] == max_sc) {
            res.win_credit[p] = 1.0 / static_cast<double>(winners);
            res.outright_win[p] = (winners == 1);
            res.tied_win[p] = (winners > 1);
        } else {
            res.win_credit[p] = 0.0;
            res.outright_win[p] = false;
            res.tied_win[p] = false;
        }

        // Compute average competition rank (1..4)
        int better = 0, equal = 0;
        for (int q = 0; q < 4; ++q) {
            if (res.scores[q] > res.scores[p]) better++;
            else if (res.scores[q] == res.scores[p]) equal++;
        }
        res.rank[p] = (better + 1.0) + 0.5 * (equal - 1.0);
    }

    return res;
}

void record_stats(PlayerStats& st, const GameResult& res, int seat) {
    st.games++;
    st.win_credit += res.win_credit[seat];
    if (res.outright_win[seat]) st.outright_wins++;
    if (res.tied_win[seat]) st.tied_wins++;
    st.score_sum += res.scores[seat];
    st.score_sq_sum += static_cast<double>(res.scores[seat]) * res.scores[seat];
    st.rank_sum += res.rank[seat];
    if (res.all_placed[seat]) st.all_placed++;
    if (res.mono_last[seat]) st.mono_last++;
    st.pieces_placed_sum += res.pieces_placed[seat];
    st.seat_games[seat]++;
    st.seat_wins[seat] += res.win_credit[seat];
}

void record_telemetry(PieceTelemetry& tel, const GameResult& res) {
    for (int p = 0; p < 4; ++p) {
        tel.total_player_games++;
        bool is_win = (res.win_credit[p] > 0.0);
        if (is_win) tel.total_winner_games++;
        for (int pid = 0; pid < NUM_PIECES; ++pid) {
            int t = res.play_turn[p][pid];
            if (t > 0) {
                tel.played_count[pid]++;
                tel.turn_sum[pid] += static_cast<uint64_t>(t);
                if (is_win) {
                    tel.win_played_count[pid]++;
                    tel.win_turn_sum[pid] += static_cast<uint64_t>(t);
                }
            } else {
                tel.unplaced_count[pid]++;
                if (is_win) tel.win_unplaced_count[pid]++;
            }
        }
    }
}

void save_policy(const Policy& pol, const std::string& path) {
    std::ofstream out(path);
    out << pol.name << "\n";
    out << std::fixed << std::setprecision(6);
    for (int ph = 0; ph < NUM_PHASES; ++ph) {
        for (int f = 0; f < NUM_FEATURES; ++f) {
            out << pol.w[ph][f] << (f + 1 == NUM_FEATURES ? "\n" : " ");
        }
    }
}

Policy load_policy(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        std::cerr << "Error: cannot open policy file " << path << "\n";
        std::exit(1);
    }
    Policy pol;
    std::getline(in, pol.name);
    for (int ph = 0; ph < NUM_PHASES; ++ph) {
        for (int f = 0; f < NUM_FEATURES; ++f) {
            in >> pol.w[ph][f];
        }
    }
    return pol;
}

// =========================================================================
// MODE 0: EXHAUSTIVE UNIT TESTS & SPEED BENCHMARK
// =========================================================================
int run_tests() {
    std::cout << "=== Running Blokus Engine Verification Suite ===\n";
    const auto& lib = PieceLibrary::instance();

    // 1. Verify piece counts, total squares, 91 fixed orientations, connectivity, non-isomorphism
    int total_sq = 0;
    std::set<std::vector<std::pair<int, int>>> all_fixed;
    for (int pid = 0; pid < NUM_PIECES; ++pid) {
        const PieceDef& pd = lib.pieces[pid];
        total_sq += pd.size;

        // Check 4-connectivity of orientation 0
        const Orientation& o0 = pd.orientations[0];
        bool vis[5] = {};
        std::vector<int> q = {0};
        vis[0] = true;
        while (!q.empty()) {
            int cur = q.back();
            q.pop_back();
            for (int j = 0; j < o0.size; ++j) {
                if (!vis[j]) {
                    int dist = std::abs(o0.cells[cur].r - o0.cells[j].r)
                             + std::abs(o0.cells[cur].c - o0.cells[j].c);
                    if (dist == 1) {
                        vis[j] = true;
                        q.push_back(j);
                    }
                }
            }
        }
        for (int j = 0; j < o0.size; ++j) {
            if (!vis[j]) {
                std::cerr << "FAIL: Piece " << pd.name << " is not 4-connected!\n";
                return 1;
            }
        }

        // Verify all orientations are globally distinct (pairwise non-isomorphic pieces)
        for (int oi = 0; oi < pd.num_orientations; ++oi) {
            std::vector<std::pair<int, int>> pts;
            for (int k = 0; k < pd.size; ++k) {
                pts.push_back({pd.orientations[oi].cells[k].r, pd.orientations[oi].cells[k].c});
            }
            if (!all_fixed.insert(pts).second) {
                std::cerr << "FAIL: Duplicate fixed polyomino detected in " << pd.name << "!\n";
                return 1;
            }
        }
    }

    if (total_sq != 89) {
        std::cerr << "FAIL: Total squares = " << total_sq << " (expected 89)\n";
        return 1;
    }
    if (lib.total_orientations != 91 || static_cast<int>(all_fixed.size()) != 91) {
        std::cerr << "FAIL: Total orientations = " << lib.total_orientations << " (expected 91)\n";
        return 1;
    }
    std::cout << "[PASS] Polyomino library: 21 pieces, 89 squares, 91 unique fixed orientations, all 4-connected & non-isomorphic.\n";

    // 2. Verify bitboard move generator vs brute-force across 200 full random games
    FastRNG rng(123456789ULL);
    uint64_t states_checked = 0;
    uint64_t total_moves_checked = 0;
    std::vector<Move> fast_m, brute_m;

    for (int g = 0; g < 200; ++g) {
        GameState st;
        st.reset();
        int turn = 0;
        while (!st.is_game_over()) {
            int p = turn & 3;
            turn++;
            if (st.passed[p]) continue;

            st.generate_moves(p, fast_m);
            st.generate_moves_bruteforce(p, brute_m);
            std::sort(fast_m.begin(), fast_m.end());
            std::sort(brute_m.begin(), brute_m.end());

            if (fast_m != brute_m) {
                std::cerr << "FAIL: Move mismatch in game " << g << " turn " << turn
                          << " player " << p << " (fast=" << fast_m.size()
                          << ", brute=" << brute_m.size() << ")\n";
                return 1;
            }

            states_checked++;
            total_moves_checked += fast_m.size();

            if (fast_m.empty()) {
                st.passed[p] = true;
            } else {
                Move chosen = fast_m[rng.next_int(static_cast<int>(fast_m.size()))];
                st.apply_move(p, chosen);
            }
        }
    }
    std::cout << "[PASS] Exhaustive move-generator equivalence: " << states_checked
              << " board states, " << total_moves_checked << " legal moves matched 100%.\n";

    // 3. Verify scoring rules (+15 all placed, +20 monomino last, -k unplaced)
    {
        GameState st;
        st.reset();
        if (st.score(0) != -89) { std::cerr << "FAIL: initial score\n"; return 1; }
        st.rem_pieces[0] = 0;
        st.rem_squares[0] = 0;
        st.last_piece[0] = 5;
        if (st.score(0) != 15) { std::cerr << "FAIL: +15 bonus\n"; return 1; }
        st.last_piece[0] = 0;
        if (st.score(0) != 20) { std::cerr << "FAIL: +20 mono-last bonus\n"; return 1; }
        st.rem_pieces[1] = (1u << 0) | (1u << 1);
        st.rem_squares[1] = 3;
        if (st.score(1) != -3) { std::cerr << "FAIL: unplaced score\n"; return 1; }
    }
    std::cout << "[PASS] Official scoring rules (-unplaced, +15 completion, +20 monomino-last).\n";

    // 4. Multi-threaded speed benchmark with full 13-feature Balanced_Human policy
    auto archetypes = build_archetypes();
    const Policy& bh = archetypes.back(); // Balanced_Human
    int num_threads = std::max(1u, std::thread::hardware_concurrency());
    int bench_games = 4000;
    auto t0 = std::chrono::steady_clock::now();
    std::atomic<int> done{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < num_threads; ++t) {
        threads.emplace_back([&, t]() {
            FastRNG trng(99991ULL + t * 1000003ULL);
            const Policy* sp[4] = {&bh, &bh, &bh, &bh};
            int per_t = bench_games / num_threads;
            for (int i = 0; i < per_t; ++i) {
                play_game(sp, trng);
                done.fetch_add(1, std::memory_order_relaxed);
            }
        });
    }
    for (auto& th : threads) th.join();
    auto t1 = std::chrono::steady_clock::now();
    double secs = std::chrono::duration<double>(t1 - t0).count();
    double gps = done.load() / secs;
    std::cout << "[BENCH] " << done.load() << " full 4-player Balanced_Human games on "
              << num_threads << " threads in " << std::fixed << std::setprecision(2)
              << secs << "s (" << std::setprecision(0) << gps << " games/sec).\n";

    return 0;
}

// =========================================================================
// MODE 1: STAGE 1 — ARCHETYPE BENCHMARK TOURNAMENT
// =========================================================================
int run_stage1(int total_games) {
    std::filesystem::create_directories("data");
    auto archetypes = build_archetypes();
    int N = static_cast<int>(archetypes.size());
    int num_threads = std::max(1u, std::thread::hardware_concurrency());

    std::cout << "=== Stage 1: Archetype Benchmark Tournament (" << total_games
              << " games, " << N << " archetypes, " << num_threads << " threads) ===\n";

    auto t0 = std::chrono::steady_clock::now();
    std::vector<std::vector<PlayerStats>> thread_stats(num_threads, std::vector<PlayerStats>(N));
    std::vector<std::thread> threads;

    for (int t = 0; t < num_threads; ++t) {
        threads.emplace_back([&, t]() {
            FastRNG rng(1000001ULL + t * 7919ULL);
            int start = (total_games * t) / num_threads;
            int end = (total_games * (t + 1)) / num_threads;
            std::vector<int> idx(N);
            std::iota(idx.begin(), idx.end(), 0);

            for (int g = start; g < end; ++g) {
                // Sample 4 distinct archetypes uniformly at random into seats 0..3
                for (int s = 0; s < 4; ++s) {
                    int swap_i = s + rng.next_int(N - s);
                    std::swap(idx[s], idx[swap_i]);
                }
                const Policy* sp[4] = {
                    &archetypes[idx[0]], &archetypes[idx[1]],
                    &archetypes[idx[2]], &archetypes[idx[3]]
                };
                GameResult res = play_game(sp, rng);
                for (int s = 0; s < 4; ++s) {
                    record_stats(thread_stats[t][idx[s]], res, s);
                }
            }
        });
    }
    for (auto& th : threads) th.join();

    std::vector<PlayerStats> agg(N);
    for (int t = 0; t < num_threads; ++t) {
        for (int i = 0; i < N; ++i) agg[i].merge(thread_stats[t][i]);
    }

    auto t1 = std::chrono::steady_clock::now();
    double secs = std::chrono::duration<double>(t1 - t0).count();
    std::cout << "Completed " << total_games << " games in " << std::fixed << std::setprecision(2)
              << secs << "s (" << std::setprecision(0) << (total_games / secs) << " games/sec).\n\n";

    // Sort by win rate descending for display
    std::vector<int> order(N);
    std::iota(order.begin(), order.end(), 0);
    std::sort(order.begin(), order.end(), [&](int a, int b) {
        return (agg[a].win_credit / agg[a].games) > (agg[b].win_credit / agg[b].games);
    });

    std::ofstream csv("data/stage1_archetypes.csv");
    csv << "archetype,games,win_rate,outright_win_rate,tied_win_rate,avg_score,std_score,avg_rank,all_placed_rate,mono_last_rate,avg_pieces,seat0_wr,seat1_wr,seat2_wr,seat3_wr\n";

    std::cout << std::left << std::setw(22) << "Archetype"
              << std::right << std::setw(8) << "Games"
              << std::setw(9) << "WinRate"
              << std::setw(9) << "AvgScore"
              << std::setw(8) << "AvgRank"
              << std::setw(9) << "All21%"
              << std::setw(9) << "Mono20%" << "\n";
    std::cout << std::string(74, '-') << "\n";

    for (int i : order) {
        const auto& s = agg[i];
        double g = static_cast<double>(s.games);
        double wr = s.win_credit / g;
        double owr = s.outright_wins / g;
        double twr = s.tied_wins / g;
        double avg_sc = s.score_sum / g;
        double var_sc = std::max(0.0, s.score_sq_sum / g - avg_sc * avg_sc);
        double std_sc = std::sqrt(var_sc);
        double avg_rk = s.rank_sum / g;
        double all_p = s.all_placed / g;
        double mono_l = s.mono_last / g;
        double avg_pc = s.pieces_placed_sum / g;

        std::cout << std::left << std::setw(22) << archetypes[i].name
                  << std::right << std::setw(8) << s.games
                  << std::setw(8) << std::fixed << std::setprecision(2) << (wr * 100.0) << "%"
                  << std::setw(9) << std::setprecision(2) << avg_sc
                  << std::setw(8) << std::setprecision(3) << avg_rk
                  << std::setw(8) << std::setprecision(2) << (all_p * 100.0) << "%"
                  << std::setw(8) << std::setprecision(2) << (mono_l * 100.0) << "%\n";

        csv << archetypes[i].name << "," << s.games << ","
            << std::fixed << std::setprecision(6)
            << wr << "," << owr << "," << twr << ","
            << avg_sc << "," << std_sc << "," << avg_rk << ","
            << all_p << "," << mono_l << "," << avg_pc;
        for (int seat = 0; seat < 4; ++seat) {
            double swr = s.seat_games[seat] ? (s.seat_wins[seat] / s.seat_games[seat]) : 0.0;
            csv << "," << swr;
        }
        csv << "\n";
    }

    return 0;
}

// =========================================================================
// MODE 2: STAGE 2 — EVOLUTIONARY OPTIMIZATION OF 39 PHASE-AWARE WEIGHTS
// =========================================================================
int run_stage2(int generations, int pop_size, int games_per_eval) {
    std::filesystem::create_directories("data");
    auto archetypes = build_archetypes();
    int num_threads = std::max(1u, std::thread::hardware_concurrency());

    // Strong fixed anchor opponents (Balanced_Human, Open_Corner_Expander, Corner_Maximizer,
    // Aggressive_Blocker, Leader_Hunter, Center_Rush, Awkward_First, Opponent_Hugger)
    std::vector<Policy> anchor_pool;
    for (const auto& a : archetypes) {
        if (a.name != "Random" && a.name != "Smallest_First" && a.name != "Edge_Hugger" && a.name != "Largest_First") {
            anchor_pool.push_back(a);
        }
    }

    std::cout << "=== Stage 2: Evolutionary Strategy Optimization ===\n"
              << "Generations: " << generations << ", Pop: " << pop_size
              << ", Games/Candidate: " << games_per_eval
              << " (~" << (static_cast<uint64_t>(generations) * pop_size * games_per_eval)
              << " total games on " << num_threads << " threads)\n";

    FastRNG master_rng(20261126ULL);

    // Initialize population: seed from strong archetypes + Balanced_Human + diverse perturbations
    std::vector<Policy> pop(pop_size);
    const Policy& bh = archetypes.back(); // Balanced_Human

    for (int i = 0; i < pop_size; ++i) {
        pop[i].name = "Cand_" + std::to_string(i);
        if (i == 0) {
            pop[i] = bh;
            pop[i].name = "Seed_Balanced";
        } else if (i < static_cast<int>(anchor_pool.size())) {
            pop[i] = anchor_pool[i];
        } else if (i < pop_size / 2) {
            // Perturb around Balanced_Human
            pop[i] = bh;
            for (int ph = 0; ph < NUM_PHASES; ++ph) {
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    pop[i].w[ph][f] += static_cast<float>(master_rng.next_normal() * FEATURE_MUT_SCALE[f] * 1.2);
                }
            }
        } else {
            // Broad random initialization so evolution isn't trapped near Balanced_Human
            for (int ph = 0; ph < NUM_PHASES; ++ph) {
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    float base = (f == 0) ? 3.0f : 0.0f;
                    pop[i].w[ph][f] = base + static_cast<float>(master_rng.next_normal() * FEATURE_MUT_SCALE[f] * 2.5);
                }
            }
        }
    }

    std::vector<Policy> hall_of_fame;
    hall_of_fame.push_back(bh);

    std::ofstream evo_csv("data/stage2_evolution.csv");
    evo_csv << "gen,best_wr_league,best_score_league,best_wr_vs_bh,mean_pop_wr,sigma\n";

    auto t_start = std::chrono::steady_clock::now();
    Policy overall_best = bh;
    double overall_best_score_metric = -1.0;

    for (int gen = 0; gen < generations; ++gen) {
        // Snapshot current opponent pool: top 8 of current pop (from prev gen), Hall of Fame, and Anchors
        std::vector<Policy> elite_opps;
        int n_elites = std::min(8, pop_size);
        for (int i = 0; i < n_elites; ++i) elite_opps.push_back(pop[i]);

        std::vector<double> fitness(pop_size, 0.0);
        std::vector<double> wr_arr(pop_size, 0.0);
        std::vector<double> sc_arr(pop_size, 0.0);

        std::atomic<int> next_cand{0};
        std::vector<std::thread> threads;

        for (int t = 0; t < num_threads; ++t) {
            threads.emplace_back([&, t, gen]() {
                while (true) {
                    int ci = next_cand.fetch_add(1);
                    if (ci >= pop_size) break;

                    FastRNG rng(777777ULL + static_cast<uint64_t>(gen) * 100003ULL + ci * 997ULL + t * 17ULL);
                    double win_sum = 0.0;
                    double sc_sum = 0.0;

                    for (int g = 0; g < games_per_eval; ++g) {
                        int seat = g & 3; // Exact balanced rotation across seats 0, 1, 2, 3
                        const Policy* sp[4];
                        sp[seat] = &pop[ci];

                        // Choose 3 opponents: 45% current elites, 30% Hall-of-Fame, 25% Anchors
                        for (int s = 0; s < 4; ++s) {
                            if (s == seat) continue;
                            double r = rng.next_double();
                            if (r < 0.45) {
                                sp[s] = &elite_opps[rng.next_int(static_cast<int>(elite_opps.size()))];
                            } else if (r < 0.75) {
                                sp[s] = &hall_of_fame[rng.next_int(static_cast<int>(hall_of_fame.size()))];
                            } else {
                                sp[s] = &anchor_pool[rng.next_int(static_cast<int>(anchor_pool.size()))];
                            }
                        }

                        GameResult res = play_game(sp, rng);
                        win_sum += res.win_credit[seat];
                        sc_sum += res.scores[seat];
                    }

                    double wr = win_sum / games_per_eval;
                    double avg_sc = sc_sum / games_per_eval;
                    wr_arr[ci] = wr;
                    sc_arr[ci] = avg_sc;
                    // Primary objective: Win Rate; tiny tiebreaker on official score
                    fitness[ci] = wr + 0.0004 * avg_sc;
                }
            });
        }
        for (auto& th : threads) th.join();

        // Rank population
        std::vector<int> order(pop_size);
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin(), order.end(), [&](int a, int b) {
            return fitness[a] > fitness[b];
        });

        double mean_wr = std::accumulate(wr_arr.begin(), wr_arr.end(), 0.0) / pop_size;
        const Policy& gen_best = pop[order[0]];

        // Every 5 generations (and final gen), benchmark gen_best directly against 3x Balanced_Human (1200 games)
        double wr_vs_bh = 0.0;
        if (gen % 5 == 0 || gen == generations - 1) {
            int eval_g = 1200;
            std::vector<double> t_wins(num_threads, 0.0);
            std::vector<std::thread> bth;
            for (int t = 0; t < num_threads; ++t) {
                bth.emplace_back([&, t]() {
                    FastRNG rng(333333ULL + gen * 4099ULL + t * 131ULL);
                    int s0 = (eval_g * t) / num_threads;
                    int s1 = (eval_g * (t + 1)) / num_threads;
                    for (int g = s0; g < s1; ++g) {
                        int seat = g & 3;
                        const Policy* sp[4] = {&bh, &bh, &bh, &bh};
                        sp[seat] = &gen_best;
                        GameResult res = play_game(sp, rng);
                        t_wins[t] += res.win_credit[seat];
                    }
                });
            }
            for (auto& th : bth) th.join();
            double sum_w = std::accumulate(t_wins.begin(), t_wins.end(), 0.0);
            wr_vs_bh = sum_w / eval_g;

            if (wr_vs_bh > overall_best_score_metric) {
                overall_best_score_metric = wr_vs_bh;
                overall_best = gen_best;
                overall_best.name = "Evolved_Champion";
            }

            // Add periodic champion to Hall of Fame (cap at 16 diverse snapshots)
            if (gen > 0) {
                hall_of_fame.push_back(gen_best);
                if (hall_of_fame.size() > 16) {
                    // Keep index 0 (Balanced_Human) and recent snapshots
                    hall_of_fame.erase(hall_of_fame.begin() + 1);
                }
            }

            double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
            std::cout << "Gen " << std::setw(3) << gen
                      << " | League WR: " << std::fixed << std::setprecision(2) << (wr_arr[order[0]] * 100.0) << "%"
                      << " | Score: " << std::setw(6) << sc_arr[order[0]]
                      << " | vs 3x Balanced_Human: " << (wr_vs_bh * 100.0) << "%"
                      << " | Elapsed: " << std::setprecision(1) << elapsed << "s\n";
        }

        // Exponentially decaying mutation scale
        double progress = static_cast<double>(gen) / std::max(1, generations - 1);
        double sigma = 0.65 * std::pow(0.15, progress);

        evo_csv << gen << "," << std::fixed << std::setprecision(6)
                << wr_arr[order[0]] << "," << sc_arr[order[0]] << ","
                << wr_vs_bh << "," << mean_wr << "," << sigma << "\n";

        if (gen == generations - 1) break;

        // Create next generation: top 8 elites preserved + crossover/mutation children + 2 fresh random immigrants
        std::vector<Policy> next_pop;
        next_pop.reserve(pop_size);
        for (int i = 0; i < n_elites; ++i) {
            next_pop.push_back(pop[order[i]]);
        }

        // Also include the elite centroid (mean of top 6 elites — smooths out game noise!)
        {
            Policy centroid("Centroid");
            int top_k = std::min(6, n_elites);
            for (int ph = 0; ph < NUM_PHASES; ++ph) {
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    float s = 0.0f;
                    for (int k = 0; k < top_k; ++k) s += pop[order[k]].w[ph][f];
                    centroid.w[ph][f] = s / static_cast<float>(top_k);
                }
            }
            next_pop.push_back(centroid);
        }

        while (static_cast<int>(next_pop.size()) < pop_size) {
            int p1 = order[master_rng.next_int(n_elites)];
            int p2 = order[master_rng.next_int(n_elites)];
            Policy child("Gen" + std::to_string(gen + 1));

            bool sparse_mut = (master_rng.next_double() < 0.35);
            for (int ph = 0; ph < NUM_PHASES; ++ph) {
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    // Blend / uniform crossover
                    float val = (master_rng.next_double() < 0.5) ? pop[p1].w[ph][f] : pop[p2].w[ph][f];
                    if (!sparse_mut || master_rng.next_double() < 0.25) {
                        val += static_cast<float>(master_rng.next_normal() * FEATURE_MUT_SCALE[f] * sigma);
                    }
                    // Clamp extreme weights for numerical hygiene
                    val = std::max(-30.0f, std::min(30.0f, val));
                    child.w[ph][f] = val;
                }
            }
            next_pop.push_back(child);
        }
        pop = std::move(next_pop);
    }

    // Final head-to-head tournament among final top 6 elites + overall_best + top-4 centroid to pick true champion!
    std::cout << "\n=== Stage 2 Finalist Selection (8 candidates x 4,000 games each) ===\n";
    std::vector<Policy> finalists;
    for (int i = 0; i < 6 && i < pop_size; ++i) finalists.push_back(pop[i]);
    finalists.push_back(overall_best);
    {
        Policy avg_top("Top4_Centroid");
        for (int ph = 0; ph < NUM_PHASES; ++ph) {
            for (int f = 0; f < NUM_FEATURES; ++f) {
                float s = 0.0f;
                for (int k = 0; k < 4; ++k) s += pop[k].w[ph][f];
                avg_top.w[ph][f] = s * 0.25f;
            }
        }
        finalists.push_back(avg_top);
    }

    int F = static_cast<int>(finalists.size());
    int fin_games = 12000;
    std::vector<std::vector<PlayerStats>> f_stats(num_threads, std::vector<PlayerStats>(F));
    std::vector<std::thread> fth;
    for (int t = 0; t < num_threads; ++t) {
        fth.emplace_back([&, t]() {
            FastRNG rng(555555ULL + t * 3571ULL);
            int s0 = (fin_games * t) / num_threads;
            int s1 = (fin_games * (t + 1)) / num_threads;
            std::vector<int> idx(F);
            std::iota(idx.begin(), idx.end(), 0);
            for (int g = s0; g < s1; ++g) {
                for (int s = 0; s < 4; ++s) {
                    int sw = s + rng.next_int(F - s);
                    std::swap(idx[s], idx[sw]);
                }
                const Policy* sp[4] = {
                    &finalists[idx[0]], &finalists[idx[1]],
                    &finalists[idx[2]], &finalists[idx[3]]
                };
                GameResult res = play_game(sp, rng);
                for (int s = 0; s < 4; ++s) record_stats(f_stats[t][idx[s]], res, s);
            }
        });
    }
    for (auto& th : fth) th.join();

    std::vector<PlayerStats> f_agg(F);
    for (int t = 0; t < num_threads; ++t)
        for (int i = 0; i < F; ++i) f_agg[i].merge(f_stats[t][i]);

    int best_f = 0;
    double best_f_wr = -1.0;
    for (int i = 0; i < F; ++i) {
        double wr = f_agg[i].win_credit / f_agg[i].games;
        double sc = f_agg[i].score_sum / f_agg[i].games;
        std::cout << "  Finalist " << i << " (" << finalists[i].name << "): WR="
                  << std::fixed << std::setprecision(2) << (wr * 100.0) << "%, AvgScore=" << sc << "\n";
        if (wr > best_f_wr) {
            best_f_wr = wr;
            best_f = i;
        }
    }

    Policy champion = finalists[best_f];
    champion.name = "Evolved_Champion";

    // Normalize weights so opening piece_size (or L2 norm per phase) is readable without changing argmax!
    for (int ph = 0; ph < NUM_PHASES; ++ph) {
        double l2 = 0.0;
        for (int f = 0; f < NUM_FEATURES; ++f) l2 += champion.w[ph][f] * champion.w[ph][f];
        l2 = std::sqrt(l2);
        if (l2 > 1e-6) {
            for (int f = 0; f < NUM_FEATURES; ++f) {
                champion.w[ph][f] = static_cast<float>((champion.w[ph][f] / l2) * 10.0);
            }
        }
    }

    save_policy(champion, "data/evolved_champion.txt");

    // Also save readable CSV of champion weights
    std::ofstream wcsv("data/evolved_champion_weights.csv");
    wcsv << "feature,opening,midgame,endgame\n";
    std::cout << "\n=== Evolved Champion Normalized Weights (L2=10 per phase) ===\n";
    std::cout << std::left << std::setw(24) << "Feature"
              << std::right << std::setw(10) << "Opening"
              << std::setw(10) << "Midgame"
              << std::setw(10) << "Endgame" << "\n";
    std::cout << std::string(54, '-') << "\n";
    for (int f = 0; f < NUM_FEATURES; ++f) {
        std::cout << std::left << std::setw(24) << FEATURE_NAMES[f]
                  << std::right << std::fixed << std::setprecision(3)
                  << std::setw(10) << champion.w[0][f]
                  << std::setw(10) << champion.w[1][f]
                  << std::setw(10) << champion.w[2][f] << "\n";
        wcsv << FEATURE_NAMES[f] << "," << std::fixed << std::setprecision(6)
             << champion.w[0][f] << "," << champion.w[1][f] << "," << champion.w[2][f] << "\n";
    }

    return 0;
}

// =========================================================================
// MODE 3: STAGE 3 — VALIDATION, ABLATIONS, OPENING, SEAT-ORDER & LOOKAHEAD
// =========================================================================
int run_stage3() {
    std::filesystem::create_directories("data");
    Policy champ = load_policy("data/evolved_champion.txt");
    auto archetypes = build_archetypes();
    int num_threads = std::max(1u, std::thread::hardware_concurrency());
    const auto& lib = PieceLibrary::instance();

    // ---------------------------------------------------------------------
    // 3A. Champion vs All Archetypes (Mixed-Pod Grand Tournament, 60,000 games)
    //     + 1v3 Gauntlet (Champion vs 3x each Archetype, 4,000 games each)
    // ---------------------------------------------------------------------
    std::cout << "=== Stage 3A: Grand Tournament (Evolved_Champion + 12 Archetypes, 65,000 games) ===\n";
    std::vector<Policy> league = archetypes;
    league.push_back(champ);
    int L = static_cast<int>(league.size());
    int grand_games = 65000;

    std::vector<std::vector<PlayerStats>> g_stats(num_threads, std::vector<PlayerStats>(L));
    {
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(888801ULL + t * 5003ULL);
                int s0 = (grand_games * t) / num_threads;
                int s1 = (grand_games * (t + 1)) / num_threads;
                std::vector<int> idx(L);
                std::iota(idx.begin(), idx.end(), 0);
                for (int g = s0; g < s1; ++g) {
                    for (int s = 0; s < 4; ++s) {
                        int sw = s + rng.next_int(L - s);
                        std::swap(idx[s], idx[sw]);
                    }
                    const Policy* sp[4] = {
                        &league[idx[0]], &league[idx[1]],
                        &league[idx[2]], &league[idx[3]]
                    };
                    GameResult res = play_game(sp, rng);
                    for (int s = 0; s < 4; ++s) record_stats(g_stats[t][idx[s]], res, s);
                }
            });
        }
        for (auto& th : ths) th.join();
    }

    std::vector<PlayerStats> g_agg(L);
    for (int t = 0; t < num_threads; ++t)
        for (int i = 0; i < L; ++i) g_agg[i].merge(g_stats[t][i]);

    std::vector<int> l_order(L);
    std::iota(l_order.begin(), l_order.end(), 0);
    std::sort(l_order.begin(), l_order.end(), [&](int a, int b) {
        return (g_agg[a].win_credit / g_agg[a].games) > (g_agg[b].win_credit / g_agg[b].games);
    });

    std::ofstream gcsv("data/stage3_grand_league.csv");
    gcsv << "strategy,games,win_rate,outright_wr,tied_wr,avg_score,avg_rank,all_placed_rate,mono_last_rate\n";
    for (int i : l_order) {
        const auto& s = g_agg[i];
        double g = static_cast<double>(s.games);
        std::cout << "  " << std::left << std::setw(22) << league[i].name
                  << " WR=" << std::fixed << std::setprecision(2) << (100.0 * s.win_credit / g) << "%"
                  << " AvgScore=" << std::setw(6) << (s.score_sum / g)
                  << " Rank=" << std::setprecision(3) << (s.rank_sum / g)
                  << " All21=" << std::setprecision(2) << (100.0 * s.all_placed / g) << "%\n";
        gcsv << league[i].name << "," << s.games << "," << std::fixed << std::setprecision(6)
             << (s.win_credit / g) << "," << (s.outright_wins / g) << "," << (s.tied_wins / g) << ","
             << (s.score_sum / g) << "," << (s.rank_sum / g) << ","
             << (s.all_placed / g) << "," << (s.mono_last / g) << "\n";
    }

    // 1v3 Gauntlet: Champion vs 3x each Archetype
    std::cout << "\n=== Stage 3A-ii: 1v3 Gauntlet (Evolved_Champion vs 3x Archetype, 4,000 games each) ===\n";
    std::ofstream gaunt_csv("data/stage3_gauntlet_1v3.csv");
    gaunt_csv << "opponent,games,champ_wr,champ_avg_score,opp_avg_score,champ_all21,champ_mono20\n";
    int gaunt_games = 4000;
    for (const auto& opp : archetypes) {
        std::vector<PlayerStats> ts(num_threads);
        std::vector<double> opp_sc_sum(num_threads, 0.0);
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(424201ULL + t * 2017ULL + opp.name.size() * 997ULL);
                int s0 = (gaunt_games * t) / num_threads;
                int s1 = (gaunt_games * (t + 1)) / num_threads;
                for (int g = s0; g < s1; ++g) {
                    int seat = g & 3;
                    const Policy* sp[4] = {&opp, &opp, &opp, &opp};
                    sp[seat] = &champ;
                    GameResult res = play_game(sp, rng);
                    record_stats(ts[t], res, seat);
                    for (int s = 0; s < 4; ++s) if (s != seat) opp_sc_sum[t] += res.scores[s];
                }
            });
        }
        for (auto& th : ths) th.join();
        PlayerStats tot;
        double opp_tot_sc = 0.0;
        for (int t = 0; t < num_threads; ++t) { tot.merge(ts[t]); opp_tot_sc += opp_sc_sum[t]; }
        double c_wr = tot.win_credit / tot.games;
        double c_sc = tot.score_sum / tot.games;
        double o_sc = opp_tot_sc / (3.0 * tot.games);
        std::cout << "  vs 3x " << std::left << std::setw(21) << opp.name
                  << " Champ WR=" << std::fixed << std::setprecision(2) << (c_wr * 100.0) << "%"
                  << " (Score " << c_sc << " vs " << o_sc << ")\n";
        gaunt_csv << opp.name << "," << tot.games << "," << std::fixed << std::setprecision(6)
                  << c_wr << "," << c_sc << "," << o_sc << ","
                  << (static_cast<double>(tot.all_placed) / tot.games) << ","
                  << (static_cast<double>(tot.mono_last) / tot.games) << "\n";
    }

    // ---------------------------------------------------------------------
    // 3B. Seat-Order Fairness & Piece Play-Order Telemetry (40,000 Mirror Games)
    // ---------------------------------------------------------------------
    std::cout << "\n=== Stage 3B: Seat-Order Fairness & Piece Telemetry (40,000 4x Champion Mirror Games) ===\n";
    int mirror_games = 40000;
    std::vector<PlayerStats> seat_t(num_threads);
    std::vector<PieceTelemetry> tel_t(num_threads);
    {
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(919101ULL + t * 8191ULL);
                int s0 = (mirror_games * t) / num_threads;
                int s1 = (mirror_games * (t + 1)) / num_threads;
                const Policy* sp[4] = {&champ, &champ, &champ, &champ};
                for (int g = s0; g < s1; ++g) {
                    GameResult res = play_game(sp, rng);
                    for (int s = 0; s < 4; ++s) record_stats(seat_t[t], res, s);
                    record_telemetry(tel_t[t], res);
                }
            });
        }
        for (auto& th : ths) th.join();
    }
    PlayerStats m_agg;
    PieceTelemetry tel_agg;
    for (int t = 0; t < num_threads; ++t) {
        m_agg.merge(seat_t[t]);
        tel_agg.merge(tel_t[t]);
    }

    std::ofstream seat_csv("data/stage3_seat_order.csv");
    seat_csv << "seat,games,win_rate\n";
    for (int s = 0; s < 4; ++s) {
        double swr = m_agg.seat_wins[s] / m_agg.seat_games[s];
        std::cout << "  Seat " << (s + 1) << " (turn order " << (s + 1) << "): WR="
                  << std::fixed << std::setprecision(3) << (swr * 100.0) << "%\n";
        seat_csv << (s + 1) << "," << m_agg.seat_games[s] << "," << std::fixed << std::setprecision(6) << swr << "\n";
    }
    std::cout << "  Mirror Avg Score=" << std::setprecision(2) << (m_agg.score_sum / m_agg.games)
              << ", All-21=" << (100.0 * m_agg.all_placed / m_agg.games) << "%"
              << ", Mono-Last=" << (100.0 * m_agg.mono_last / m_agg.games) << "%\n";

    std::ofstream piece_csv("data/stage3_piece_order.csv");
    piece_csv << "piece_id,piece_name,size,awkwardness,avg_play_turn,win_avg_play_turn,unplaced_rate,win_unplaced_rate\n";
    for (int pid = 0; pid < NUM_PIECES; ++pid) {
        double avg_t = tel_agg.played_count[pid]
                     ? static_cast<double>(tel_agg.turn_sum[pid]) / tel_agg.played_count[pid] : 0.0;
        double w_avg_t = tel_agg.win_played_count[pid]
                       ? static_cast<double>(tel_agg.win_turn_sum[pid]) / tel_agg.win_played_count[pid] : 0.0;
        double unp = static_cast<double>(tel_agg.unplaced_count[pid]) / tel_agg.total_player_games;
        double w_unp = static_cast<double>(tel_agg.win_unplaced_count[pid]) / tel_agg.total_winner_games;
        piece_csv << pid << "," << lib.pieces[pid].name << "," << static_cast<int>(lib.pieces[pid].size)
                  << "," << std::fixed << std::setprecision(4) << lib.pieces[pid].awkwardness
                  << "," << avg_t << "," << w_avg_t << "," << unp << "," << w_unp << "\n";
    }

    // ---------------------------------------------------------------------
    // 3C. Turn-1 Opening Piece Study (21 pieces x 2,000 games = 42,000 games)
    // ---------------------------------------------------------------------
    std::cout << "\n=== Stage 3C: Turn-1 Opening Piece Study (21 pieces x 2,000 games = 42,000 games) ===\n";
    std::ofstream open_csv("data/stage3_opening_pieces.csv");
    open_csv << "piece_id,piece_name,size,games,win_rate,avg_score,all_placed_rate,mono_last_rate\n";
    int open_games = 2000;
    for (int pid = 0; pid < NUM_PIECES; ++pid) {
        std::vector<PlayerStats> ts(num_threads);
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t, pid]() {
                FastRNG rng(616101ULL + pid * 10007ULL + t * 313ULL);
                int s0 = (open_games * t) / num_threads;
                int s1 = (open_games * (t + 1)) / num_threads;
                const Policy* sp[4] = {&champ, &champ, &champ, &champ};
                for (int g = s0; g < s1; ++g) {
                    int seat = g & 3;
                    GameResult res = play_game(sp, rng, seat, pid);
                    record_stats(ts[t], res, seat);
                }
            });
        }
        for (auto& th : ths) th.join();
        PlayerStats tot;
        for (int t = 0; t < num_threads; ++t) tot.merge(ts[t]);
        double wr = tot.win_credit / tot.games;
        double sc = tot.score_sum / tot.games;
        open_csv << pid << "," << lib.pieces[pid].name << "," << static_cast<int>(lib.pieces[pid].size)
                 << "," << tot.games << "," << std::fixed << std::setprecision(6)
                 << wr << "," << sc << ","
                 << (static_cast<double>(tot.all_placed) / tot.games) << ","
                 << (static_cast<double>(tot.mono_last) / tot.games) << "\n";
    }
    std::cout << "  Saved Turn-1 opening results for all 21 pieces to data/stage3_opening_pieces.csv.\n";

    // ---------------------------------------------------------------------
    // 3D. Single-Feature Ablation Study (13 global + phase-flat ablation, 12,000 games each)
    // ---------------------------------------------------------------------
    std::cout << "\n=== Stage 3D: Single-Feature Ablation Study (12,000 games per ablation vs 3x Champion) ===\n";
    std::ofstream abl_csv("data/stage3_ablations.csv");
    abl_csv << "ablation,games,win_rate,delta_wr_vs_25,avg_score,all_placed_rate,mono_last_rate\n";
    int abl_games = 12000;

    auto run_ablation = [&](const std::string& label, const Policy& mod) {
        std::vector<PlayerStats> ts(num_threads);
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(717101ULL + std::hash<std::string>{}(label) + t * 1009ULL);
                int s0 = (abl_games * t) / num_threads;
                int s1 = (abl_games * (t + 1)) / num_threads;
                for (int g = s0; g < s1; ++g) {
                    int seat = g & 3;
                    const Policy* sp[4] = {&champ, &champ, &champ, &champ};
                    sp[seat] = &mod;
                    GameResult res = play_game(sp, rng);
                    record_stats(ts[t], res, seat);
                }
            });
        }
        for (auto& th : ths) th.join();
        PlayerStats tot;
        for (int t = 0; t < num_threads; ++t) tot.merge(ts[t]);
        double wr = tot.win_credit / tot.games;
        double sc = tot.score_sum / tot.games;
        std::cout << "  " << std::left << std::setw(28) << label
                  << " WR=" << std::fixed << std::setprecision(2) << (wr * 100.0) << "%"
                  << " (delta=" << std::showpos << ((wr - 0.25) * 100.0) << std::noshowpos << "%)"
                  << " Score=" << sc << "\n";
        abl_csv << label << "," << tot.games << "," << std::fixed << std::setprecision(6)
                << wr << "," << (wr - 0.25) << "," << sc << ","
                << (static_cast<double>(tot.all_placed) / tot.games) << ","
                << (static_cast<double>(tot.mono_last) / tot.games) << "\n";
    };

    // Zero out each of the 13 features across all 3 phases
    for (int f = 0; f < NUM_FEATURES; ++f) {
        Policy mod = champ;
        mod.set_all_phases(f, 0.0f);
        run_ablation(std::string("NO_") + FEATURE_NAMES[f], mod);
    }

    // Also test: No phase adaptation (average the 3 phases into a single static weight vector)
    {
        Policy flat = champ;
        for (int f = 0; f < NUM_FEATURES; ++f) {
            float avg = (champ.w[0][f] + champ.w[1][f] + champ.w[2][f]) / 3.0f;
            flat.set_all_phases(f, avg);
        }
        run_ablation("NO_PHASE_ADAPTATION", flat);
    }

    // ---------------------------------------------------------------------
    // 3E. Tactical 1-Round Lookahead Validation (2,000 games vs 3x Champion)
    // ---------------------------------------------------------------------
    std::cout << "\n=== Stage 3E: 1-Round Tactical Lookahead vs 3x Evolved_Champion (2,000 games) ===\n";
    Policy lookahead = champ;
    lookahead.name = "Lookahead_Champion";
    lookahead.use_lookahead = true;
    lookahead.lookahead_top_k = 6;
    lookahead.lookahead_surv_weight = 0.35f;

    int la_games = 2000;
    std::vector<PlayerStats> la_t(num_threads);
    std::vector<double> la_opp_sc(num_threads, 0.0);
    auto la_t0 = std::chrono::steady_clock::now();
    {
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(222201ULL + t * 9001ULL);
                int s0 = (la_games * t) / num_threads;
                int s1 = (la_games * (t + 1)) / num_threads;
                for (int g = s0; g < s1; ++g) {
                    int seat = g & 3;
                    const Policy* sp[4] = {&champ, &champ, &champ, &champ};
                    sp[seat] = &lookahead;
                    GameResult res = play_game(sp, rng);
                    record_stats(la_t[t], res, seat);
                    for (int s = 0; s < 4; ++s) if (s != seat) la_opp_sc[t] += res.scores[s];
                }
            });
        }
        for (auto& th : ths) th.join();
    }
    PlayerStats la_tot;
    double la_osc = 0.0;
    for (int t = 0; t < num_threads; ++t) { la_tot.merge(la_t[t]); la_osc += la_opp_sc[t]; }
    double la_secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - la_t0).count();
    double la_wr = la_tot.win_credit / la_tot.games;
    double la_sc = la_tot.score_sum / la_tot.games;
    double la_opp_avg = la_osc / (3.0 * la_tot.games);
    std::cout << "  Lookahead_Champion vs 3x Evolved_Champion: WR=" << std::fixed << std::setprecision(2)
              << (la_wr * 100.0) << "% (Score " << la_sc << " vs " << la_opp_avg
              << ", All21=" << (100.0 * la_tot.all_placed / la_tot.games) << "%, time="
              << std::setprecision(1) << la_secs << "s)\n";

    std::ofstream la_csv("data/stage3_lookahead.csv");
    la_csv << "games,lookahead_wr,lookahead_score,champ_score,lookahead_all21,lookahead_mono20\n";
    la_csv << la_tot.games << "," << std::fixed << std::setprecision(6)
           << la_wr << "," << la_sc << "," << la_opp_avg << ","
           << (static_cast<double>(la_tot.all_placed) / la_tot.games) << ","
           << (static_cast<double>(la_tot.mono_last) / la_tot.games) << "\n";

    return 0;
}

// =========================================================================
// MODE 4: HUMAN RULEBOOK VALIDATION (Tests a simple human-playable policy file)
// =========================================================================
int run_rulebook(const std::string& rulebook_path) {
    Policy champ = load_policy("data/evolved_champion.txt");
    Policy human = load_policy(rulebook_path);
    auto archetypes = build_archetypes();
    int num_threads = std::max(1u, std::thread::hardware_concurrency());

    std::cout << "=== Human Rulebook Validation (" << human.name << ") ===\n";

    // 1. Human Rulebook vs 3x Evolved Champion (16,000 games)
    int n_games = 16000;
    auto eval_1v3 = [&](const Policy& subject, const Policy& opp, uint64_t seed) {
        std::vector<PlayerStats> ts(num_threads);
        std::vector<double> osc(num_threads, 0.0);
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(seed + t * 4093ULL);
                int s0 = (n_games * t) / num_threads;
                int s1 = (n_games * (t + 1)) / num_threads;
                for (int g = s0; g < s1; ++g) {
                    int seat = g & 3;
                    const Policy* sp[4] = {&opp, &opp, &opp, &opp};
                    sp[seat] = &subject;
                    GameResult res = play_game(sp, rng);
                    record_stats(ts[t], res, seat);
                    for (int s = 0; s < 4; ++s) if (s != seat) osc[t] += res.scores[s];
                }
            });
        }
        for (auto& th : ths) th.join();
        PlayerStats tot;
        double osum = 0.0;
        for (int t = 0; t < num_threads; ++t) { tot.merge(ts[t]); osum += osc[t]; }
        return std::make_pair(tot, osum / (3.0 * tot.games));
    };

    std::ofstream rcsv("data/stage3_rulebook_validation.csv");
    rcsv << "matchup,games,human_wr,human_score,opp_score,human_all21,human_mono20\n";

    auto [st_ch, osc_ch] = eval_1v3(human, champ, 515101ULL);
    std::cout << "  vs 3x Evolved_Champion: WR=" << std::fixed << std::setprecision(2)
              << (100.0 * st_ch.win_credit / st_ch.games) << "% (Score "
              << (st_ch.score_sum / st_ch.games) << " vs " << osc_ch << ")\n";
    rcsv << "vs_3x_Evolved_Champion," << st_ch.games << "," << std::fixed << std::setprecision(6)
         << (st_ch.win_credit / st_ch.games) << "," << (st_ch.score_sum / st_ch.games) << "," << osc_ch << ","
         << (static_cast<double>(st_ch.all_placed) / st_ch.games) << ","
         << (static_cast<double>(st_ch.mono_last) / st_ch.games) << "\n";

    // Also test vs 3x Balanced_Human, Open_Corner_Expander, Aggressive_Blocker, Largest_First
    const std::vector<std::string> targets = {
        "Balanced_Human", "Open_Corner_Expander", "Corner_Maximizer",
        "Aggressive_Blocker", "Center_Rush", "Largest_First"
    };
    uint64_t seed_base = 525201ULL;
    for (const auto& tname : targets) {
        for (const auto& a : archetypes) {
            if (a.name == tname) {
                auto [st_a, osc_a] = eval_1v3(human, a, seed_base += 10000);
                std::cout << "  vs 3x " << std::left << std::setw(21) << a.name
                          << " WR=" << std::fixed << std::setprecision(2)
                          << (100.0 * st_a.win_credit / st_a.games) << "% (Score "
                          << (st_a.score_sum / st_a.games) << " vs " << osc_a << ")\n";
                rcsv << "vs_3x_" << a.name << "," << st_a.games << "," << std::fixed << std::setprecision(6)
                     << (st_a.win_credit / st_a.games) << "," << (st_a.score_sum / st_a.games) << "," << osc_a << ","
                     << (static_cast<double>(st_a.all_placed) / st_a.games) << ","
                     << (static_cast<double>(st_a.mono_last) / st_a.games) << "\n";
            }
        }
    }

    return 0;
}

int run_seatcheck() {
    auto archetypes = build_archetypes();
    Policy champ = load_policy("data/evolved_champion.txt");
    int num_threads = std::max(1u, std::thread::hardware_concurrency());
    int n_games = 20000;

    std::vector<Policy> tests;
    for (const auto& a : archetypes) {
        if (a.name == "Random" || a.name == "Largest_First" || a.name == "Corner_Maximizer" ||
            a.name == "Center_Rush" || a.name == "Balanced_Human") {
            tests.push_back(a);
        }
    }
    tests.push_back(champ);

    std::cout << "=== Mirror Seat-Order Diagnostic (20,000 games each) ===\n";
    std::ofstream out("data/stage3_seat_diagnostic.csv");
    out << "strategy,games,s1_wr,s2_wr,s3_wr,s4_wr,avg_score\n";
    for (const auto& pol : tests) {
        std::vector<PlayerStats> ts(num_threads);
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t]() {
                FastRNG rng(131313ULL + std::hash<std::string>{}(pol.name) + t * 65537ULL);
                int s0 = (n_games * t) / num_threads;
                int s1 = (n_games * (t + 1)) / num_threads;
                const Policy* sp[4] = {&pol, &pol, &pol, &pol};
                for (int g = s0; g < s1; ++g) {
                    GameResult res = play_game(sp, rng);
                    for (int s = 0; s < 4; ++s) record_stats(ts[t], res, s);
                }
            });
        }
        for (auto& th : ths) th.join();
        PlayerStats agg;
        for (int t = 0; t < num_threads; ++t) agg.merge(ts[t]);
        double s1 = agg.seat_wins[0] / agg.seat_games[0];
        double s2 = agg.seat_wins[1] / agg.seat_games[1];
        double s3 = agg.seat_wins[2] / agg.seat_games[2];
        double s4 = agg.seat_wins[3] / agg.seat_games[3];
        double sc = agg.score_sum / agg.games;
        std::cout << "  " << std::left << std::setw(20) << pol.name
                  << std::fixed << std::setprecision(2)
                  << " S1=" << s1 * 100 << "%  S2=" << s2 * 100
                  << "%  S3=" << s3 * 100 << "%  S4=" << s4 * 100
                  << "%  AvgScore=" << sc << "\n";
        out << pol.name << "," << n_games << "," << std::fixed << std::setprecision(6)
            << s1 << "," << s2 << "," << s3 << "," << s4 << "," << sc << "\n";
    }
    return 0;
}

int run_stage2_v2(int generations, int pop_size, int games_per_eval) {
    Policy v1 = load_policy("data/evolved_champion.txt");
    auto archetypes = build_archetypes();
    int num_threads = std::max(1u, std::thread::hardware_concurrency());

    // Strong opponents only: Balanced_Human, Corner_Maximizer, Center_Rush, Leader_Hunter, Aggressive_Blocker
    std::vector<Policy> strong_anchors;
    for (const auto& a : archetypes) {
        if (a.name == "Balanced_Human" || a.name == "Corner_Maximizer" ||
            a.name == "Center_Rush" || a.name == "Leader_Hunter" || a.name == "Aggressive_Blocker") {
            strong_anchors.push_back(a);
        }
    }
    const Policy& bh = archetypes.back();

    // Build ablation-informed clean seeds!
    Policy clean_flat = v1;
    for (int f = 0; f < NUM_FEATURES; ++f) {
        float avg = (v1.w[0][f] + v1.w[1][f] + v1.w[2][f]) / 3.0f;
        clean_flat.set_all_phases(f, avg);
    }
    clean_flat.set_all_phases(12, 0.0f); // remove harmful opp_edge_contact
    clean_flat.name = "Seed_CleanFlat";

    Policy clean_phased = v1;
    clean_phased.set_all_phases(12, 0.0f);
    clean_phased.set_all_phases(11, 0.0f);
    clean_phased.w[1][5] = 1.5f; // restore midgame open_corner_quality!
    clean_phased.w[0][2] = 0.0f; // stop penalizing Z5/W on turn 1
    clean_phased.name = "Seed_CleanPhased";

    FastRNG master_rng(20261127ULL);
    std::vector<Policy> pop(pop_size);
    pop[0] = v1;
    pop[1] = clean_flat;
    pop[2] = clean_phased;
    pop[3] = bh;
    for (int i = 4; i < pop_size; ++i) {
        pop[i] = (i % 3 == 0) ? clean_flat : ((i % 3 == 1) ? clean_phased : v1);
        pop[i].name = "V2_" + std::to_string(i);
        for (int ph = 0; ph < NUM_PHASES; ++ph) {
            for (int f = 0; f < NUM_FEATURES; ++f) {
                pop[i].w[ph][f] += static_cast<float>(master_rng.next_normal() * FEATURE_MUT_SCALE[f] * 0.7);
            }
        }
    }

    std::vector<Policy> hall_of_fame = {v1, clean_flat, clean_phased, bh};

    std::cout << "=== Stage 2 v2: High-Precision Self-Play Refinement ===\n"
              << "Generations: " << generations << ", Pop: " << pop_size
              << ", Games/Candidate: " << games_per_eval
              << " (~" << (static_cast<uint64_t>(generations) * pop_size * games_per_eval)
              << " games on " << num_threads << " threads)\n";

    std::ofstream evo_csv("data/stage2_v2_evolution.csv");
    evo_csv << "gen,best_wr_league,best_score,wr_vs_3x_v1,wr_vs_3x_bh,sigma\n";

    auto t0 = std::chrono::steady_clock::now();
    Policy best_overall = clean_flat;
    double best_v1_wr = 0.0;

    for (int gen = 0; gen < generations; ++gen) {
        std::vector<Policy> elites;
        int n_elites = std::min(6, pop_size);
        for (int i = 0; i < n_elites; ++i) elites.push_back(pop[i]);

        std::vector<double> fitness(pop_size, 0.0);
        std::vector<double> wr_arr(pop_size, 0.0);
        std::vector<double> sc_arr(pop_size, 0.0);

        std::atomic<int> next_c{0};
        std::vector<std::thread> ths;
        for (int t = 0; t < num_threads; ++t) {
            ths.emplace_back([&, t, gen]() {
                while (true) {
                    int ci = next_c.fetch_add(1);
                    if (ci >= pop_size) break;
                    FastRNG rng(991101ULL + static_cast<uint64_t>(gen) * 100019ULL + ci * 1013ULL + t * 29ULL);
                    double wsum = 0.0, ssum = 0.0;
                    for (int g = 0; g < games_per_eval; ++g) {
                        int seat = g & 3;
                        const Policy* sp[4];
                        sp[seat] = &pop[ci];
                        // 55% current elites, 30% HoF (including v1), 15% strong anchors
                        for (int s = 0; s < 4; ++s) {
                            if (s == seat) continue;
                            double r = rng.next_double();
                            if (r < 0.55) {
                                sp[s] = &elites[rng.next_int(static_cast<int>(elites.size()))];
                            } else if (r < 0.85) {
                                sp[s] = &hall_of_fame[rng.next_int(static_cast<int>(hall_of_fame.size()))];
                            } else {
                                sp[s] = &strong_anchors[rng.next_int(static_cast<int>(strong_anchors.size()))];
                            }
                        }
                        GameResult res = play_game(sp, rng);
                        wsum += res.win_credit[seat];
                        ssum += res.scores[seat];
                    }
                    wr_arr[ci] = wsum / games_per_eval;
                    sc_arr[ci] = ssum / games_per_eval;
                    fitness[ci] = wr_arr[ci] + 0.0005 * sc_arr[ci];
                }
            });
        }
        for (auto& th : ths) th.join();

        std::vector<int> order(pop_size);
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin(), order.end(), [&](int a, int b) { return fitness[a] > fitness[b]; });

        const Policy& gbest = pop[order[0]];
        double wr_v1 = 0.0, wr_bh = 0.0;

        if (gen % 5 == 0 || gen == generations - 1) {
            auto eval_vs = [&](const Policy& opp, int ng, uint64_t sd) {
                std::vector<double> tw(num_threads, 0.0);
                std::vector<std::thread> bth;
                for (int t = 0; t < num_threads; ++t) {
                    bth.emplace_back([&, t]() {
                        FastRNG rng(sd + t * 503ULL);
                        int s0 = (ng * t) / num_threads, s1 = (ng * (t + 1)) / num_threads;
                        for (int g = s0; g < s1; ++g) {
                            int seat = g & 3;
                            const Policy* sp[4] = {&opp, &opp, &opp, &opp};
                            sp[seat] = &gbest;
                            tw[t] += play_game(sp, rng).win_credit[seat];
                        }
                    });
                }
                for (auto& th : bth) th.join();
                return std::accumulate(tw.begin(), tw.end(), 0.0) / ng;
            };
            wr_v1 = eval_vs(v1, 2000, 444401ULL + gen * 7717ULL);
            wr_bh = eval_vs(bh, 2000, 555501ULL + gen * 7717ULL);
            if (wr_v1 > best_v1_wr) {
                best_v1_wr = wr_v1;
                best_overall = gbest;
            }
            hall_of_fame.push_back(gbest);
            if (hall_of_fame.size() > 16) hall_of_fame.erase(hall_of_fame.begin() + 4);
            double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::cout << "Gen " << std::setw(2) << gen
                      << " | League WR: " << std::fixed << std::setprecision(2) << (wr_arr[order[0]] * 100.0) << "%"
                      << " | Score: " << std::setw(6) << sc_arr[order[0]]
                      << " | vs 3x v1: " << (wr_v1 * 100.0) << "%"
                      << " | vs 3x BH: " << (wr_bh * 100.0) << "%"
                      << " | " << std::setprecision(1) << el << "s\n";
        }

        double prog = static_cast<double>(gen) / std::max(1, generations - 1);
        double sigma = 0.45 * std::pow(0.15, prog);
        evo_csv << gen << "," << std::fixed << std::setprecision(6)
                << wr_arr[order[0]] << "," << sc_arr[order[0]] << ","
                << wr_v1 << "," << wr_bh << "," << sigma << "\n";
        if (gen == generations - 1) break;

        std::vector<Policy> next_pop;
        next_pop.reserve(pop_size);
        for (int i = 0; i < n_elites; ++i) next_pop.push_back(pop[order[i]]);

        // Elite centroid
        {
            Policy c("Centroid");
            for (int ph = 0; ph < NUM_PHASES; ++ph)
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    float s = 0.0f;
                    for (int k = 0; k < n_elites; ++k) s += pop[order[k]].w[ph][f];
                    c.w[ph][f] = s / static_cast<float>(n_elites);
                }
            next_pop.push_back(c);
        }

        while (static_cast<int>(next_pop.size()) < pop_size) {
            int p1 = order[master_rng.next_int(n_elites)];
            int p2 = order[master_rng.next_int(n_elites)];
            Policy ch("V2G" + std::to_string(gen + 1));
            bool sparse = (master_rng.next_double() < 0.4);
            for (int ph = 0; ph < NUM_PHASES; ++ph) {
                for (int f = 0; f < NUM_FEATURES; ++f) {
                    // Slight L2 shrinkage (0.985) naturally zeros out noisy features!
                    float val = 0.985f * ((master_rng.next_double() < 0.5) ? pop[p1].w[ph][f] : pop[p2].w[ph][f]);
                    if (!sparse || master_rng.next_double() < 0.25) {
                        val += static_cast<float>(master_rng.next_normal() * FEATURE_MUT_SCALE[f] * sigma);
                    }
                    val = std::max(-25.0f, std::min(25.0f, val));
                    ch.w[ph][f] = val;
                }
            }
            next_pop.push_back(ch);
        }
        pop = std::move(next_pop);
    }

    // Finalist selection (16,000 games among top 6 + best_overall + top4_centroid)
    std::vector<Policy> fins;
    for (int i = 0; i < 6 && i < pop_size; ++i) fins.push_back(pop[i]);
    fins.push_back(best_overall);
    {
        Policy c("Top4_Centroid");
        for (int ph = 0; ph < NUM_PHASES; ++ph)
            for (int f = 0; f < NUM_FEATURES; ++f) {
                float s = 0.0f;
                for (int k = 0; k < 4; ++k) s += pop[k].w[ph][f];
                c.w[ph][f] = s * 0.25f;
            }
        fins.push_back(c);
    }
    int F = static_cast<int>(fins.size());
    int fg = 16000;
    std::vector<std::vector<PlayerStats>> fs(num_threads, std::vector<PlayerStats>(F));
    std::vector<std::thread> fth;
    for (int t = 0; t < num_threads; ++t) {
        fth.emplace_back([&, t]() {
            FastRNG rng(828201ULL + t * 3571ULL);
            int s0 = (fg * t) / num_threads, s1 = (fg * (t + 1)) / num_threads;
            std::vector<int> idx(F);
            std::iota(idx.begin(), idx.end(), 0);
            for (int g = s0; g < s1; ++g) {
                for (int s = 0; s < 4; ++s) std::swap(idx[s], idx[s + rng.next_int(F - s)]);
                const Policy* sp[4] = {&fins[idx[0]], &fins[idx[1]], &fins[idx[2]], &fins[idx[3]]};
                GameResult res = play_game(sp, rng);
                for (int s = 0; s < 4; ++s) record_stats(fs[t][idx[s]], res, s);
            }
        });
    }
    for (auto& th : fth) th.join();
    std::vector<PlayerStats> fagg(F);
    for (int t = 0; t < num_threads; ++t)
        for (int i = 0; i < F; ++i) fagg[i].merge(fs[t][i]);

    int best_f = 0;
    double best_wr = -1.0;
    std::cout << "\n=== Stage 2 v2 Finalists ===\n";
    for (int i = 0; i < F; ++i) {
        double wr = fagg[i].win_credit / fagg[i].games;
        double sc = fagg[i].score_sum / fagg[i].games;
        std::cout << "  Fin " << i << " (" << fins[i].name << "): WR="
                  << std::fixed << std::setprecision(2) << wr * 100 << "% Score=" << sc << "\n";
        if (wr > best_wr) { best_wr = wr; best_f = i; }
    }

    Policy champ = fins[best_f];
    champ.name = "Evolved_Champion";
    // Normalize L2 = 10 per phase
    for (int ph = 0; ph < NUM_PHASES; ++ph) {
        double l2 = 0.0;
        for (int f = 0; f < NUM_FEATURES; ++f) l2 += champ.w[ph][f] * champ.w[ph][f];
        l2 = std::sqrt(l2);
        if (l2 > 1e-6)
            for (int f = 0; f < NUM_FEATURES; ++f)
                champ.w[ph][f] = static_cast<float>((champ.w[ph][f] / l2) * 10.0);
    }

    // Backup v1 and save refined v2 as primary evolved_champion.txt
    save_policy(v1, "data/evolved_champion_v1.txt");
    save_policy(champ, "data/evolved_champion.txt");

    std::ofstream wcsv("data/evolved_champion_weights.csv");
    wcsv << "feature,opening,midgame,endgame\n";
    std::cout << "\n=== Refined Evolved Champion v2 Normalized Weights (L2=10 per phase) ===\n";
    std::cout << std::left << std::setw(24) << "Feature"
              << std::right << std::setw(10) << "Opening"
              << std::setw(10) << "Midgame"
              << std::setw(10) << "Endgame" << "\n";
    std::cout << std::string(54, '-') << "\n";
    for (int f = 0; f < NUM_FEATURES; ++f) {
        std::cout << std::left << std::setw(24) << FEATURE_NAMES[f]
                  << std::right << std::fixed << std::setprecision(3)
                  << std::setw(10) << champ.w[0][f]
                  << std::setw(10) << champ.w[1][f]
                  << std::setw(10) << champ.w[2][f] << "\n";
        wcsv << FEATURE_NAMES[f] << "," << std::fixed << std::setprecision(6)
             << champ.w[0][f] << "," << champ.w[1][f] << "," << champ.w[2][f] << "\n";
    }
    return 0;
}

int run_export_game() {
    Policy champ = load_policy("data/evolved_champion.txt");
    auto archetypes = build_archetypes();
    const Policy& bh = archetypes.back(); // Balanced_Human
    const auto& lib = PieceLibrary::instance();

    // Find a real game where Blue (Seat 0, Evolved_Champion) clears all 21 pieces with I1 last (+20)
    // against 3x Balanced_Human, showcasing the full W->F->X opening and endgame finish!
    for (uint64_t seed = 1000; seed < 50000; ++seed) {
        FastRNG rng(seed);
        GameState st;
        st.reset();
        const Policy* sp[4] = {&champ, &bh, &bh, &bh};

        struct RecMove {
            int p;
            int pid;
            int oi;
            int r0;
            int c0;
            int rem_sq[4];
            int corners[4];
        };
        std::vector<RecMove> hist;
        std::vector<Move> moves;
        moves.reserve(512);

        int turn_idx = 0;
        while (!st.is_game_over()) {
            int p = turn_idx & 3;
            turn_idx++;
            if (st.passed[p]) continue;
            st.generate_moves(p, moves);
            if (moves.empty()) {
                st.passed[p] = true;
                continue;
            }
            Move mv = choose_move(st, p, *sp[p], moves, rng);
            st.apply_move(p, mv);
            RecMove rm{p, mv.piece_id, mv.ori_idx, mv.r0, mv.c0, {}, {}};
            for (int q = 0; q < 4; ++q) {
                rm.rem_sq[q] = st.rem_squares[q];
                int cnt = 0;
                for (int r = 0; r < BOARD_SIZE; ++r) cnt += __builtin_popcount(st.p_corners[q][r]);
                rm.corners[q] = cnt;
            }
            hist.push_back(rm);
        }

        if (st.score(0) == 20 && st.score(1) > -20 && st.score(2) > -20 && st.score(3) > -20) {
            std::ofstream out("data/sample_game.json");
            out << "{\n";
            out << "  \"seed\": " << seed << ",\n";
            out << "  \"players\": [\"Evolved Champion (Blue)\", \"Balanced Human (Yellow)\", \"Balanced Human (Red)\", \"Balanced Human (Green)\"],\n";
            out << "  \"final_scores\": [" << st.score(0) << ", " << st.score(1) << ", " << st.score(2) << ", " << st.score(3) << "],\n";
            out << "  \"moves\": [\n";
            for (size_t i = 0; i < hist.size(); ++i) {
                const auto& m = hist[i];
                const Orientation& ori = lib.pieces[m.pid].orientations[m.oi];
                out << "    {\"p\":" << m.p << ",\"piece\":\"" << lib.pieces[m.pid].name << "\",\"cells\":[";
                for (int k = 0; k < ori.size; ++k) {
                    out << "[" << (m.r0 + ori.cells[k].r) << "," << (m.c0 + ori.cells[k].c) << "]";
                    if (k + 1 < ori.size) out << ",";
                }
                out << "],\"rem\":[" << m.rem_sq[0] << "," << m.rem_sq[1] << "," << m.rem_sq[2] << "," << m.rem_sq[3]
                    << "],\"crn\":[" << m.corners[0] << "," << m.corners[1] << "," << m.corners[2] << "," << m.corners[3] << "]}";
                out << (i + 1 < hist.size() ? ",\n" : "\n");
            }
            out << "  ]\n}\n";
            std::cout << "Exported +20 Champion game (seed=" << seed << ", moves=" << hist.size()
                      << ", scores=[" << st.score(0) << "," << st.score(1) << "," << st.score(2) << "," << st.score(3) << "]) to data/sample_game.json\n";
            return 0;
        }
    }
    std::cerr << "Could not find matching sample game.\n";
    return 1;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "Usage: blokus_sim [--test | --stage1 [games] | --stage2 [gens pop gpe] | --stage2_v2 [gens pop gpe] | --stage3 | --seatcheck | --rulebook <path> | --export-game]\n";
        return 1;
    }
    std::string mode = argv[1];
    if (mode == "--test") {
        return run_tests();
    } else if (mode == "--stage1") {
        int games = (argc >= 3) ? std::stoi(argv[2]) : 120000;
        return run_stage1(games);
    } else if (mode == "--stage2") {
        int gens = (argc >= 3) ? std::stoi(argv[2]) : 80;
        int pop = (argc >= 4) ? std::stoi(argv[3]) : 40;
        int gpe = (argc >= 5) ? std::stoi(argv[4]) : 240;
        return run_stage2(gens, pop, gpe);
    } else if (mode == "--stage2_v2") {
        int gens = (argc >= 3) ? std::stoi(argv[2]) : 35;
        int pop = (argc >= 4) ? std::stoi(argv[3]) : 32;
        int gpe = (argc >= 5) ? std::stoi(argv[4]) : 480;
        return run_stage2_v2(gens, pop, gpe);
    } else if (mode == "--stage3") {
        return run_stage3();
    } else if (mode == "--seatcheck") {
        return run_seatcheck();
    } else if (mode == "--rulebook" && argc >= 3) {
        return run_rulebook(argv[2]);
    } else if (mode == "--export-game") {
        return run_export_game();
    } else {
        std::cerr << "Unknown mode: " << mode << "\n";
        return 1;
    }
}
