#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <random>
#include <set>
#include <string>
#include <vector>

namespace blokus {

constexpr int BOARD_SIZE = 20;
constexpr int NUM_PLAYERS = 4;
constexpr int NUM_PIECES = 21;
constexpr uint32_t ROW_MASK = (1u << BOARD_SIZE) - 1u; // 0xFFFFF

// Fast deterministic PRNG (xoshiro128++ / splitmix64)
struct FastRNG {
    uint64_t s[2];

    explicit FastRNG(uint64_t seed = 0x9e3779b97f4a7c15ULL) {
        s[0] = splitmix64(seed);
        s[1] = splitmix64(seed);
    }

    static uint64_t splitmix64(uint64_t& x) {
        uint64_t z = (x += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }

    inline uint64_t next_u64() {
        uint64_t s0 = s[0];
        uint64_t s1 = s[1];
        uint64_t result = s0 + s1;
        s1 ^= s0;
        s[0] = ((s0 << 55) | (s0 >> 9)) ^ s1 ^ (s1 << 14);
        s[1] = (s1 << 36) | (s1 >> 28);
        return result;
    }

    inline uint32_t next_u32() { return static_cast<uint32_t>(next_u64() >> 32); }

    inline int next_int(int bound) {
        return static_cast<int>(next_u64() % static_cast<uint64_t>(bound));
    }

    inline double next_double() {
        return (next_u64() >> 11) * (1.0 / 9007199254740992.0);
    }

    inline double next_normal() {
        // Box-Muller
        double u1 = next_double();
        if (u1 < 1e-12) u1 = 1e-12;
        double u2 = next_double();
        return std::sqrt(-2.0 * std::log(u1)) * std::cos(6.28318530717958647692 * u2);
    }
};

struct Cell {
    int8_t r;
    int8_t c;
};

struct Orientation {
    uint8_t piece_id;
    uint8_t size;
    uint8_t height;
    uint8_t width;
    uint8_t sum_r;
    uint8_t sum_c;
    uint32_t mask[5];      // row bits 0..width-1 for dr = 0..height-1
    uint32_t orth_mask[7]; // shifted (+1 row, +1 col): piece + orthogonal neighbors
    uint32_t diag_mask[7]; // shifted (+1 row, +1 col): diagonal neighbors excluding orth_mask
    Cell cells[5];
};

struct PieceDef {
    uint8_t id;
    std::string name;
    uint8_t size;
    uint8_t num_orientations;
    float awkwardness;
    Orientation orientations[8];
};

struct Move {
    uint8_t piece_id;
    uint8_t ori_idx;
    uint8_t r0;
    uint8_t c0;

    bool operator==(const Move& o) const {
        return piece_id == o.piece_id && ori_idx == o.ori_idx && r0 == o.r0 && c0 == o.c0;
    }
    bool operator<(const Move& o) const {
        if (piece_id != o.piece_id) return piece_id < o.piece_id;
        if (ori_idx != o.ori_idx) return ori_idx < o.ori_idx;
        if (r0 != o.r0) return r0 < o.r0;
        return c0 < o.c0;
    }
};

inline uint32_t shift_ext_mask(uint32_t m, int c0) {
    if (c0 == 0) return (m >> 1) & ROW_MASK;
    return (m << (c0 - 1)) & ROW_MASK;
}

class PieceLibrary {
public:
    PieceDef pieces[NUM_PIECES];
    float center_table[BOARD_SIZE][BOARD_SIZE];
    int total_orientations = 0;

