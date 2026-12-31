#pragma once
#include <cstdint>
#include <cstring>
// Opens single blocks of the packed pictures, for the processor's own look at the maps. tools/karta packs BC7 with one kind of
// block only: two colours a block, sixteen steps between them.
namespace coast::blocks {
inline void open7(const uint8_t* from, uint8_t out[16][4]) {
    uint64_t lo, hi;
    std::memcpy(&lo, from, 8), std::memcpy(&hi, from + 8, 8);
    int at = 7;
    const auto take = [&](int n) {
        unsigned v = 0;
        for (int k = 0; k < n; ++k, ++at) v |= unsigned((at < 64 ? lo >> at : hi >> (at - 64)) & 1u) << k;
        return int(v);
    };
    if ((lo & 127) != 64) { std::memset(out, 0, 64); return; }
    int e[2][4];
    for (int c = 0; c < 4; ++c) e[0][c] = take(7) << 1, e[1][c] = take(7) << 1;
    const int p = take(1), q = take(1);
    static constexpr int weigh[16] = {0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64};
    for (int i = 0; i < 16; ++i) {
        const int w = weigh[take(i ? 4 : 3)];
        for (int c = 0; c < 4; ++c) out[i][c] = uint8_t(((e[0][c] | p) * (64 - w) + (e[1][c] | q) * w + 32) >> 6);
    }
}
// One channel; the two-channel pictures are two of these one after the other.
inline void open4(const uint8_t* from, uint8_t out[16][4], int channel) {
    uint64_t v;
    std::memcpy(&v, from, 8);
    const int a = int(v & 255), b = int(v >> 8 & 255);
    int row[8] = {a, b};
    if (a > b) for (int k = 1; k < 7; ++k) row[k + 1] = ((7 - k) * a + k * b) / 7;
    else { for (int k = 1; k < 5; ++k) row[k + 1] = ((5 - k) * a + k * b) / 5; row[6] = 0, row[7] = 255; }
    v >>= 16;
    for (int i = 0; i < 16; ++i, v >>= 3) out[i][channel] = uint8_t(row[v & 7]);
}
} // namespace coast::blocks
