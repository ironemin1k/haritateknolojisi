#pragma once
#include <array>
#include <cstdint>
#include <deque>
#include <memory>
#include <unordered_map>
#include <vector>
#include <glm/glm.hpp>

namespace coast {
// What wheels leave behind them. Soft ground keeps a rut with a rim of pushed earth, grass lies down, mud goes on
// for a while as prints on the asphalt. One store of small tiles serves the tyres, which fall into old ruts again,
// and the picture, which gets the tiles round each eye as a texture that wraps (printMap in shaders/frame.wgsl).
struct Imprint {
    static constexpr int side = 2048, tile = 64, tiles = side / tile, levels = 4, most = 6000;
    static constexpr double texel = .05, span = side * texel, reach = tile * texel, level = 64., unit = .4 / 255.;
    struct Texel {
        uint8_t height = 64, stir = 0, press = 0, way = 0; // 64 is untouched ground; churned; pressed; the way it was rolled
    };
    struct Tread {
        // One period of four tread blocks, signed side at 640 units/metre,
        // full turn, 6 bits of sharpness and 2 of width. See shaders/rut.wgsl.
        uint8_t phase = 0, side = 0, direction = 0, grip = 0;
    };
    static constexpr int detail = side / 2, closeTiles = detail / tile;
    static constexpr double period = .416;
    struct Layer {
        std::array<Texel, tile * tile> t{};
        std::array<Tread, tile * tile> tread{};
    };
    struct Tile : Layer {
        uint32_t version = 1;
        // Only the tiles crossed on snow need a second physical layer.
        std::unique_ptr<Layer> snow;
        double altitude = 0.;
        int cover = 32;
        Texel sample(size_t k) const;
        void resolve(Layer& out) const;
    };
    struct Pit {
        double x = 0, z = 0, a = 0, b = 0, yaw = 0, level = 0, seed = 0;
    };
    // The window of texels round one eye.
    struct Slot {
        int64_t key = -1;
        uint32_t version = 0;
    };
    struct View {
        std::array<Slot, tiles * tiles> slots{};
        std::array<Slot, closeTiles * closeTiles> detailSlots{};
    };
    std::array<View, 2> views;
    std::vector<Pit> pits;                 // old tracks run through every one of them
    double (*mire)(const void*, double, double) = nullptr;
    const void* land = nullptr;

    double depth(double x, double z) const; // metres below the untouched ground
    double churned(double x, double z) const;
    void roll(glm::dvec2 from, glm::dvec2 to, double half, double deep, double stir, double press,
              double arc, double grip, double snowY = -1.e6);
    void thaw(double pack, double snowLine);
    size_t snowTiles() const { return snowy.size(); }
    void visit(double x, double z); // the tracks of those who came before, drawn when somebody comes near
    void clear();
    const Tile* find(int64_t key) const {
        const auto it = store.find(key);
        return it == store.end() ? nullptr : it->second.get();
    }
    static int64_t key(int i, int j) { return (int64_t(i) + (1 << 20)) << 24 | (int64_t(j) + (1 << 20)); }

  private:
    std::unordered_map<int64_t, std::unique_ptr<Tile>> store;
    std::deque<int64_t> order;
    std::unordered_map<int64_t, Tile*> snowy;
    std::vector<uint8_t> seen;
    Tile& open(int64_t key);
    Texel at(int i, int j) const;
};
} // namespace coast