    static const PieceLibrary& instance() {
        static PieceLibrary lib;
        return lib;
    }

private:
    PieceLibrary() {
        // Precompute center proximity score: 1.0 at center (9.5, 9.5), 0.0 at corners
        for (int r = 0; r < BOARD_SIZE; ++r) {
            for (int c = 0; c < BOARD_SIZE; ++c) {
                double dr = std::abs(r - 9.5);
                double dc = std::abs(c - 9.5);
                // Normalized Manhattan closeness: max dr+dc = 19.0
                center_table[r][c] = static_cast<float>(1.0 - (dr + dc) / 19.0);
            }
        }

        struct RawPiece {
            const char* name;
            std::vector<std::pair<int, int>> cells;
        };

        // All 21 canonical free polyominoes (sizes 1..5, total 89 squares)
        const std::vector<RawPiece> raw = {
            {"I1", {{0,0}}},
            {"I2", {{0,0},{0,1}}},
            {"I3", {{0,0},{0,1},{0,2}}},
            {"V3", {{0,0},{1,0},{1,1}}},
            {"I4", {{0,0},{0,1},{0,2},{0,3}}},
            {"O4", {{0,0},{0,1},{1,0},{1,1}}},
            {"T4", {{0,0},{0,1},{0,2},{1,1}}},
            {"L4", {{0,0},{1,0},{2,0},{2,1}}},
            {"Z4", {{0,0},{0,1},{1,1},{1,2}}},
            {"F",  {{0,1},{0,2},{1,0},{1,1},{2,1}}},
            {"I5", {{0,0},{0,1},{0,2},{0,3},{0,4}}},
            {"L5", {{0,0},{1,0},{2,0},{3,0},{3,1}}},
            {"N",  {{0,1},{1,1},{2,0},{2,1},{3,0}}},
            {"P",  {{0,0},{0,1},{1,0},{1,1},{2,0}}},
            {"T5", {{0,0},{0,1},{0,2},{1,1},{2,1}}},
            {"U",  {{0,0},{0,2},{1,0},{1,1},{1,2}}},
            {"V5", {{0,0},{1,0},{2,0},{2,1},{2,2}}},
            {"W",  {{0,0},{1,0},{1,1},{2,1},{2,2}}},
            {"X",  {{0,1},{1,0},{1,1},{1,2},{2,1}}},
            {"Y",  {{0,1},{1,0},{1,1},{2,1},{3,1}}},
            {"Z5", {{0,0},{0,1},{1,1},{2,1},{2,2}}},
        };

        total_orientations = 0;
        for (int pid = 0; pid < NUM_PIECES; ++pid) {
            PieceDef& pd = pieces[pid];
            pd.id = static_cast<uint8_t>(pid);
            pd.name = raw[pid].name;
            pd.size = static_cast<uint8_t>(raw[pid].cells.size());

            std::set<std::vector<std::pair<int, int>>> seen;
            int ori_count = 0;

            for (int flip = 0; flip < 2; ++flip) {
                for (int rot = 0; rot < 4; ++rot) {
                    std::vector<std::pair<int, int>> pts = raw[pid].cells;
                    for (auto& pt : pts) {
                        int r = pt.first;
                        int c = pt.second;
                        if (flip) c = -c;
                        for (int k = 0; k < rot; ++k) {
                            int nr = c;
                            int nc = -r;
                            r = nr;
                            c = nc;
                        }
                        pt = {r, c};
                    }
                    int min_r = 100, min_c = 100;
                    for (auto& pt : pts) {
                        min_r = std::min(min_r, pt.first);
                        min_c = std::min(min_c, pt.second);
                    }
                    for (auto& pt : pts) {
                        pt.first -= min_r;
                        pt.second -= min_c;
                    }
                    std::sort(pts.begin(), pts.end());

                    if (seen.insert(pts).second) {
                        Orientation& ori = pd.orientations[ori_count++];
                        std::memset(&ori, 0, sizeof(Orientation));
                        ori.piece_id = static_cast<uint8_t>(pid);
                        ori.size = pd.size;
                        int max_r = 0, max_c = 0;
                        int sr = 0, sc = 0;
                        for (int i = 0; i < pd.size; ++i) {
                            int r = pts[i].first;
                            int c = pts[i].second;
                            ori.cells[i] = {static_cast<int8_t>(r), static_cast<int8_t>(c)};
                            ori.mask[r] |= (1u << c);
                            max_r = std::max(max_r, r);
                            max_c = std::max(max_c, c);
                            sr += r;
                            sc += c;

                            // Shifted (+1, +1) coordinates for orth and diag masks
                            int er = r + 1;
                            int ec = c + 1;
                            ori.orth_mask[er]     |= (1u << ec);
                            ori.orth_mask[er - 1] |= (1u << ec);
                            ori.orth_mask[er + 1] |= (1u << ec);
                            ori.orth_mask[er]     |= (1u << (ec - 1));
                            ori.orth_mask[er]     |= (1u << (ec + 1));

                            ori.diag_mask[er - 1] |= (1u << (ec - 1));
                            ori.diag_mask[er - 1] |= (1u << (ec + 1));
                            ori.diag_mask[er + 1] |= (1u << (ec - 1));
                            ori.diag_mask[er + 1] |= (1u << (ec + 1));
                        }
                        ori.height = static_cast<uint8_t>(max_r + 1);
                        ori.width = static_cast<uint8_t>(max_c + 1);
                        ori.sum_r = static_cast<uint8_t>(sr);
                        ori.sum_c = static_cast<uint8_t>(sc);

                        for (int er = 0; er < 7; ++er) {
                            ori.diag_mask[er] &= ~ori.orth_mask[er];
                        }
                    }
                }
            }
            pd.num_orientations = static_cast<uint8_t>(ori_count);
            total_orientations += ori_count;

            // Compute structural awkwardness from canonical orientation 0
            int h = pd.orientations[0].height;
            int w = pd.orientations[0].width;
            int bbox = h * w;
            int max_dim = std::max(h, w);
            float sym_pen = (pd.num_orientations == 1 && pd.size >= 4) ? 0.5f : 0.0f;
            pd.awkwardness = (bbox / 9.0f) + ((bbox - pd.size) / 4.0f) + ((max_dim - 1) * 0.20f) + sym_pen;
        }
    }
};

constexpr int START_R[NUM_PLAYERS] = {0, 0, 19, 19};
constexpr int START_C[NUM_PLAYERS] = {0, 19, 19, 0};

struct GameState {
    uint32_t all_occ[BOARD_SIZE];
    uint32_t p_occ[NUM_PLAYERS][BOARD_SIZE];
    uint32_t p_blocked[NUM_PLAYERS][BOARD_SIZE];
    uint32_t p_corners[NUM_PLAYERS][BOARD_SIZE];

