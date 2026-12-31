#pragma once
#include <dawn/webgpu.h>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>
// What the graphics driver made of the shaders, kept on the disk: translating them again takes most of a
// start on Direct3D. Dawn asks by a key that names its own version, the card and the driver, so a new
// driver simply finds nothing and everything is made afresh.
namespace coast {
class ShaderShelf {
    std::mutex door; // Dawn calls from its workers too
    std::unordered_map<std::string, std::vector<char>> kept;
    std::filesystem::path file;
    bool fresh = false;
    static constexpr size_t most = size_t(256) << 20;

public:
    void open(const std::filesystem::path& path) {
        file = path;
        std::ifstream in(file, std::ios::binary);
        size_t all = 0;
        for (uint32_t n[2]; in.read(reinterpret_cast<char*>(n), 8);) {
            if (n[0] > 1u << 20 || n[1] > 1u << 28) return kept.clear();
            std::string key(n[0], 0);
            std::vector<char> value(n[1]);
            if (!in.read(key.data(), n[0]) || !in.read(value.data(), n[1])) break;
            all += n[1];
            kept[std::move(key)] = std::move(value);
        }
        if (all > most) kept.clear(); // years of drivers: begin again
    }
    // Written beside the old one and changed over, so that a game ended half way leaves a whole file.
    void save() {
        std::lock_guard lock(door);
        if (!fresh || file.empty()) return;
        fresh = false;
        std::error_code failed;
        std::filesystem::create_directories(file.parent_path(), failed);
        auto next = file;
        next += ".new";
        {
            std::ofstream out(next, std::ios::binary);
            for (const auto& [key, value] : kept) {
                const uint32_t n[2] = {uint32_t(key.size()), uint32_t(value.size())};
                out.write(reinterpret_cast<const char*>(n), 8).write(key.data(), n[0]).write(value.data(), n[1]);
            }
            if (!out) return;
        }
        std::filesystem::rename(next, file, failed);
    }
    WGPUDawnCacheDeviceDescriptor link() {
        WGPUDawnCacheDeviceDescriptor d = WGPU_DAWN_CACHE_DEVICE_DESCRIPTOR_INIT;
        d.isolationKey = {"maestral", WGPU_STRLEN};
        d.dawnLoadCacheDataCallbackInfo.callback = [](size_t n, const uint8_t* key, size_t room, uint8_t* to, void* me, void*) -> size_t {
            auto& s = *static_cast<ShaderShelf*>(me);
            std::lock_guard lock(s.door);
            const auto at = s.kept.find(std::string(reinterpret_cast<const char*>(key), n));
            if (at == s.kept.end()) return 0;
            if (to && room >= at->second.size()) memcpy(to, at->second.data(), at->second.size());
            return at->second.size();
        };
        d.dawnLoadCacheDataCallbackInfo.userdata1 = this;
        d.dawnStoreCacheDataCallbackInfo.callback = [](size_t n, const uint8_t* key, size_t size, const uint8_t* value, void* me, void*) {
            auto& s = *static_cast<ShaderShelf*>(me);
            std::lock_guard lock(s.door);
            s.kept[std::string(reinterpret_cast<const char*>(key), n)].assign(value, value + size);
            s.fresh = true;
        };
        d.dawnStoreCacheDataCallbackInfo.userdata1 = this;
        return d;
    }
};
inline ShaderShelf& shaderShelf() {
    static ShaderShelf* s = new ShaderShelf; // outlives the device, whatever the order of leaving
    return *s;
}
} // namespace coast
