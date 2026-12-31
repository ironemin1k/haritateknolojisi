// Boards, stones, barrels and straw: one mesh for each shape, one row of a table for each piece.
#include "wild_parts.h"
#include <numeric>
#include <random>
#include <set>
namespace coast {
using namespace wildparts;
void Wild::Impl::initChips(const BindGroupLayout& textures) {
    struct Corner {
        glm::vec3 p, n;
    };
    vector<Corner> v;
    vector<uint32_t> ix;
    const auto begin = [&](int k) { chipBase[k] = uint32_t(v.size()), chipFirst[k] = uint32_t(ix.size()); };
    const auto end = [&](int k) { chipCount[k] = uint32_t(ix.size()) - chipFirst[k]; };
    // ---- a box with broken edges: six faces and twelve bevels, the corners closed by triangles
    begin(0);
    {
        constexpr float e = .9f; // the shader sets the true width of the bevel
        const auto put = [&](initializer_list<glm::vec3> q, glm::vec3 n) {
            const uint32_t first = uint32_t(v.size()) - chipBase[0];
            for (auto p : q) v.push_back({p, n});
            for (uint32_t k = 2; k < q.size(); ++k) ix.insert(ix.end(), {first, first + k - 1, first + k});
        };
        for (int a = 0; a < 3; ++a) for (float s : {-1.f, 1.f}) {
            const int b = (a + 1) % 3, c = (a + 2) % 3;
            const auto at = [&](float x, float y, float z) { glm::vec3 p; p[a] = x, p[b] = y, p[c] = z; return p; };
            glm::vec3 n(0.f);
            n[a] = s;
            put({at(s, -e, -e), at(s, e, -e), at(s, e, e), at(s, -e, e)}, n);
            for (float t : {-1.f, 1.f}) {
                glm::vec3 m(0.f);
                m[a] = s, m[b] = t;
                put({at(s, t * e, -e), at(s * e, t, -e), at(s * e, t, e), at(s, t * e, e)}, normalize(m));
            }
        }
        for (float x : {-1.f, 1.f}) for (float y : {-1.f, 1.f}) for (float z : {-1.f, 1.f}) put({{x, y * e, z * e}, {x * e, y, z * e}, {x * e, y * e, z}}, normalize(glm::vec3(x, y, z)));
    }
    end(0);
    // ---- a drum, a little fuller at the waist
    begin(1);
    {
        constexpr int sides = 20;
        const float ring[][2]{{-1.f, .93f}, {-.96f, .97f}, {0.f, 1.f}, {.96f, .97f}, {1.f, .93f}};
        for (int r = 0; r < 5; ++r) for (int k = 0; k <= sides; ++k) {
            const float a = k * 6.2831853f / sides;
            v.push_back({{cos(a) * ring[r][1], ring[r][0], sin(a) * ring[r][1]}, normalize(glm::vec3(cos(a), r == 0 ? -.8f : r == 4 ? .8f : 0.f, sin(a)))});
        }
        for (uint32_t r = 0; r < 4; ++r) for (uint32_t k = 0; k < sides; ++k) {
            const uint32_t q = r * (sides + 1) + k;
            ix.insert(ix.end(), {q, q + sides + 1, q + 1, q + 1, q + sides + 1, q + sides + 2});
        }
        for (float s : {-1.f, 1.f}) {
            const uint32_t c = uint32_t(v.size()) - chipBase[1];
            v.push_back({{0.f, s, 0.f}, {0.f, s, 0.f}});
            for (int k = 0; k <= sides; ++k) { const float a = k * 6.2831853f / sides; v.push_back({{cos(a) * .93f, s, sin(a) * .93f}, {0.f, s, 0.f}}); }
            for (uint32_t k = 0; k < sides; ++k) ix.insert(ix.end(), {c, c + k + 1, c + k + 2});
        }
    }
    end(1);
    // ---- balls and stones: a cube blown up; the stones keep flat sides and chipped corners
    for (int kind : {3, 2, 4, 5, 6}) {
        begin(kind);
        const bool stone = kind != 3 && kind != 6;
        const int n = kind==6?2:stone?4:5; // 48 triangles for a crown, 300 for a ball
        mt19937 dice(kind * 71 + 5);
        uniform_real_distribution<float> u(-1.f, 1.f);
        array<glm::vec4, 9> cuts;
        for (auto& c : cuts) c = glm::vec4(normalize(glm::vec3(u(dice), u(dice), u(dice)) + glm::vec3(1e-3f)), .70f + .12f * u(dice));
        vector<glm::vec3> place;
        for (int a = 0; a < 3; ++a) for (float s : {-1.f, 1.f}) {
            const uint32_t first = uint32_t(v.size()) - chipBase[kind];
            for (int j = 0; j <= n; ++j) for (int i = 0; i <= n; ++i) {
                glm::vec3 p;
                p[a] = s, p[(a + 1) % 3] = i * 2.f / n - 1.f, p[(a + 2) % 3] = j * 2.f / n - 1.f;
                glm::vec3 d = normalize(p);
                if (stone) {
                    p = glm::mix(p * .82f, d * 1.12f, .55f);
                    for (const auto& c : cuts) if (const float over = dot(p, glm::vec3(c)) - c.w; over > 0.f) p -= glm::vec3(c) * over * .92f;
                } else p = d;
                v.push_back({p, d});
            }
            for (int j = 0; j < n; ++j) for (int i = 0; i < n; ++i) {
                const uint32_t q = first + j * (n + 1) + i;
                ix.insert(ix.end(), {q, q + 1, q + n + 1, q + 1, q + n + 2, q + n + 1});
            }
        }
        if (stone) {
            // Shaded by its own planes: every triangle keeps its corners to itself.
            vector<Corner> flat;
            vector<uint32_t> run;
            for (size_t k = chipFirst[kind]; k < ix.size(); k += 3) {
                glm::vec3 p[3];
                for (int c = 0; c < 3; ++c) p[c] = v[chipBase[kind] + ix[k + c]].p;
                glm::vec3 m = cross(p[1] - p[0], p[2] - p[0]);
                if (length(m) < 1e-6f) continue;
                m = normalize(m);
                if (dot(m, p[0]) < 0.f) m = -m;
                for (int c = 0; c < 3; ++c) run.push_back(uint32_t(flat.size())), flat.push_back({p[c], normalize(m + .35f * normalize(p[c]))});
            }
            v.resize(chipBase[kind]), ix.resize(chipFirst[kind]);
            v.insert(v.end(), flat.begin(), flat.end()), ix.insert(ix.end(), run.begin(), run.end());
        }
        end(kind);
    }
    chipVertices = buffer(v.size() * sizeof(Corner), BufferUsage::Vertex, v.data());
    chipIndices = buffer(ix.size() * 4, BufferUsage::Index, ix.data());
    chipBuffer = buffer(size_t(Wild::mostChips) * sizeof(Wild::Chip), BufferUsage::Storage, nullptr);
    BindGroupLayoutEntry row{};
    row.binding = 0;
    row.visibility = ShaderStage::Vertex | ShaderStage::Fragment;
    row.buffer.type = BufferBindingType::ReadOnlyStorage;
    auto rows = layoutOf({row});
    BindGroupEntry e{};
    e.buffer = chipBuffer;
    e.size = chipBuffer.GetSize();
    BindGroupDescriptor g{};
    g.layout = rows;
    g.entryCount = 1;
    g.entries = &e;
    chipGroup = device.CreateBindGroup(&g);
    static VertexAttribute a[2];
    a[0].format = a[1].format = VertexFormat::Float32x3;
    a[1].offset = 12, a[1].shaderLocation = 1;
    VertexBufferLayout vb{};
    vb.arrayStride = sizeof(Corner), vb.attributeCount = 2, vb.attributes = a;
    PipelineSpec s;
    s.buffers = {vb};
    s.extra = {textures, rows};
    s.cull = CullMode::None;
    s.vertex = "vsChip";
    s.fragment = "fsChip";
    auto code = shader({"sky", "frame", "light", "road", "relief", "land", "chips"});
    twin(chipMain, code, s);
    s.vertex = "vsChipDepth";
    s.fragment = nullptr;
    s.target = WildView::Near;
    pipeline(chipNear, code, s);
}
void Wild::Impl::drawChips(RenderPassEncoder& pass, WildView::Id id) {
    if ((id != WildView::Main && id != WildView::Near) || !accumulate(chipRun.begin(), chipRun.end(), 0u)) return;
    pass.SetPipeline(id == WildView::Main ? chipMain.get() : chipNear);
    if (id == WildView::Main) bind(pass, id);
    else {
        const uint32_t offset = stride * id;
        pass.SetBindGroup(0, shadowGroup, 1, &offset);
    }
    pass.SetBindGroup(1, siteGroup);
    pass.SetBindGroup(2, chipGroup);
    pass.SetVertexBuffer(0, chipVertices);
    pass.SetIndexBuffer(chipIndices, IndexFormat::Uint32);
    for (int k = 0; k < chipShapes; ++k)
        if (chipRun[k]) pass.DrawIndexed(chipCount[k], chipRun[k], chipFirst[k], int(chipBase[k]), chipStart[k]);
}
void Wild::chips(const vector<Chip>& all) {
    auto& m = *impl;
    m.chipRun = {}, m.chipStart = {};
    if (all.empty()) return;
    const size_t n = min(all.size(), size_t(mostChips));
    for (size_t i = 0; i < n; ++i) ++m.chipRun[clamp(int(all[i].tint.w + .5f), 0, Impl::chipShapes - 1)];
    uint32_t at = 0;
    for (int k = 0; k < Impl::chipShapes; ++k) m.chipStart[k] = at, at += m.chipRun[k];
    static vector<Chip> sorted;
    sorted.resize(n);
    auto next = m.chipStart;
    for (size_t i = 0; i < n; ++i) sorted[next[clamp(int(all[i].tint.w + .5f), 0, Impl::chipShapes - 1)]++] = all[i];
    r.queue.WriteBuffer(m.chipBuffer, 0, sorted.data(), n * sizeof(Chip));
}
void Wild::holes(const vector<Hole>& all) {
    vector<glm::vec4> rows(1024, glm::vec4(0.f));
    vector<vector<glm::vec4>> cells(1024);
    const size_t first = all.size() > size_t(mostHoles) ? all.size() - mostHoles : 0;
    for (size_t k = first; k < all.size(); ++k) {
        const auto& h = all[k];
        const double r = hypot(h.half.x, h.half.z);
        set<uint32_t> seen;
        for (int j = int(floor((h.at.z - r) / 8.)); j <= int(floor((h.at.z + r) / 8.)); ++j)
            for (int i = int(floor((h.at.x - r) / 8.)); i <= int(floor((h.at.x + r) / 8.)); ++i)
                if (const uint32_t c = uint32_t(unsigned(i) * 73856093u ^ unsigned(j) * 19349663u) & 1023u; seen.insert(c).second && cells[c].size() < 80) {
                    cells[c].push_back(glm::vec4(glm::vec3(h.at), float(h.yaw))), cells[c].push_back(glm::vec4(glm::vec3(h.half), 0.f));
                }
    }
    for (int c = 0; c < 1024; ++c) {
        if (cells[c].empty() || rows.size() + cells[c].size() > size_t(1024 + 2 * 4 * mostHoles)) continue;
        rows[c] = glm::vec4(float(rows.size()), float(cells[c].size() / 2), 0.f, 0.f);
        rows.insert(rows.end(), cells[c].begin(), cells[c].end());
    }
    r.queue.WriteBuffer(impl->holeBuffer, 0, rows.data(), rows.size() * sizeof(glm::vec4));
}
} // namespace coast
