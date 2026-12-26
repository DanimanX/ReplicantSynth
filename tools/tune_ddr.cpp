// Post-route LPDDR4X length-matching & outlier-shortening tuner
// Operates on an already-routed 68/68 board with exact floating-point DRC checks.
// Compile: clang++ -O3 -std=c++17 tools/tune_ddr.cpp -o /tmp/tune_ddr
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <queue>
#include <sstream>
#include <string>
#include <vector>

static constexpr int NL = 6; // 0=F.Cu, 1=In1.Cu, 2=In2.Cu, 3=In3.Cu, 4=In4.Cu, 5=B.Cu
static constexpr double CLR_MIN = 0.101;      // >= 0.100 mm KiCad DRC
static constexpr double HOLE_CLR = 0.151;     // >= 0.150 mm KiCad DRC
static constexpr double HOLE_TO_HOLE = 0.251; // >= 0.250 mm KiCad DRC
static constexpr double VIA_D = 0.26;
static constexpr double VIA_R = 0.13;
static constexpr double VIA_H = 0.15;

// Grid for A* shortening / open-bay detour
static constexpr double GX0 = 2.0, GY0 = 4.0, GRES = 0.050;
static constexpr int GNX = 960, GNY = 840; // x in [2, 50], y in [4, 46]
static constexpr int GN2 = GNX * GNY;
inline int toGX(double x) { return (int)std::llround((x - GX0) / GRES); }
inline int toGY(double y) { return (int)std::llround((y - GY0) / GRES); }
inline double fromGX(int gx) { return GX0 + gx * GRES; }
inline double fromGY(int gy) { return GY0 + gy * GRES; }
inline bool inGBounds(int x, int y) { return x >= 4 && x < GNX - 4 && y >= 4 && y < GNY - 4; }

// Spatial hash (1.0 mm buckets over 88x88 mm board)
static constexpr int BX = 90, BY = 90;
inline int toB(double v) { return std::max(0, std::min(89, (int)std::floor(v))); }
inline int bIdx(int bx, int by) { return by * BX + bx; }

struct Pad {
    int lmask;
    double x, y, sx, sy, rot_deg, drill;
    bool is_round;
    int net_id;
    double cos_r, sin_r;
};
struct Via {
    double x, y, d, drill;
    int net_id;
    bool active = true;
};
struct Seg {
    int layer;
    double x1, y1, x2, y2, w;
    int net_id;
    bool active = true;
};

struct DDRNet {
    int id;
    std::string name;
    std::string group;
    int is_diff; // 0=SE, 1=P, 2=N
    int pair_id; // index into ddr_nets
    double width;
    int l0, l1;
    double x0, y0, x1, y1;
    std::vector<int> seg_ids;
    std::vector<int> via_ids;
    bool modified = false;
};

static std::vector<Pad> g_pads;
static std::vector<Via> g_vias;
static std::vector<Seg> g_segs;
static std::vector<DDRNet> g_ddr;
static std::vector<int> b_pads[NL][BX * BY];
static std::vector<int> b_vias[BX * BY];
static std::vector<int> b_segs[NL][BX * BY];

static void indexVia(int idx) {
    const auto& v = g_vias[idx];
    double r = v.d * 0.5 + 0.35;
    for (int by = toB(v.y - r); by <= toB(v.y + r); ++by)
        for (int bx = toB(v.x - r); bx <= toB(v.x + r); ++bx)
            b_vias[bIdx(bx, by)].push_back(idx);
}
static void indexSeg(int idx) {
    const auto& s = g_segs[idx];
    if (s.layer < 0 || s.layer >= NL) return;
    double r = s.w * 0.5 + 0.35;
    int bx0 = toB(std::min(s.x1, s.x2) - r), bx1 = toB(std::max(s.x1, s.x2) + r);
    int by0 = toB(std::min(s.y1, s.y2) - r), by1 = toB(std::max(s.y1, s.y2) + r);
    for (int by = by0; by <= by1; ++by)
        for (int bx = bx0; bx <= bx1; ++bx)
            b_segs[s.layer][bIdx(bx, by)].push_back(idx);
}
static void buildIndex() {
    for (int i = 0; i < (int)g_pads.size(); ++i) {
        const auto& p = g_pads[i];
        double r = std::hypot(p.sx, p.sy) * 0.5 + 0.35;
        for (int by = toB(p.y - r); by <= toB(p.y + r); ++by)
            for (int bx = toB(p.x - r); bx <= toB(p.x + r); ++bx)
                for (int l = 0; l < NL; ++l)
                    if (p.lmask & (1 << l)) b_pads[l][bIdx(bx, by)].push_back(i);
    }
    for (int i = 0; i < (int)g_vias.size(); ++i) indexVia(i);
    for (int i = 0; i < (int)g_segs.size(); ++i) indexSeg(i);
}