    uint32_t rem_pieces[NUM_PLAYERS]; // bitmask of remaining pieces (bits 0..20)
    uint8_t rem_squares[NUM_PLAYERS]; // remaining unplaced squares (starts at 89)
    uint8_t pieces_placed[NUM_PLAYERS];
    int8_t last_piece[NUM_PLAYERS];   // piece_id of last piece placed (-1 if none)
    bool passed[NUM_PLAYERS];

    void reset() {
        std::memset(all_occ, 0, sizeof(all_occ));
        std::memset(p_occ, 0, sizeof(p_occ));
        std::memset(p_blocked, 0, sizeof(p_blocked));
        std::memset(p_corners, 0, sizeof(p_corners));

        for (int p = 0; p < NUM_PLAYERS; ++p) {
            rem_pieces[p] = (1u << NUM_PIECES) - 1u;
            rem_squares[p] = 89;
            pieces_placed[p] = 0;
            last_piece[p] = -1;
            passed[p] = false;
            p_corners[p][START_R[p]] = (1u << START_C[p]);
        }
    }

    inline bool is_game_over() const {
        return passed[0] && passed[1] && passed[2] && passed[3];
    }

    // Official Blokus score
    inline int score(int p) const {
        if (rem_pieces[p] == 0) {
            return (last_piece[p] == 0) ? 20 : 15; // piece 0 is I1 (monomino)
        }
        return -static_cast<int>(rem_squares[p]);
    }

    void apply_move(int p, const Move& mv) {
        const auto& lib = PieceLibrary::instance();
        const Orientation& ori = lib.pieces[mv.piece_id].orientations[mv.ori_idx];
        const int r0 = mv.r0;
        const int c0 = mv.c0;
        const int h = ori.height;

        // 1. Update occupancy & opponent masks for rows [r0 .. r0+h-1]
        for (int dr = 0; dr < h; ++dr) {
            int br = r0 + dr;
            uint32_t pm = ori.mask[dr] << c0;
            all_occ[br] |= pm;
            p_occ[p][br] |= pm;
            for (int q = 0; q < NUM_PLAYERS; ++q) {
                if (q != p) {
                    p_blocked[q][br] |= pm;
                    p_corners[q][br] &= ~pm;
                }
            }
        }

        // 2. Update player p's blocked & corners for rows [r0-1 .. r0+h]
        for (int r_off = 0; r_off <= h + 1; ++r_off) {
            int br = r0 + r_off - 1;
            if (br < 0 || br >= BOARD_SIZE) continue;
            uint32_t o_sh = shift_ext_mask(ori.orth_mask[r_off], c0);
            uint32_t d_sh = shift_ext_mask(ori.diag_mask[r_off], c0);

            uint32_t old_b = p_blocked[p][br];
            p_blocked[p][br] = old_b | o_sh;
            p_corners[p][br] = (p_corners[p][br] & ~o_sh) | (d_sh & ~old_b);
        }

        // 3. Update piece inventory
        rem_pieces[p] &= ~(1u << mv.piece_id);
        rem_squares[p] -= ori.size;
        pieces_placed[p]++;
        last_piece[p] = static_cast<int8_t>(mv.piece_id);
        if (rem_pieces[p] == 0) {
            passed[p] = true;
        }
    }

