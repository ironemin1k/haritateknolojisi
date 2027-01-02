// Trees, shrubs, boulders and the undergrowth: made, culled and drawn by the card.
#include "wild_parts.h"
namespace coast {
int Wild::Impl::kindId(const string& name) const {
    for (int i = 0; i < int(kindNames.size()); ++i)
        if (kindNames[i] == name) return i;
    throw runtime_error("Missing plant model " + name);
}

void Wild::Impl::loadWoods(const Json& scene, const Assets& assets) {
    auto models = openPart("plants");
    for (auto n : {"leaf", "leafNormal", "bark", "barkNormal", "crown", "crownNormal", "rock", "rockNormal"}) upload(models, n);
    for (const auto& m : models.db.at("models")) {
        Kind k;
        const auto& c = m.at("centre");
        const string name = m.at("name");
        const int image = m.at("image");
        const float scale = m.at("scale"), radius = m.at("radius");
        const bool rock = image < 0, shrub = !rock && radius * scale < 3.2f;
        k.centre = {c[0], c[1], c[2], radius};
        k.tint = {m.at("tint")[0], m.at("tint")[1], m.at("tint")[2], scale};
        k.info = {rock ? min(4000.f, radius * scale * 420.f) : shrub ? 420.f + radius * scale * 300.f : 60000.f,
                  rock ? 2.f : shrub ? 1.f : 0.f, float(image), m.at("height").get<float>()};
        const bool herb = image == -2;
        k.leaf = autumnOf(name);
        if (herb) {
            k.info = {120.f, 1.f, -2.f, k.info.w};
            k.leaf.w = -1.f;
        }
        if (!rock && !shrub && kinds.size() < barkLayer.size()) {
            // Last byte of a tree vertex is its material. Follow the
            // actual trunk in the atlas, including custom tree variants.
            const auto& lod = m.at("lods").at(0);
            const auto base = lod.at(2).get<size_t>();
            const auto* vertices = models.at<uint8_t>(models.db.at("vertices"));
            const auto* indices = models.at<uint32_t>(models.db.at("indices")) + lod.at(0).get<size_t>();
            const size_t count = lod.at(1);
            for (size_t i=0; i<count; ++i) {
                const auto layer = vertices[28 * (base + indices[i]) + 27];
                if (layer >= 64 && layer < 128) {
                    barkLayer[kinds.size()] = layer - 64;
                    break;
                }
            }
        }
        (herb ? herbKinds : kinds).push_back(k);
        (herb ? herbNames : kindNames).push_back(name);
        auto& mesh = (herb ? herbMeshes : meshes).emplace_back();
        int n = 0;
        for (const auto& l : m.at("lods")) mesh[n++] = {l[0].get<uint32_t>(), l[1].get<uint32_t>(), l[2].get<uint32_t>()};
    }
    const auto& v = models.db.at("vertices");
    const auto& i = models.db.at("indices");
    vertexBuffer = buffer(v[1], BufferUsage::Vertex, models.at<char>(v));
    indexBuffer = buffer(i[1], BufferUsage::Index, models.at<char>(i));

    // Trees of the valley and the coast keep their places; the new models take over their looks.
    vector<vector<Plant>> added(3);
    vector<vector<int64_t>> from(3);
    old.clear();
    for (int w = 0; w < 3; ++w) {
        static_assert(sizeof(Plant) == sizeof(WildSurvey::Plant));
        const auto* data = reinterpret_cast<const Plant*>(survey_.stands[w].data.data());
        const size_t count = survey_.stands[w].count;
        auto cellOf = [&](const Plant& a) {
            const int x = glm::clamp(int((a.p.x - land_.x0) / cellSize), 0, cellsX - 1);
            const int z = glm::clamp(int((a.p.z - land_.z0) / cellSize), 0, cellsZ - 1);
            return z * cellsX + x;
        };
        Wood wood;
        wood.start.assign(cellsX * cellsZ + 1, 0);
        wood.span.assign(cellsX * cellsZ, {1e9f, -1e9f, 6.f});
        for (size_t k = 0; k < count; ++k) ++wood.start[cellOf(data[k]) + 1];
        for (auto& a : added[w]) ++wood.start[cellOf(a) + 1];
        for (int c = 0; c < cellsX * cellsZ; ++c) wood.start[c + 1] += wood.start[c];
        const auto base = uint32_t(plants.size());
        plants.resize(base + count + added[w].size());
        auto cursor = wood.start;
        auto place = [&](const Plant& a) {
            const int c = cellOf(a);
            const uint32_t at = base + cursor[c]++;
            plants[at] = a;
            if ((a.w >> 14 & 255) == 255) plants[at].w -= 1u << 14;
            wood.span[c].x = min(wood.span[c].x, a.p.y);
            wood.span[c].y = max(wood.span[c].y, a.p.y);
            // The CPU rejects entire stands before cull.wgsl sees the
            // individual crowns. Budget the same overhang, only where a
            // trained tree can actually extend past the edge of the cell.
            if (a.p.y > 540.f) {
                const auto& kind = kinds[a.w & 63u];
                if (kind.info.y < .5f) {
                    const double x = a.p.x - land_.x0 - (c % cellsX) * cellSize;
                    const double z = a.p.z - land_.z0 - (c / cellsX) * cellSize;
                    const double inside = max(0., min({x, z, cellSize - x, cellSize - z}));
                    const float height = kind.info.w * kind.tint.w * (.3f + 1.7f * ((a.w >> 14) & 255u) / 255.f);
                    const float lean = .57f * height * glm::smoothstep(540.f, 1140.f, a.p.y);
                    wood.span[c].z = max(wood.span[c].z, 6.f + lean - float(inside));
                    wood.margin = max(wood.margin, double(wood.span[c].z));
                }
            }
            return at;
        };
        planted[w].resize(count);
        for (size_t k = 0; k < count; ++k) planted[w][k] = place(data[k]);
        for (size_t k = 0; k < added[w].size(); ++k) origin[from[w][k]] = place(added[w][k]);
        for (auto& s : wood.start) s += base;
        wood.reach = w == 0 ? 1e9 : w == 1 ? 1500. : 4200.;
        wood.tall = w == 0 ? 34. : w == 1 ? 6. : 24.;
        woods.push_back(move(wood));
    }
    looseBase = uint32_t(plants.size());
    looseKinds = {kindId("boulder1"), kindId("boulder2"), kindId("boulder3")};
    for (int k = 0; k < mostStones; ++k) plants.push_back({{float(maxPoses + k), 0.f, 0.f}, 255u << 14});
    plantBuffer = buffer(plants.size() * sizeof(Plant), BufferUsage::Storage, plants.data());
    kindBuffer = buffer(kinds.size() * sizeof(Kind), BufferUsage::Storage, kinds.data());
    poseBuffer = buffer((maxPoses + mostStones) * sizeof(Posed), BufferUsage::Storage);
    for (int k = maxPoses - 1; k >= 0; --k) freePoses.push_back(k);
}

BindGroupLayout Wild::Impl::layoutOf(initializer_list<BindGroupLayoutEntry> list) {
    vector<BindGroupLayoutEntry> e(list);
    BindGroupLayoutDescriptor d{};
    d.entryCount = e.size();
    d.entries = e.data();
    return device.CreateBindGroupLayout(&d);
}

BindGroupLayoutEntry Wild::Impl::bufferEntry(uint32_t binding, ShaderStage stage, BufferBindingType type) {
    BindGroupLayoutEntry e{};
    e.binding = binding;
    e.visibility = stage;
    e.buffer.type = type;
    return e;
}

BindGroupLayoutEntry Wild::Impl::textureEntry(uint32_t binding, ShaderStage stage) {
    BindGroupLayoutEntry e{};
    e.binding = binding;
    e.visibility = stage;
    e.texture.sampleType = TextureSampleType::Float;
    e.texture.viewDimension = TextureViewDimension::e2DArray;
    return e;
}

BindGroup Wild::Impl::groupOf(const BindGroupLayout& layout, initializer_list<Buffer> buffers, initializer_list<const char*> maps) {
    vector<BindGroupEntry> e;
    for (auto& b : buffers) {
        auto& x = e.emplace_back();
        x.binding = uint32_t(e.size() - 1);
        x.buffer = b;
        x.size = b.GetSize();
    }
    for (auto m : maps) {
        auto& x = e.emplace_back();
        x.binding = uint32_t(e.size() - 1);
        TextureViewDescriptor v{};
        v.dimension = TextureViewDimension::e2DArray;
        x.textureView = textures.at(m).CreateView(&v);
    }
    BindGroupDescriptor d{};
    d.layout = layout;
    d.entryCount = e.size();
    d.entries = e.data();
    return device.CreateBindGroup(&d);
}

ComputePipeline Wild::Impl::compute(const ShaderModule& code, const BindGroupLayout& own, const char* entry) {
    BindGroupLayout l[] = {depthLayout, own};
    PipelineLayoutDescriptor ld{};
    ld.bindGroupLayoutCount = 2;
    ld.bindGroupLayouts = l;
    ComputePipelineDescriptor d{};
    d.layout = device.CreatePipelineLayout(&ld);
    d.compute.module = code;
    d.compute.entryPoint = entry;
    return device.CreateComputePipeline(&d);
}

void Wild::Impl::initWoods() {
    const auto V = ShaderStage::Vertex, F = ShaderStage::Fragment, C = ShaderStage::Compute;
    const auto R = BufferBindingType::ReadOnlyStorage, S = BufferBindingType::Storage;
    cullLayout = layoutOf({bufferEntry(0, C, R), bufferEntry(1, C, R), bufferEntry(2, C, R), bufferEntry(3, C, S), bufferEntry(4, C, S),
                           bufferEntry(5, C, R), bufferEntry(6, C, BufferBindingType::Uniform)});
    drawLayout = layoutOf({bufferEntry(0, V, R), bufferEntry(1, V, R), bufferEntry(2, V, R), bufferEntry(3, V, R), textureEntry(4, F),
                           textureEntry(5, F), textureEntry(6, F), textureEntry(7, F), textureEntry(8, F), textureEntry(9, F),
                           textureEntry(10, F), textureEntry(11, F)});
    cullPipeline = compute(shader({"sky", "frame", "light", "plants", "plantlight", "cull"}), cullLayout);
    const auto K = uint32_t(kinds.size());
    for (int id = 0; id < WildView::Count; ++id) {
        auto& w = viewWoods[id];
        w.caps = id == WildView::Main       ? glm::uvec4(768, 6144, 9000, 700000)
                 : id == WildView::Near     ? glm::uvec4(4, 3000, 1500, 60000)
                 : id == WildView::District ? glm::uvec4(4, 64, 4000, 200000)
                 : id >= WildView::Mirror0   ? glm::uvec4(4, 600, 768, 260000)
                                            : glm::uvec4(4, 64, 400, 260000);
        const size_t total = size_t(K) * (w.caps.x + w.caps.y + w.caps.z) + w.caps.w;
        w.maxJobs = 40000;
        w.jobs = buffer(w.maxJobs * 16, BufferUsage::Storage);
        w.calls = buffer((3 * K + 1) * 20, BufferUsage::Storage | BufferUsage::Indirect);
        w.shown = buffer(total * 8, BufferUsage::Storage);
        w.info = buffer(sizeof(CullData), BufferUsage::Uniform);
        w.cull = groupOf(cullLayout, {plantBuffer, kindBuffer, w.jobs, w.calls, w.shown, poseBuffer, w.info});
        w.draw = groupOf(drawLayout, {plantBuffer, kindBuffer, w.shown, poseBuffer},
                         {"leaf", "leafNormal", "bark", "barkNormal", "crown", "crownNormal", "rock", "rockNormal"});
    }
    static VertexAttribute a[4];
    a[0].format = VertexFormat::Float32x3;
    a[1].format = VertexFormat::Float32x2;
    a[1].offset = 12;
    a[1].shaderLocation = 1;
    a[2].format = VertexFormat::Snorm8x4;
    a[2].offset = 20;
    a[2].shaderLocation = 2;
    a[3].format = VertexFormat::Unorm8x4;
    a[3].offset = 24;
    a[3].shaderLocation = 3;
    VertexBufferLayout vb{};
    vb.arrayStride = 28;
    vb.attributeCount = 4;
    vb.attributes = a;
    auto code = shader({"sky", "frame", "light", "plants", "tree", "treedepth", "stump"});
    PipelineSpec s;
    s.extra = {drawLayout};
    s.buffers = {vb};
    s.cull = CullMode::None;
    twin(treeMain, code, s);
    s.target = WildView::Cube0;
    pipeline(treeCube, code, s);
    s.target = WildView::Near;
    s.fragment = "fsDepth";
    pipeline(treeShadow, shader({"sky", "frame", "light", "plants", "tree", "treedepth"}), s);
    s.buffers.clear();
    s.vertex = "vsImage";
    s.strip = true;
    s.fragment = "fsImageDepth";
    pipeline(imageShadow, code, s);
    s.fragment = "fsImage";
    s.target = WildView::Main;
    twin(imageMain, code, s);
    s.target = WildView::Cube0;
    pipeline(imageCube, code, s);
    s.strip = false;
    s.vertex = "vsStump";
    s.fragment = "fsStump";
    s.target = WildView::Main;
    twin(stumpMain, code, s);
    s.target = WildView::Cube0;
    pipeline(stumpCube, code, s);
    s.target = WildView::Near;
    s.fragment = nullptr;
    pipeline(stumpShadow, code, s);
}

void Wild::Impl::selectWoods(WildView::Id id, const glm::dvec4* planes, const glm::dvec3& from, double limit, double ppr) {
    copy(planes, planes + 6, views[id]);
    auto& w = viewWoods[id];
    w.active = true;
    vector<glm::uvec4> jobs;
    struct Stand {
        double d;
        uint32_t first, count, grow;
    };
    vector<Stand> seen;
    const auto K = uint32_t(kinds.size());
    for (const auto& wood : woods) {
        // Only the cells within reach; the rest would fail the test for distance.
        const double most = min(limit, wood.reach) + wood.margin + 2.;
        const auto cell = [&](double v, double zero, int cells) { return int(glm::clamp(floor((v - zero) / cellSize), 0., cells - 1.)); };
        const int x0 = cell(from.x - most, land_.x0, cellsX), x1 = cell(from.x + most, land_.x0, cellsX);
        const int z0 = cell(from.z - most, land_.z0, cellsZ), z1 = cell(from.z + most, land_.z0, cellsZ);
        for (int cz = z0; cz <= z1; ++cz)
            for (int cx = x0; cx <= x1; ++cx) {
                const int c = cz * cellsX + cx;
                uint32_t first = wood.start[c], count = wood.start[c + 1] - first;
                if (!count) continue;
                const double pad = wood.span[c].z;
                const glm::dvec3 lo(land_.x0 + cx * cellSize - pad, wood.span[c].x - 2., land_.z0 + cz * cellSize - pad);
                const glm::dvec3 hi(lo.x + cellSize + 2. * pad, wood.span[c].y + wood.tall, lo.z + cellSize + 2. * pad);
                const double d = length(glm::max(glm::max(lo - from, from - hi), glm::dvec3(0.)));
                if (d > min(limit, wood.reach)) continue;
                const auto m = (lo + hi) * .5, e = (hi - lo) * .5;
                bool out = false;
                for (int k = 0; k < 6 && !out; ++k) {
                    glm::dvec3 n(planes[k]);
                    out = dot(n, m) + planes[k].w + dot(glm::abs(n), e) < 0.;
                }
                if (out || (id == WildView::Main && horizon.hides(from, lo, hi))) continue;
                // Far woods thin out while the survivors fill the gaps.
                const double keep = id == WildView::Main ? glm::clamp(1.35 - d / 5200., .30, 1.)
                                    : id >= WildView::Mirror0 ? 1.
                                    : id >= WildView::Cube0 ? glm::clamp(1.08 - d / 1500., .22, 1.) : 1.;
                const auto grow = uint32_t(100. * pow(1. / keep, .42));
                count = max(1u, uint32_t(count * keep));
                seen.push_back({d, first, count, grow});
            }
    }
    // Near stands first: their crowns hide what follows before it is shaded.
    if (id == WildView::Main || id >= WildView::Mirror0) ranges::sort(seen, {}, &Stand::d);
    if (looseCount && id != WildView::District) jobs.push_back({looseBase, looseCount, 100, 0});
    for (const auto& s : seen)
        for (uint32_t k = 0; k < s.count; k += 64) jobs.push_back({s.first + k, min(64u, s.count - k), s.grow, 0});
    if (jobs.size() > w.maxJobs) jobs.resize(w.maxJobs);
    w.jobCount = uint32_t(jobs.size());
    if (!jobs.empty()) queue.WriteBuffer(w.jobs, 0, jobs.data(), jobs.size() * 16);
    vector<uint32_t> calls;
    uint32_t base = 0;
    for (int l = 0; l < 3; ++l)
        for (uint32_t k = 0; k < K; ++k) {
            const auto& m = meshes[k][l];
            calls.insert(calls.end(), {m[1], 0u, m[0], m[2], base});
            base += w.caps[l];
        }
    calls.insert(calls.end(), {4u, 0u, 0u, base, 0u});
    queue.WriteBuffer(w.calls, 0, calls.data(), calls.size() * 4);
    CullData c{};
    c.caps = w.caps;
    c.mode = {id == WildView::Main ? 0u : id == WildView::Near ? 1u : id == WildView::District ? 2u : id >= WildView::Mirror0 ? 4u : 3u, K, 0u, 0u};
    if (id == WildView::Near) {
        c.mode.z = sunVolume.mode.z;
        copy_n(sunVolume.receivers, c.mode.z, c.receivers);
    }
    // Use the projected area of a crown, retaining detailed nearby shadows.
    c.lens = {float(ppr), 210.f, id == WildView::Near ? 58.f : 72.f, 1.1f};
    queue.WriteBuffer(w.info, 0, &c, sizeof c);
}

void Wild::Impl::cullWoods(CommandEncoder& enc, WildView::Id id) {
    auto& w = viewWoods[id];
    if (!w.active || !w.jobCount) return;
    auto pass = enc.BeginComputePass();
    const uint32_t offset = stride * id;
    pass.SetPipeline(cullPipeline);
    pass.SetBindGroup(0, depthGroup, 1, &offset);
    pass.SetBindGroup(1, w.cull);
    pass.DispatchWorkgroups(w.jobCount);
    pass.End();
}

void Wild::Impl::drawWoods(RenderPassEncoder& pass, WildView::Id id) {
    auto& w = viewWoods[id];
    if (!w.active || !w.jobCount) return;
    const bool main = id == WildView::Main, shadow = id == WildView::Near || id == WildView::District;
    const auto K = uint32_t(kinds.size());
    const uint32_t offset = stride * id;
    pass.SetPipeline(main ? treeMain.get() : shadow ? treeShadow : treeCube);
    pass.SetBindGroup(0, shadow ? shadowGroup : frameGroup, 1, &offset);
    pass.SetBindGroup(1, w.draw);
    pass.SetVertexBuffer(0, vertexBuffer);
    pass.SetIndexBuffer(indexBuffer, IndexFormat::Uint32);
    for (int l = main ? 0 : 1; l < 3; ++l)
        for (uint32_t k = 0; k < K; ++k)
            if (meshes[k][l][1]) pass.DrawIndexedIndirect(w.calls, (l * K + k) * 20);
    pass.SetPipeline(main ? imageMain.get() : shadow ? imageShadow : imageCube);
    pass.DrawIndirect(w.calls, 3 * K * 20);
    if (!stumps.empty()) {
        pass.SetPipeline(main ? stumpMain.get() : shadow ? stumpShadow : stumpCube);
        for (const auto& [slot, root] : stumps) {
            bool outside=false;
            for (const auto& plane : views[id])
                if (dot(glm::dvec3(plane), glm::dvec3(root)) + plane.w < -2.) { outside=true; break; }
            // 32 sectors, a skirt, two pairs of rings and torn fibres.
            if (!outside) pass.Draw(32*6*7,1,0,slot);
        }
    }
}

void Wild::Impl::initScatter() {
    // Small stones share the boulders' scans.
    auto small = [&](const char* name, float scale, float reach) {
        const int k = kindId(name);
        auto kind = kinds[k];
        kind.tint.w *= scale;
        kind.info.x = reach;
        kind.info.z = -2.f; // scale starts at zero for scattered plants and pebbles
        herbKinds.push_back(kind);
        herbNames.push_back(name);
        herbMeshes.push_back({meshes[k][1], meshes[k][2], meshes[k][2]});
    };
    small("moss7", .34f, 60.f);
    small("moss9", .34f, 60.f);
    small("moss10", .34f, 60.f);
    small("moss12", .34f, 60.f);
    small("log", .17f, 60.f); // a fallen trunk, small: a bough
    const auto V = ShaderStage::Vertex, C = ShaderStage::Compute;
    const auto R = BufferBindingType::ReadOnlyStorage, S = BufferBindingType::Storage;
    const auto K = uint32_t(herbKinds.size());
    herbKindBuffer = buffer(K * sizeof(Kind), BufferUsage::Storage, herbKinds.data());
    strewPlants = buffer(strewTotal * sizeof(Plant), BufferUsage::Storage);
    strewCalls = buffer(3 * K * 20 + 52, BufferUsage::Storage | BufferUsage::Indirect);
    strewShown = buffer(size_t(3) * K * strewCap * 8, BufferUsage::Storage);
    bladeBuffer = buffer((nearBlades + farBlades + strewCap * 2) * sizeof(Plant), BufferUsage::Storage);
    // Each near blade has three left/right pairs and a tip. Reuse the seven
    // vertices across all five triangles, including their wind and terrain lookups.
    array<uint16_t, 18 * 15> indices{};
    constexpr uint16_t blade[] = {0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6};
    for (size_t i = 0; i < indices.size(); ++i) indices[i] = uint16_t(7 * (i / 15) + blade[i % 15]);
    bladeIndices = buffer(sizeof(indices), BufferUsage::Index, indices.data());
    strewInfo = buffer(sizeof(StrewData), BufferUsage::Uniform);
    tally = buffer(16, BufferUsage::Storage);
    strewLayout = layoutOf({bufferEntry(0, C, S), bufferEntry(1, C, R), bufferEntry(2, C, S), bufferEntry(3, C, S), bufferEntry(4, C, S),
                            bufferEntry(5, C, BufferBindingType::Uniform), bufferEntry(6, C, S)});
    bladeLayout = layoutOf({bufferEntry(0, V, R)});
    strewGroup = groupOf(strewLayout, {strewPlants, herbKindBuffer, strewCalls, strewShown, bladeBuffer, strewInfo, tally});
    bladeGroup = groupOf(bladeLayout, {bladeBuffer});
    herbGroup = groupOf(drawLayout, {strewPlants, herbKindBuffer, strewShown, poseBuffer},
                        {"leaf", "leafNormal", "bark", "barkNormal", "crown", "crownNormal", "rock", "rockNormal"});
    auto code = shader({"sky", "frame", "light", "road", "relief", "plants", "plantlight", "scatter"});
    strewPipeline = compute(code, strewLayout);
    closePipeline = compute(code, strewLayout, "close");
    auto grass = shader({"sky", "frame", "light", "road", "relief", "plants", "grass"});
    PipelineSpec s;
    s.extra = {bladeLayout};
    s.cull = CullMode::None;
    s.vertex = "vsNear";
    twin(grassNear, grass, s);
    s.vertex = "vsFar";
    twin(grassFar, grass, s);
    s.cull = CullMode::Back, s.vertex = "vsGrit", s.fragment = "fsGrit";
    twin(gritMain, shader({"sky", "frame", "light", "road", "relief", "land", "grit"}), s);
}

int Wild::Impl::herbId(const string& name) const {
    for (int i = 0; i < int(herbNames.size()); ++i)
        if (herbNames[i] == name) return i;
    throw runtime_error("Missing herb " + name);
}

void Wild::Impl::strew(CommandEncoder& enc, double ppr, bool split) {
    const auto K = uint32_t(herbKinds.size());
    StrewData d{};
    d.caps = {nearBlades, farBlades, K, strewCap};
    d.lens = {float(ppr), float(strewTotal), 0.f, 0.f};
    // spacing, reach, first kind, kinds | rule, smallest, largest (for grass: where it is up), share kept far away
    d.layers[0] = {{.30f, split ? 38.f : 54.f, 0.f, 0.f}, {0.f, 1.f, 1.f, .75f}};
    d.layers[1] = {{.48f, 132.f, 0.f, 0.f}, {1.f, 20.f, 31.f, .55f}};
    d.layers[2] = {{.62f, 112.f, float(herbId("daisy")), 5.f}, {2.f, .6f, 1.35f, .32f}};
    d.layers[3] = {{1.05f, 150.f, float(herbId("nettle")), 5.f}, {3.f, .6f, 1.6f, .30f}};
    d.layers[4] = {{1.25f, 165.f, float(herbId("fern1")), 2.f}, {4.f, .7f, 1.8f, .4f}};
    d.layers[5] = {{.80f, 105.f, float(herbId("moss7")), 4.f}, {5.f, .32f, 1.9f, .30f}};
    d.layers[6] = {{1.20f, 330.f, 0.f, 0.f}, {1.f, 88.f, 126.f, .45f}};
    d.layers[7] = {{.105f, 12.5f, 0.f, 0.f}, {6.f, 0.f, 0.f, 0.f}}; // GRIT in shaders/road.wgsl
    // Fines round the outcrops and dead wood under the crowns. Both follow the map of tools/karta/sastav.py.
    d.layers[8] = {{.40f, 44.f, float(herbId("moss7")), 4.f}, {5.f, .10f, .62f, .25f}};
    d.layers[9] = {{.92f, 62.f, float(herbId("log")), 1.f}, {7.f, .22f, 1.25f, .30f}};
    // A second, closer sward round the eye. From the seat of a car the first fifteen metres decide whether a meadow is one.
    d.layers[10] = {{.14f, split ? 11.f : 19.f, 0.f, 0.f}, {0.f, 1.f, 1.f, .16f}};
    // Keep spacing and seed locations identical. Fade the outer rings sooner
    // in split view.
    if (split) {
        for (int k : {1, 2, 3, 4, 5, 6, 8, 9}) d.layers[k].a.y *= .8f;
    }
    // Pack the differently sized grids into one dispatch. Their
    // original two-dimensional coordinates are also the plant seeds.
    uint32_t groups = 0;
    for (auto& layer : d.layers) {
        const bool enabled = layer.a.x > 0.f && layer.a.y > 0.f;
        const uint32_t radius = enabled ? uint32_t(ceil(layer.a.y / layer.a.x)) : 0;
        const uint32_t side = enabled ? (2 * radius + 1 + 7) / 8 : 0;
        layer.grid = {groups, side, groups + side * side, radius};
        groups += side * side;
    }
    queue.WriteBuffer(strewInfo, 0, &d, sizeof d);
    vector<uint32_t> calls;
    uint32_t base = 0;
    for (int l = 0; l < 3; ++l)
        for (uint32_t k = 0; k < K; ++k, base += strewCap) {
            const auto& m = herbMeshes[k][l];
            calls.insert(calls.end(), {m[1], 0u, m[0], m[2], base});
        }
    calls.insert(calls.end(), {18u * 15u, 0u, 0u, 0u, 0u, 20u * 3u, 0u, 0u, nearBlades, 60u, 0u, 0u, nearBlades + farBlades});
    queue.WriteBuffer(strewCalls, 0, calls.data(), calls.size() * 4);
    const uint32_t zero[4]{};
    queue.WriteBuffer(tally, 0, zero, sizeof zero);
    auto pass = enc.BeginComputePass();
    const uint32_t offset = stride * WildView::Main;
    pass.SetPipeline(strewPipeline);
    pass.SetBindGroup(0, depthGroup, 1, &offset);
    pass.SetBindGroup(1, strewGroup);
    pass.DispatchWorkgroups(groups);
    pass.SetPipeline(closePipeline);
    pass.DispatchWorkgroups(1);
    pass.End();
}

void Wild::Impl::drawScatter(RenderPassEncoder& pass) {
    const auto K = uint32_t(herbKinds.size());
    const uint32_t offset = stride * WildView::Main;
    pass.SetPipeline(treeMain);
    pass.SetBindGroup(0, frameGroup, 1, &offset);
    pass.SetBindGroup(1, herbGroup);
    pass.SetVertexBuffer(0, vertexBuffer);
    pass.SetIndexBuffer(indexBuffer, IndexFormat::Uint32);
    for (uint32_t k = 0; k < 3 * K; ++k) pass.DrawIndexedIndirect(strewCalls, k * 20);
    pass.SetPipeline(grassNear);
    pass.SetBindGroup(1, bladeGroup);
    pass.SetIndexBuffer(bladeIndices, IndexFormat::Uint16);
    pass.DrawIndexedIndirect(strewCalls, 3 * K * 20);
    pass.SetPipeline(grassFar);
    pass.DrawIndirect(strewCalls, 3 * K * 20 + 20);
    pass.SetPipeline(gritMain);
    pass.DrawIndirect(strewCalls, 3 * K * 20 + 36);
}
} // namespace coast