static double distPtPad(double px, double py, const Pad& p) {
    if (p.is_round && std::abs(p.sx - p.sy) < 1e-3)
        return std::hypot(px - p.x, py - p.y) - p.sx * 0.5;
    double dx = px - p.x, dy = py - p.y;
    double lx = std::abs(dx * p.cos_r - dy * p.sin_r) - p.sx * 0.5;
    double ly = std::abs(dx * p.sin_r + dy * p.cos_r) - p.sy * 0.5;
    if (lx <= 0.0 && ly <= 0.0) return std::max(lx, ly);
    return std::hypot(std::max(0.0, lx), std::max(0.0, ly));
}

static double distPtSeg(double px, double py, double x1, double y1, double x2, double y2) {
    double vx = x2 - x1, vy = y2 - y1;
    double l2 = vx * vx + vy * vy;
    double t = (l2 > 1e-12) ? std::max(0.0, std::min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2)) : 0.0;
    return std::hypot(px - (x1 + t * vx), py - (y1 + t * vy));
}

static bool pointClearTrack(double px, double py, int layer, int net_id, double width) {
    if (px < 1.0 || px > 87.0 || py < 1.0 || py > 87.0) return false;
    int bi = bIdx(toB(px), toB(py));
    double req_cu = width * 0.5 + CLR_MIN;
    double req_dr = width * 0.5 + HOLE_CLR;
    for (int pi : b_pads[layer][bi]) {
        const auto& p = g_pads[pi];
        if (p.net_id == net_id) continue;
        if (distPtPad(px, py, p) < req_cu) return false;
        if (p.drill > 0.0 && std::hypot(px - p.x, py - p.y) - p.drill * 0.5 < req_dr) return false;
    }
    for (int vi : b_vias[bi]) {
        const auto& v = g_vias[vi];
        if (!v.active || v.net_id == net_id) continue;
        double d = std::hypot(px - v.x, py - v.y);
        if (d - v.d * 0.5 < req_cu || d - v.drill * 0.5 < req_dr) return false;
    }
    for (int si : b_segs[layer][bi]) {
        const auto& s = g_segs[si];
        if (!s.active || s.net_id == net_id) continue;
        if (distPtSeg(px, py, s.x1, s.y1, s.x2, s.y2) - s.w * 0.5 < req_cu) return false;
    }
    return true;
}

static bool pointClearVia(double px, double py, int net_id) {
    if (px < 1.0 || px > 87.0 || py < 1.0 || py > 87.0) return false;
    int bi = bIdx(toB(px), toB(py));
    double req_cu = VIA_R + CLR_MIN;
    double req_dr = VIA_H * 0.5 + HOLE_TO_HOLE;
    double req_hcu = VIA_H * 0.5 + HOLE_CLR;
    for (int l = 0; l < NL; ++l) {
        for (int pi : b_pads[l][bi]) {
            const auto& p = g_pads[pi];
            if (p.net_id == net_id) continue;
            if (distPtPad(px, py, p) < req_cu) return false;
            if (p.drill > 0.0 && std::hypot(px - p.x, py - p.y) - p.drill * 0.5 < req_dr) return false;
        }
        for (int si : b_segs[l][bi]) {
            const auto& s = g_segs[si];
            if (!s.active || s.net_id == net_id) continue;
            double d = distPtSeg(px, py, s.x1, s.y1, s.x2, s.y2) - s.w * 0.5;
            if (d < req_cu || d < req_hcu) return false;
        }
    }
    for (int vi : b_vias[bi]) {
        const auto& v = g_vias[vi];
        if (!v.active || v.net_id == net_id) continue;
        double d = std::hypot(px - v.x, py - v.y);
        if (d - v.d * 0.5 < req_cu || d - v.drill * 0.5 < req_dr) return false;
    }
    return true;
}

static bool segClear(double x1, double y1, double x2, double y2, int layer, int net_id, double width) {
    double len = std::hypot(x2 - x1, y2 - y1);
    int steps = std::max(2, (int)std::ceil(len / 0.04));
    for (int k = 0; k <= steps; ++k) {
        double t = (double)k / steps;
        if (!pointClearTrack(x1 + t * (x2 - x1), y1 + t * (y2 - y1), layer, net_id, width))
            return false;
    }
    return true;
}

static constexpr double LAYER_Z[6] = {0.0175, 0.1525, 0.7325, 0.8700, 1.4500, 1.5850};

static double netLength(const DDRNet& dn) {
    double L = 0.0;
    for (int si : dn.seg_ids) {
        const auto& s = g_segs[si];
        if (s.active) L += std::hypot(s.x2 - s.x1, s.y2 - s.y1);
    }
    for (int vi : dn.via_ids) {
        const auto& v = g_vias[vi];
        if (!v.active) continue;
        double r = v.d * 0.5 + 0.01;
        double zmin = 1e9, zmax = -1e9;
        if (std::hypot(v.x - dn.x0, v.y - dn.y0) <= r) { zmin = std::min(zmin, LAYER_Z[dn.l0]); zmax = std::max(zmax, LAYER_Z[dn.l0]); }
        if (std::hypot(v.x - dn.x1, v.y - dn.y1) <= r) { zmin = std::min(zmin, LAYER_Z[dn.l1]); zmax = std::max(zmax, LAYER_Z[dn.l1]); }
        for (int si : dn.seg_ids) {
            const auto& s = g_segs[si];
            if (!s.active) continue;
            if (std::hypot(v.x - s.x1, v.y - s.y1) <= r || std::hypot(v.x - s.x2, v.y - s.y2) <= r) {
                zmin = std::min(zmin, LAYER_Z[s.layer]);
                zmax = std::max(zmax, LAYER_Z[s.layer]);
            }
        }
        if (zmax > zmin) L += (zmax - zmin);
    }
    return L;
}