    // Generate all unique legal moves for player p
    void generate_moves(int p, std::vector<Move>& out) const {
        out.clear();
        if (passed[p] || rem_pieces[p] == 0) return;

        // Extract active corner coordinates once
        int corner_r[256];
        int corner_c[256];
        int num_corners = 0;
        for (int r = 0; r < BOARD_SIZE; ++r) {
            uint32_t m = p_corners[p][r];
            while (m) {
                int c = __builtin_ctz(m);
                corner_r[num_corners] = r;
                corner_c[num_corners] = c;
                num_corners++;
                m &= (m - 1);
            }
        }
        if (num_corners == 0) return;

        const auto& lib = PieceLibrary::instance();
        const uint32_t* blocked = p_blocked[p];

        // Stamp array to deduplicate placements covering multiple corners in O(1)
        uint32_t seen[BOARD_SIZE * BOARD_SIZE];
        std::memset(seen, 0, sizeof(seen));
        uint32_t stamp = 0;

        uint32_t rem = rem_pieces[p];
        while (rem) {
            int pid = __builtin_ctz(rem);
            rem &= (rem - 1);
            const PieceDef& pd = lib.pieces[pid];

            for (int oi = 0; oi < pd.num_orientations; ++oi) {
                const Orientation& ori = pd.orientations[oi];
                const int max_r0 = BOARD_SIZE - ori.height;
                const int max_c0 = BOARD_SIZE - ori.width;
                const int sz = ori.size;
                ++stamp;

                for (int ci = 0; ci < num_corners; ++ci) {
                    const int cr = corner_r[ci];
                    const int cc = corner_c[ci];
                    for (int k = 0; k < sz; ++k) {
                        int r0 = cr - ori.cells[k].r;
                        int c0 = cc - ori.cells[k].c;
                        if (r0 < 0 || r0 > max_r0 || c0 < 0 || c0 > max_c0) continue;

                        int pos_idx = r0 * BOARD_SIZE + c0;
                        if (seen[pos_idx] == stamp) continue;
                        seen[pos_idx] = stamp;

                        bool ok = true;
                        for (int dr = 0; dr < ori.height; ++dr) {
                            if (blocked[r0 + dr] & (ori.mask[dr] << c0)) {
                                ok = false;
                                break;
                            }
                        }
                        if (ok) {
                            out.push_back({static_cast<uint8_t>(pid), static_cast<uint8_t>(oi),
                                           static_cast<uint8_t>(r0), static_cast<uint8_t>(c0)});
                        }
                    }
                }
            }
        }
    }

    // Independent brute-force move generator (for exhaustive unit testing only)
    void generate_moves_bruteforce(int p, std::vector<Move>& out) const {
        out.clear();
        if (passed[p] || rem_pieces[p] == 0) return;

        int grid[BOARD_SIZE][BOARD_SIZE];
        for (int r = 0; r < BOARD_SIZE; ++r) {
            for (int c = 0; c < BOARD_SIZE; ++c) {
                grid[r][c] = -1;
                for (int q = 0; q < NUM_PLAYERS; ++q) {
                    if (p_occ[q][r] & (1u << c)) {
                        grid[r][c] = q;
                    }
                }
            }
        }

        const auto& lib = PieceLibrary::instance();
        bool is_first = (pieces_placed[p] == 0);

        for (int pid = 0; pid < NUM_PIECES; ++pid) {
            if (!(rem_pieces[p] & (1u << pid))) continue;
            const PieceDef& pd = lib.pieces[pid];
            for (int oi = 0; oi < pd.num_orientations; ++oi) {
                const Orientation& ori = pd.orientations[oi];
                for (int r0 = 0; r0 <= BOARD_SIZE - ori.height; ++r0) {
                    for (int c0 = 0; c0 <= BOARD_SIZE - ori.width; ++c0) {
                        bool valid = true;
                        bool touches_corner = false;
                        bool covers_start = false;

                        for (int k = 0; k < ori.size; ++k) {
                            int r = r0 + ori.cells[k].r;
                            int c = c0 + ori.cells[k].c;
                            if (grid[r][c] != -1) { valid = false; break; }
                            if (r == START_R[p] && c == START_C[p]) covers_start = true;

                            // Check orthogonal adjacency to own pieces
                            const int dr4[4] = {-1, 1, 0, 0};
                            const int dc4[4] = {0, 0, -1, 1};
                            for (int d = 0; d < 4; ++d) {
                                int nr = r + dr4[d], nc = c + dc4[d];
                                if (nr >= 0 && nr < BOARD_SIZE && nc >= 0 && nc < BOARD_SIZE) {
                                    if (grid[nr][nc] == p) { valid = false; break; }
                                }
                            }
                            if (!valid) break;

                            // Check diagonal adjacency to own pieces
                            const int drd[4] = {-1, -1, 1, 1};
                            const int dcd[4] = {-1, 1, -1, 1};
                            for (int d = 0; d < 4; ++d) {
                                int nr = r + drd[d], nc = c + dcd[d];
                                if (nr >= 0 && nr < BOARD_SIZE && nc >= 0 && nc < BOARD_SIZE) {
                                    if (grid[nr][nc] == p) touches_corner = true;
                                }
                            }
                        }

                        if (!valid) continue;
                        if (is_first ? covers_start : touches_corner) {
                            out.push_back({static_cast<uint8_t>(pid), static_cast<uint8_t>(oi),
                                           static_cast<uint8_t>(r0), static_cast<uint8_t>(c0)});
                        }
                    }
                }
            }
        }
    }
};

} // namespace blokus