static bool netUsesGndPlane(const DDRNet& dn) {
    for (int si : dn.seg_ids) {
        const auto& s = g_segs[si];
        if (s.active && (s.layer == 1 || s.layer == 4)) return true;
    }
    return false;
}

// In-place DRC-safe trombone meander insertion directly on active segments of a DDR net!
// Preserves all vias, layers, and pad connections with zero grid snapping error.
static bool addMeanderInPlace(DDRNet& dn, double target_mm) {
    double curL = netLength(dn);
    double need = target_mm - curL;
    if (need <= 0.04) return true;

    double self_clr = dn.width + CLR_MIN;
    bool any_changed = true;
    int max_iters = 160;

    while (need > 0.03 && any_changed && max_iters-- > 0) {
        any_changed = false;
        for (size_t idx = 0; idx < dn.seg_ids.size() && need > 0.03; ++idx) {
            int si = dn.seg_ids[idx];
            if (!g_segs[si].active) continue;
            Seg orig = g_segs[si];
            double dx = orig.x2 - orig.x1, dy = orig.y2 - orig.y1;
            double slen = std::hypot(dx, dy);
            if (slen < 0.42) continue;

            double ux = dx / slen, uy = dy / slen;
            double px = -uy, py = ux;

            // Try spans of 0.36, 0.28, 0.22, 0.18 mm along this segment
            bool placed = false;
            for (double span : {0.36, 0.28, 0.22, 0.18, 0.14}) {
                if (slen < span + 0.10 || need <= 0.02) continue;
                int n_pos = std::max(1, (int)std::floor((slen - span - 0.08) / 0.20));
                for (int ip = 0; ip <= n_pos && !placed && need > 0.02; ++ip) {
                    double t0 = 0.04 + ip * 0.20;
                    if (t0 + span + 0.04 > slen) break;

                    double max_H = std::min(5.0, std::max(0.03, need * 0.5));
                    for (int side : {1, -1}) {
                        for (double H = max_H; H >= 0.03; H = (H > 0.40) ? (H - 0.15) : (H - 0.02)) {
                            // 45-deg chamfered trombone
                            double ch = std::min(0.06, std::min(H * 0.45, span * 0.22));
                            double ax = orig.x1 + ux * t0, ay = orig.y1 + uy * t0;
                            double bx = ax + ux * ch + px * (side * ch), by = ay + uy * ch + py * (side * ch);
                            double cx = ax + ux * ch + px * (side * (H - ch)), cy = ay + uy * ch + py * (side * (H - ch));
                            double ex = ax + ux * (2 * ch) + px * (side * H), ey = ay + uy * (2 * ch) + py * (side * H);
                            double fx = ax + ux * (span - 2 * ch) + px * (side * H), fy = ay + uy * (span - 2 * ch) + py * (side * H);
                            double gx = ax + ux * (span - ch) + px * (side * (H - ch)), gy = ay + uy * (span - ch) + py * (side * (H - ch));
                            double hx = ax + ux * (span - ch) + px * (side * ch), hy = ay + uy * (span - ch) + py * (side * ch);
                            double jx = orig.x1 + ux * (t0 + span), jy = orig.y1 + uy * (t0 + span);

                            double pts[8][2] = {
                                {ax, ay}, {bx, by}, {cx, cy}, {ex, ey},
                                {fx, fy}, {gx, gy}, {hx, hy}, {jx, jy}
                            };
                            double added_len = 0.0;
                            for (int k = 0; k < 7; ++k)
                                added_len += std::hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]);
                            added_len -= span;
                            if (added_len < 0.02 || added_len > need + 0.05) continue;

                            // Check external DRC clearance on all 7 bump segments
                            bool ok = true;
                            for (int k = 0; k < 7 && ok; ++k) {
                                if (!segClear(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], orig.layer, dn.id, orig.w))
                                    ok = false;
                            }
                            if (!ok) continue;

                            // Check self-clearance against OTHER active segments of the same net on same layer
                            for (int k = 1; k < 6 && ok; ++k) {
                                double mx = 0.5 * (pts[k][0] + pts[k + 1][0]);
                                double my = 0.5 * (pts[k][1] + pts[k + 1][1]);
                                for (int osi : dn.seg_ids) {
                                    if (osi == si || !g_segs[osi].active || g_segs[osi].layer != orig.layer) continue;
                                    const auto& os = g_segs[osi];
                                    // Skip segments touching orig endpoints if very close to ax/jx
                                    bool adj = (std::hypot(os.x1 - orig.x1, os.y1 - orig.y1) < 1e-3 ||
                                                std::hypot(os.x2 - orig.x1, os.y2 - orig.y1) < 1e-3 ||
                                                std::hypot(os.x1 - orig.x2, os.y1 - orig.y2) < 1e-3 ||
                                                std::hypot(os.x2 - orig.x2, os.y2 - orig.y2) < 1e-3);
                                    if (adj && (t0 < 0.25 || slen - (t0 + span) < 0.25)) continue;
                                    if (distPtSeg(pts[k][0], pts[k][1], os.x1, os.y1, os.x2, os.y2) < self_clr ||
                                        distPtSeg(mx, my, os.x1, os.y1, os.x2, os.y2) < self_clr ||
                                        distPtSeg(pts[k + 1][0], pts[k + 1][1], os.x1, os.y1, os.x2, os.y2) < self_clr) {
                                        ok = false; break;
                                    }
                                }
                            }
                            if (!ok) continue;

                            // Commit replacement segments!
                            g_segs[si].active = false;
                            auto addS = [&](double x1, double y1, double x2, double y2) {
                                if (std::hypot(x2 - x1, y2 - y1) < 1e-4) return;
                                int nid = (int)g_segs.size();
                                g_segs.push_back({orig.layer, x1, y1, x2, y2, orig.w, dn.id, true});
                                indexSeg(nid);
                                dn.seg_ids.push_back(nid);
                            };
                            addS(orig.x1, orig.y1, ax, ay);
                            for (int k = 0; k < 7; ++k) addS(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1]);
                            addS(jx, jy, orig.x2, orig.y2);

                            dn.modified = true;
                            curL += added_len;
                            need = target_mm - curL;
                            placed = true;
                            any_changed = true;
                            break;
                        }
                        if (placed) break;
                    }
                    if (placed) break;
                }
                if (placed) break;
            }
        }
    }
    // Prune deactivated segments from dn.seg_ids so rollbacks never resurrect old segments
    dn.seg_ids.erase(std::remove_if(dn.seg_ids.begin(), dn.seg_ids.end(),
        [](int id) { return !g_segs[id].active; }), dn.seg_ids.end());
    return need <= 0.06;
}

// 4-signal-layer (F.Cu=0, In2=2, In3=3, B.Cu=5) A* router for shortening outliers or open-bay detours
static const int SIG_L[4] = {0, 2, 3, 5};
static const int DX8[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DY8[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const float SC8[8] = {1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f};

static std::vector<uint32_t> g_stamp(4 * GN2, 0);
static std::vector<float> g_score(4 * GN2, 0.0f);
static std::vector<int32_t> g_par(4 * GN2, -1);
static std::vector<uint8_t> g_pdir(4 * GN2, 8);
static uint32_t g_cur_stamp = 0;

struct PQItem { float f; int32_t s; bool operator>(const PQItem& o) const { return f > o.f; } };
inline int32_t encS(int x, int y, int li) { return (li * GNY + y) * GNX + x; }
inline void decS(int32_t s, int& x, int& y, int& li) { x = s % GNX; int t = s / GNX; y = t % GNY; li = t / GNY; }
inline int layerToLi(int layer) {
    if (layer == 0) return 0;
    if (layer == 2) return 1;
    if (layer == 3) return 2;
    if (layer == 5) return 3;
    return -1;
}

struct AStarRoute {
    std::vector<Seg> segs;
    std::vector<Via> vias;
    double length_mm = 0.0;
};

static bool routeAStar4L(int net_id, double width, double sx_mm, double sy_mm, int sl_layer,
                         double tx_mm, double ty_mm, int tl_layer, int pref_li, AStarRoute& out) {
    int sx = toGX(sx_mm), sy = toGY(sy_mm), sli = layerToLi(sl_layer);
    int tx = toGX(tx_mm), ty = toGY(ty_mm), tli = layerToLi(tl_layer);
    if (!inGBounds(sx, sy) || !inGBounds(tx, ty) || sli < 0 || tli < 0) return false;

    ++g_cur_stamp;
    auto heur = [&](int x, int y, int li) -> float {
        int dx = std::abs(x - tx), dy = std::abs(y - ty);
        return (float)(std::max(dx, dy) + 0.41421356 * std::min(dx, dy)) * 1.45f + (li != tli ? 16.0f : 0.0f);
    };

    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    int32_t s0 = encS(sx, sy, sli);
    g_stamp[s0] = g_cur_stamp; g_score[s0] = 0.0f; g_par[s0] = -1; g_pdir[s0] = 8;
    pq.push({heur(sx, sy, sli), s0});

    int32_t goal = encS(tx, ty, tli);
    int exp = 0;
    const int MAX_EXP = 600000;
    float lmult[4] = {1.30f, 1.00f, 1.00f, 1.05f};
    if (pref_li >= 0 && pref_li < 4) lmult[pref_li] *= 0.90f;

    while (!pq.empty() && exp < MAX_EXP) {
        auto top = pq.top(); pq.pop();
        int32_t u = top.s;
        if (u == goal) break;
        ++exp;
        int ux, uy, uli; decS(u, ux, uy, uli);
        float gu = g_score[u];
        if (top.f > gu + heur(ux, uy, uli) + 1e-3f) continue;

        int ul = SIG_L[uli];
        uint8_t pd = g_pdir[u];
        for (int d = 0; d < 8; ++d) {
            int vx = ux + DX8[d], vy = uy + DY8[d];
            if (!inGBounds(vx, vy)) continue;
            if (!(vx == tx && vy == ty && uli == tli)) {
                if (!pointClearTrack(fromGX(vx), fromGY(vy), ul, net_id, width)) continue;
            }
            float ng = gu + SC8[d] * lmult[uli] + ((pd < 8 && pd != d) ? 0.25f : 0.0f);
            int32_t v = encS(vx, vy, uli);
            if (g_stamp[v] != g_cur_stamp || ng < g_score[v]) {
                g_stamp[v] = g_cur_stamp; g_score[v] = ng; g_par[v] = u; g_pdir[v] = (uint8_t)d;
                pq.push({ng + heur(vx, vy, uli), v});
            }
        }
        if (pointClearVia(fromGX(ux), fromGY(uy), net_id)) {
            bool on_ep = (ux == sx && uy == sy) || (ux == tx && uy == ty);
            float vcost = on_ep ? 3.0f : 22.0f;
            for (int nli = 0; nli < 4; ++nli) {
                if (nli == uli) continue;
                float ng = gu + vcost;
                int32_t v = encS(ux, uy, nli);
                if (g_stamp[v] != g_cur_stamp || ng < g_score[v]) {
                    g_stamp[v] = g_cur_stamp; g_score[v] = ng; g_par[v] = u; g_pdir[v] = 8;
                    pq.push({ng + heur(ux, uy, nli), v});
                }
            }
        }
    }
    if (g_stamp[goal] != g_cur_stamp) return false;

    struct PNode { int x, y, li; };
    std::vector<PNode> path;
    int32_t cur = goal;
    while (cur != -1) {
        int cx, cy, cli; decS(cur, cx, cy, cli);
        path.push_back({cx, cy, cli});
        cur = g_par[cur];
    }
    std::reverse(path.begin(), path.end());

    out.segs.clear(); out.vias.clear(); out.length_mm = 0.0;
    auto pushS = [&](int layer, double x1, double y1, double x2, double y2) {
        double d = std::hypot(x2 - x1, y2 - y1);
        if (d < 1e-4) return;
        out.segs.push_back({layer, x1, y1, x2, y2, width, net_id, true});
        out.length_mm += d;
    };
    // Exact pad snap at start
    double fx0 = fromGX(path[0].x), fy0 = fromGY(path[0].y);
    pushS(sl_layer, sx_mm, sy_mm, fx0, fy0);

    size_t i = 0;
    while (i + 1 < path.size()) {
        if (path[i].li != path[i + 1].li) {
            out.vias.push_back({fromGX(path[i].x), fromGY(path[i].y), VIA_D, VIA_H, net_id, true});
            ++i; continue;
        }
        int dx = path[i + 1].x - path[i].x, dy = path[i + 1].y - path[i].y, li = path[i].li;
        size_t j = i + 1;
        while (j + 1 < path.size() && path[j + 1].li == li &&
               path[j + 1].x - path[j].x == dx && path[j + 1].y - path[j].y == dy) ++j;
        pushS(SIG_L[li], fromGX(path[i].x), fromGY(path[i].y), fromGX(path[j].x), fromGY(path[j].y));
        i = j;
    }
    double fx1 = fromGX(path.back().x), fy1 = fromGY(path.back().y);
    pushS(tl_layer, fx1, fy1, tx_mm, ty_mm);
    return true;
}

static void setNetActive(const DDRNet& dn, bool act) {
    for (int si : dn.seg_ids) g_segs[si].active = act;
    for (int vi : dn.via_ids) g_vias[vi].active = act;
}

static void replaceNetRoute(DDRNet& dn, const AStarRoute& nr) {
    setNetActive(dn, false);
    dn.seg_ids.clear();
    dn.via_ids.clear();
    for (const auto& s : nr.segs) {
        int id = (int)g_segs.size();
        g_segs.push_back(s);
        indexSeg(id);
        dn.seg_ids.push_back(id);
    }
    for (const auto& v : nr.vias) {
        int id = (int)g_vias.size();
        g_vias.push_back(v);
        indexVia(id);
        dn.via_ids.push_back(id);
    }
    dn.modified = true;
}

static bool tryShortenNet(DDRNet& dn, bool force_off_gnd) {
    double curL = netLength(dn);
    bool on_gnd = netUsesGndPlane(dn);
    if (!force_off_gnd && curL < 26.0) return false;
    if (force_off_gnd && !on_gnd && curL < 26.0) return false;

    setNetActive(dn, false);
    AStarRoute best;
    bool got = false;
    double bestL = on_gnd ? 1e9 : (curL - 0.5);
    for (int pli : {-1, 1, 2, 3, 0}) {
        AStarRoute cand;
        if (routeAStar4L(dn.id, 0.095, dn.x0, dn.y0, dn.l0, dn.x1, dn.y1, dn.l1, pli, cand)) {
            // Add exact via Z-span to cand.length_mm for fair comparison with netLength()
            double total_cand = cand.length_mm + cand.vias.size() * 0.90;
            if (total_cand < bestL) {
                bestL = total_cand;
                best = std::move(cand);
                got = true;
            }
        }
    }
    if (got) {
        replaceNetRoute(dn, best);
        std::cout << "  SHORTENED " << dn.name << ": " << std::fixed << std::setprecision(2)
                  << curL << " -> " << best.length_mm << " mm" << (on_gnd ? " (off GND!)" : "") << "\n" << std::flush;
        return true;
    }
    setNetActive(dn, true);
    return false;
}

static bool tryDetourToTarget(DDRNet& dn, double target_mm) {
    double curL = netLength(dn);
    if (target_mm - curL <= 0.25) return true;

    setNetActive(dn, false);
    struct WP { double x, y; int li; double err; };
    std::vector<WP> wps;
    auto octD = [](double x1, double y1, double x2, double y2) {
        double dx = std::abs(x1 - x2), dy = std::abs(y1 - y2);
        return std::max(dx, dy) + 0.41421356 * std::min(dx, dy);
    };
    for (int li : {1, 2, 3, 0}) {
        int layer = SIG_L[li];
        for (double wy = 5.0; wy <= 44.0; wy += 0.9) {
            for (double wx = 3.5; wx <= 48.0; wx += 0.9) {
                if (!pointClearTrack(wx, wy, layer, dn.id, 0.095)) continue;
                double est = octD(dn.x0, dn.y0, wx, wy) + octD(wx, wy, dn.x1, dn.y1) + 1.8;
                if (est < target_mm - 5.0 || est > target_mm - 0.15) continue;
                wps.push_back({wx, wy, li, std::abs(est - (target_mm - 1.0))});
            }
        }
    }
    std::sort(wps.begin(), wps.end(), [](const WP& a, const WP& b) { return a.err < b.err; });

    AStarRoute best;
    bool got = false;
    double best_gap = std::abs(target_mm - curL);
    int tried = 0;

    for (const auto& wp : wps) {
        if (tried >= 24) break;
        ++tried;
        AStarRoute leg1, leg2;
        int wlayer = SIG_L[wp.li];
        if (!routeAStar4L(dn.id, 0.095, dn.x0, dn.y0, dn.l0, wp.x, wp.y, wlayer, wp.li, leg1)) continue;
        // Temporarily index leg1 segments (except last 1 near wp) to prevent leg2 self-crossing
        std::vector<int> tmp_s;
        for (size_t k = 0; k + 1 < leg1.segs.size(); ++k) {
            int id = (int)g_segs.size();
            g_segs.push_back(leg1.segs[k]);
            indexSeg(id);
            tmp_s.push_back(id);
        }
        bool ok2 = routeAStar4L(dn.id, 0.095, wp.x, wp.y, wlayer, dn.x1, dn.y1, dn.l1, wp.li, leg2);
        for (int id : tmp_s) g_segs[id].active = false;
        if (!ok2) continue;

        double totL = leg1.length_mm + leg2.length_mm + (leg1.vias.size() + leg2.vias.size()) * 0.90;
        if (totL <= target_mm + 0.05 && totL > curL + 0.25) {
            double gap = std::abs(target_mm - totL);
            if (gap < best_gap) {
                best_gap = gap;
                best.segs = leg1.segs;
                best.segs.insert(best.segs.end(), leg2.segs.begin(), leg2.segs.end());
                best.vias = leg1.vias;
                best.vias.insert(best.vias.end(), leg2.vias.begin(), leg2.vias.end());
                best.length_mm = totL;
                got = true;
                if (best_gap <= 0.35) break;
            }
        }
    }

    if (got) {
        replaceNetRoute(dn, best);
        return true;
    }
    setNetActive(dn, true);
    return false;
}

// Splice-detour: replaces a single segment outside the tight BGA pads with a clean
// open-bay loop P0 -> W -> P1 on the same layer (zero BGA escape issues, zero extra vias!).
static bool trySpliceDetour(DDRNet& dn, double target_mm) {
    double curL = netLength(dn);
    double need = target_mm - curL;
    if (need <= 0.10) return true;

    auto octD = [](double x1, double y1, double x2, double y2) {
        double dx = std::abs(x1 - x2), dy = std::abs(y1 - y2);
        return std::max(dx, dy) + 0.41421356 * std::min(dx, dy);
    };

    // Sort active segments of dn by length descending (prefer segments outside BGA pads)
    std::vector<int> seg_cands;
    for (int si : dn.seg_ids) {
        if (!g_segs[si].active) continue;
        const auto& s = g_segs[si];
        if (layerToLi(s.layer) < 0) continue;
        double slen = std::hypot(s.x2 - s.x1, s.y2 - s.y1);
        if (slen >= 0.10) seg_cands.push_back(si);
    }
    std::sort(seg_cands.begin(), seg_cands.end(), [](int a, int b) {
        double la = std::hypot(g_segs[a].x2 - g_segs[a].x1, g_segs[a].y2 - g_segs[a].y1);
        double lb = std::hypot(g_segs[b].x2 - g_segs[b].x1, g_segs[b].y2 - g_segs[b].y1);
        return la > lb;
    });

    int seg_tried = 0;
    for (int si : seg_cands) {
        if (seg_tried >= 30) break;
        ++seg_tried;
        Seg orig = g_segs[si];
        double slen = std::hypot(orig.x2 - orig.x1, orig.y2 - orig.y1);
        int li = layerToLi(orig.layer);

        // Collect candidate waypoints on the same layer whose detour adds ~need
        struct WP { double x, y; double err; };
        std::vector<WP> wps;
        double want_loop = slen + need;
        for (double wy = 4.5; wy <= 45.0; wy += 0.8) {
            for (double wx = 2.5; wx <= 49.0; wx += 0.8) {
                if (!pointClearTrack(wx, wy, orig.layer, dn.id, 0.095)) continue;
                double est = octD(orig.x1, orig.y1, wx, wy) + octD(wx, wy, orig.x2, orig.y2);
                if (est < slen + 0.06 || est > want_loop + 0.04) continue;
                wps.push_back({wx, wy, std::abs(est - (want_loop - 0.15))});
            }
        }
        std::sort(wps.begin(), wps.end(), [](const WP& a, const WP& b) { return a.err < b.err; });

        g_segs[si].active = false;
        int wp_tried = 0;
        bool done = false;
        for (const auto& wp : wps) {
            if (wp_tried >= 12) break;
            ++wp_tried;
            AStarRoute leg1, leg2;
            if (!routeAStar4L(dn.id, 0.095, orig.x1, orig.y1, orig.layer, wp.x, wp.y, orig.layer, li, leg1)) continue;
            // Temporarily index leg1 (except last seg near wp) to prevent self-crossing
            std::vector<int> tmp_s;
            for (size_t k = 0; k + 1 < leg1.segs.size(); ++k) {
                int id = (int)g_segs.size();
                g_segs.push_back(leg1.segs[k]);
                indexSeg(id);
                tmp_s.push_back(id);
            }
            bool ok2 = routeAStar4L(dn.id, 0.095, wp.x, wp.y, orig.layer, orig.x2, orig.y2, orig.layer, li, leg2);
            for (int id : tmp_s) g_segs[id].active = false;
            if (!ok2) continue;

            double added = leg1.length_mm + leg2.length_mm + (leg1.vias.size() + leg2.vias.size()) * 0.90 - slen;
            if (added > 0.05 && added <= need + 0.04) {
                for (const auto& s : leg1.segs) { int id = (int)g_segs.size(); g_segs.push_back(s); indexSeg(id); dn.seg_ids.push_back(id); }
                for (const auto& s : leg2.segs) { int id = (int)g_segs.size(); g_segs.push_back(s); indexSeg(id); dn.seg_ids.push_back(id); }
                for (const auto& v : leg1.vias) { int id = (int)g_vias.size(); g_vias.push_back(v); indexVia(id); dn.via_ids.push_back(id); }
                for (const auto& v : leg2.vias) { int id = (int)g_vias.size(); g_vias.push_back(v); indexVia(id); dn.via_ids.push_back(id); }
                dn.seg_ids.erase(std::remove_if(dn.seg_ids.begin(), dn.seg_ids.end(),
                    [](int id) { return !g_segs[id].active; }), dn.seg_ids.end());
                dn.modified = true;
                done = true;
                break;
            }
        }
        if (done) return true;
        g_segs[si].active = true;
    }
    return false;
}

static void tuneNet(DDRNet& dn, double target_mm) {
    if (target_mm - netLength(dn) <= 0.03) return;
    if (addMeanderInPlace(dn, target_mm)) return;
    if (target_mm - netLength(dn) > 0.06) {
        if (trySpliceDetour(dn, target_mm)) {
            addMeanderInPlace(dn, target_mm);
            if (target_mm - netLength(dn) <= 0.05) return;
        }
    }
    if (target_mm - netLength(dn) > 0.25) {
        if (tryDetourToTarget(dn, target_mm)) {
            addMeanderInPlace(dn, target_mm);
        }
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { std::cerr << "Usage: tune_ddr <scene.txt> <out.txt>\n"; return 1; }
    std::ifstream in(argv[1]);
    if (!in) { std::cerr << "Cannot open " << argv[1] << "\n"; return 1; }

    std::map<int, int> nid_to_ddr;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream iss(line);
        std::string tag; iss >> tag;
        if (tag == "PAD") {
            Pad p; int rnd;
            iss >> p.lmask >> p.x >> p.y >> p.sx >> p.sy >> p.rot_deg >> p.drill >> rnd >> p.net_id;
            p.is_round = (rnd != 0);
            double rad = -p.rot_deg * M_PI / 180.0;
            p.cos_r = std::cos(rad); p.sin_r = std::sin(rad);
            g_pads.push_back(p);
        } else if (tag == "VIA") {
            Via v; iss >> v.x >> v.y >> v.d >> v.drill >> v.net_id;
            v.active = true;
            g_vias.push_back(v);
        } else if (tag == "SEG") {
            Seg s; iss >> s.layer >> s.x1 >> s.y1 >> s.x2 >> s.y2 >> s.w >> s.net_id;
            s.active = true;
            g_segs.push_back(s);
        } else if (tag == "DDRNET") {
            DDRNet dn;
            iss >> dn.id >> dn.name >> dn.group >> dn.is_diff >> dn.pair_id >> dn.width
                >> dn.l0 >> dn.x0 >> dn.y0 >> dn.l1 >> dn.x1 >> dn.y1;
            nid_to_ddr[dn.id] = (int)g_ddr.size();
            g_ddr.push_back(dn);
        }
    }
    // Link existing DDR segs & vias to g_ddr
    for (int i = 0; i < (int)g_segs.size(); ++i) {
        auto it = nid_to_ddr.find(g_segs[i].net_id);
        if (it != nid_to_ddr.end()) g_ddr[it->second].seg_ids.push_back(i);
    }
    for (int i = 0; i < (int)g_vias.size(); ++i) {
        auto it = nid_to_ddr.find(g_vias[i].net_id);
        if (it != nid_to_ddr.end()) g_ddr[it->second].via_ids.push_back(i);
    }
    // Resolve pair_id from net_id to g_ddr index
    for (auto& dn : g_ddr) {
        if (dn.pair_id >= 0 && nid_to_ddr.count(dn.pair_id)) dn.pair_id = nid_to_ddr[dn.pair_id];
        else dn.pair_id = -1;
    }

    buildIndex();
    std::cout << "Loaded " << g_ddr.size() << " DDR nets, " << g_pads.size() << " pads, "
              << g_segs.size() << " segs, " << g_vias.size() << " vias.\n" << std::flush;

    // Skip Phase 1 if --tune-only is passed (already shortened & lifted off GND!)
    bool tune_only = (argc >= 4 && std::string(argv[3]) == "--tune-only");
    for (int pass = 0; pass < (tune_only ? 0 : 3); ++pass) {
        std::vector<int> idxs(g_ddr.size());
        for (size_t i = 0; i < g_ddr.size(); ++i) idxs[i] = (int)i;
        std::sort(idxs.begin(), idxs.end(), [&](int a, int b) { return netLength(g_ddr[a]) > netLength(g_ddr[b]); });
        int imp = 0;
        for (int i : idxs) {
            if (tryShortenNet(g_ddr[i], true)) ++imp;
        }
        if (!imp) break;
    }

    // Phase 2-4: Multi-round length matching (Byte lanes -> CA+CLK -> Diff pairs)
    for (int r = 0; r < 3; ++r) {
        std::vector<std::pair<std::string, std::string>> byte_groups = {
            {"BYTE_A0", "DIFF_A_DQS0"}, {"BYTE_A1", "DIFF_A_DQS1"},
            {"BYTE_B0", "DIFF_B_DQS0"}, {"BYTE_B1", "DIFF_B_DQS1"}
        };
        for (const auto& bg : byte_groups) {
            double maxL = 0.0;
            for (const auto& dn : g_ddr)
                if (dn.group == bg.first || dn.group == bg.second) maxL = std::max(maxL, netLength(dn));
            for (auto& dn : g_ddr)
                if (dn.group == bg.first || dn.group == bg.second)
                    if (netLength(dn) < maxL - 0.12) tuneNet(dn, maxL - 0.02);
        }

        std::vector<std::pair<std::string, std::string>> ca_groups = {
            {"CA_A", "DIFF_A_CLK"}, {"CA_B", "DIFF_B_CLK"}
        };
        for (const auto& cg : ca_groups) {
            double maxL = 0.0;
            for (const auto& dn : g_ddr)
                if (dn.group == cg.first || dn.group == cg.second) maxL = std::max(maxL, netLength(dn));
            for (auto& dn : g_ddr)
                if (dn.group == cg.first || dn.group == cg.second)
                    if (netLength(dn) < maxL - 0.35) tuneNet(dn, maxL - 0.05);
        }

        for (auto& dn : g_ddr) {
            if (dn.is_diff != 1 || dn.pair_id < 0) continue;
            auto& pn = g_ddr[dn.pair_id];
            double tgt = std::max(netLength(dn), netLength(pn));
            if (netLength(dn) < tgt - 0.02) tuneNet(dn, tgt);
            if (netLength(pn) < tgt - 0.02) tuneNet(pn, tgt);
        }
    }

    int mod_cnt = 0;
    std::ofstream out(argv[2]);
    for (const auto& dn : g_ddr) {
        if (!dn.modified) continue;
        ++mod_cnt;
        out << "NET " << dn.name << "\n";
        for (int si : dn.seg_ids) {
            const auto& s = g_segs[si];
            if (s.active) out << "S " << s.layer << " " << s.x1 << " " << s.y1 << " " << s.x2 << " " << s.y2 << " " << s.w << "\n";
        }
        for (int vi : dn.via_ids) {
            const auto& v = g_vias[vi];
            if (v.active) out << "V " << v.x << " " << v.y << " " << v.d << " " << v.drill << "\n";
        }
    }
    std::cout << "Tuning complete: modified " << mod_cnt << " / " << g_ddr.size() << " DDR nets.\n";
    return 0;
}
