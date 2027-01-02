// The land itself, its materials, the skyline, lakes, sites and waterfalls.
#include "wild_parts.h"
#include "road_shelves.h"
namespace coast {
Wild::Impl::Impl(Renderer& renderer, const WildSurvey& s)
: r(renderer), device(renderer.device), queue(renderer.queue), land_(s.ground), survey_(s) {
    land = openPart("land");
    maps = openPart("maps");
    scans = openPart("scans");
    roads = openPart("roads");
}

TextureFormat Wild::Impl::format(const string& f) {
    static const unordered_map<string, TextureFormat> known = {
        {"bc4-r-unorm", TextureFormat::BC4RUnorm},           {"bc5-rg-unorm", TextureFormat::BC5RGUnorm},
        {"bc7-rgba-unorm", TextureFormat::BC7RGBAUnorm},     {"bc7-rgba-unorm-srgb", TextureFormat::BC7RGBAUnormSrgb},
        {"rgba8unorm", TextureFormat::RGBA8Unorm}};
    return known.at(f);
}

Texture Wild::Impl::upload(const Part& part, const string& name) {
    const auto& t = part.db.at("textures").at(name);
    const string f = t.at("format");
    const bool block = f.starts_with("bc");
    const uint32_t unit = f.starts_with("bc4") ? 8 : block ? 16 : 4;
    TextureDescriptor d{};
    d.size = {t.at("w"), t.at("h"), t.at("layers")};
    d.format = format(f);
    d.mipLevelCount = t.at("mips");
    d.usage = TextureUsage::TextureBinding | TextureUsage::CopyDst;
    auto tex = device.CreateTexture(&d);
    for (uint32_t layer = 0; layer < d.size.depthOrArrayLayers; ++layer)
        for (uint32_t m = 0; m < d.mipLevelCount; ++m) {
            const auto& range = t.at("levels").at(layer).at(m);
            uint32_t w = max(1u, d.size.width >> m), h = max(1u, d.size.height >> m);
            if (block) w = (w + 3) / 4 * 4, h = (h + 3) / 4 * 4;
            const uint32_t columns = block ? w / 4 : w, rows = block ? h / 4 : h;
            if (range.at(1).get<size_t>() != size_t(columns) * rows * unit)
                throw runtime_error("Texture size mismatch " + name);
            TexelCopyTextureInfo dst{};
            dst.texture = tex;
            dst.mipLevel = m;
            dst.origin = {0, 0, layer};
            TexelCopyBufferLayout l{};
            l.bytesPerRow = columns * unit;
            l.rowsPerImage = rows;
            Extent3D size{w, h, 1};
            queue.WriteTexture(&dst, part.at<char>(range), size_t(columns) * rows * unit, &l, &size);
        }
    textures[name] = tex;
    return tex;
}

Texture Wild::Impl::raw(const char* name, TextureFormat f, uint32_t w, uint32_t h, const void* data, uint32_t texel) {
    TextureDescriptor d{};
    d.size = {w, h, 1};
    d.format = f;
    d.usage = TextureUsage::TextureBinding | TextureUsage::CopyDst;
    auto tex = device.CreateTexture(&d);
    TexelCopyTextureInfo dst{};
    dst.texture = tex;
    TexelCopyBufferLayout l{};
    l.bytesPerRow = w * texel;
    l.rowsPerImage = h;
    Extent3D size{w, h, 1};
    queue.WriteTexture(&dst, data, size_t(w) * h * texel, &l, &size);
    textures[name] = tex;
    return tex;
}

Buffer Wild::Impl::buffer(size_t size, BufferUsage usage, const void* data) {
    BufferDescriptor d{};
    d.size = (size + 3) / 4 * 4;
    d.usage = usage | BufferUsage::CopyDst;
    auto b = device.CreateBuffer(&d);
    if (data) queue.WriteBuffer(b, 0, data, size);
    return b;
}

ShaderModule Wild::Impl::shader(initializer_list<string> files) {
    string code = "diagnostic(off, derivative_uniformity);\n";
    for (auto& f : files) {
        if (f == "land") code += shelfShader() + readText("shaders/drainage.wgsl") + "\n" + readText("shaders/ranges.wgsl") + "\n" + readText("shaders/rut.wgsl") + "\n";
        code += readText(f == "sky" ? "sky.wgsl" : "shaders/" + f + ".wgsl") + "\n";
    }
    ShaderSourceWGSL w{};
    w.code = code.c_str();
    ShaderModuleDescriptor d{};
    d.nextInChain = &w;
    return device.CreateShaderModule(&d);
}

// The tiles round an eye that are new or have changed since they were last sent. Each brings its own coarser copies.
void Wild::Impl::sendPrints(Imprint& prints, int layer, const glm::dvec3& eye) {
    constexpr int T = Imprint::tile, N = Imprint::tiles, D = Imprint::closeTiles;
    Imprint::Layer mixed;
    auto& view = prints.views[layer];
    static const Imprint::Tile untouched{};
    const int ci = int(floor(eye.x / Imprint::reach)), cj = int(floor(eye.z / Imprint::reach)), half = N / 2 - 1;
    array<Imprint::Texel, T * T> work[2];
    for (int j = cj - half; j <= cj + half; ++j)
        for (int i = ci - half; i <= ci + half; ++i) {
            const int a = ((i % N) + N) % N, b = ((j % N) + N) % N;
            auto& slot = view.slots[size_t(b) * N + a];
            const auto key = Imprint::key(i, j);
            const auto* t = prints.find(key);
            const uint32_t version = t ? t->version : 1u;
            const auto stale = [key, version](Imprint::Slot& v) {
                const bool dirty = v.version != version || (v.key != key && version != 1u);
                v = {key, version};
                return dirty;
            };
            const bool base = stale(slot);
            const int u = a % D, v = b % D;
            const bool detail = abs(i-ci) < D/2 && abs(j-cj) < D/2 &&
                                stale(view.detailSlots[size_t(v) * D + u]);
            if (!base && !detail) continue;
            const Imprint::Layer* sourceTile = t ? t : &untouched;
            if (t && t->snow) {
                t->resolve(mixed);
                sourceTile = &mixed;
            }
            if (detail) {
                TexelCopyTextureInfo dst{};
                dst.texture = treadMap;
                dst.origin = {uint32_t(u * T), uint32_t(v * T), uint32_t(layer)};
                TexelCopyBufferLayout layout{};
                layout.bytesPerRow = T * 4, layout.rowsPerImage = T;
                Extent3D extent{T, T, 1};
                static_assert(sizeof(Imprint::Tread) == 4);
                queue.WriteTexture(&dst, sourceTile->tread.data(), sizeof(sourceTile->tread), &layout, &extent);
            }
            if (!base) continue;
            const auto* data = sourceTile->t.data();
            for (int level = 0, size = T; level < Imprint::levels; ++level, size /= 2) {
                TexelCopyTextureInfo dst{};
                dst.texture = printMap;
                dst.mipLevel = level;
                dst.origin = {uint32_t(a * size), uint32_t(b * size), uint32_t(layer)};
                TexelCopyBufferLayout l{};
                l.bytesPerRow = size * 4, l.rowsPerImage = size;
                Extent3D e{uint32_t(size), uint32_t(size), 1};
                queue.WriteTexture(&dst, data, size_t(size) * size * 4, &l, &e);
                if (level + 1 == Imprint::levels) break;
                auto& next = work[level % 2];
                const int h = size / 2;
                for (int y = 0; y < h; ++y)
                    for (int x = 0; x < h; ++x) {
                        const auto &p = data[(2 * y) * size + 2 * x], &q = data[(2 * y) * size + 2 * x + 1], &r = data[(2 * y + 1) * size + 2 * x], &s = data[(2 * y + 1) * size + 2 * x + 1];
                        next[size_t(y) * h + x] = {uint8_t((p.height + q.height + r.height + s.height + 2) / 4), uint8_t((p.stir + q.stir + r.stir + s.stir + 2) / 4), uint8_t((p.press + q.press + r.press + s.press + 2) / 4), p.way};
                    }
                data = next.data();
            }
        }
}
void Wild::Impl::layouts() {
    const auto V = ShaderStage::Vertex, F = ShaderStage::Fragment, C = ShaderStage::Compute;
    auto make = [&](bool shadows) {
        vector<BindGroupLayoutEntry> e;
        auto add = [&](uint32_t binding, ShaderStage stage) -> BindGroupLayoutEntry& {
            auto& x = e.emplace_back();
            x.binding = binding;
            x.visibility = stage;
            return x;
        };
        auto tex = [&](uint32_t binding, ShaderStage stage, TextureSampleType type, TextureViewDimension dim = TextureViewDimension::e2D) {
            auto& x = add(binding, stage);
            x.texture.sampleType = type;
            x.texture.viewDimension = dim;
        };
        auto& u = add(0, V | F | C);
        u.buffer.type = BufferBindingType::Uniform;
        u.buffer.hasDynamicOffset = true;
        u.buffer.minBindingSize = sizeof(FrameData);
        add(1, F | V | C).sampler.type = SamplerBindingType::Filtering;
        add(2, F | V | C).sampler.type = SamplerBindingType::Filtering;
        tex(8, V | F | C, TextureSampleType::Uint);
        tex(9, V | F | C, TextureSampleType::UnfilterableFloat);
        tex(18, V | F, TextureSampleType::Uint);
        tex(11, F | V | C, TextureSampleType::Float);
        tex(12, F | V | C, TextureSampleType::Float);
        tex(13, F | V | C, TextureSampleType::Float);
        tex(17, F | V | C, TextureSampleType::Float);
        tex(19, F | V | C, TextureSampleType::Float);
        tex(20, V | F | C, TextureSampleType::Float);
        tex(23, V | F | C, TextureSampleType::Float);
        tex(24, V | F | C, TextureSampleType::Float, TextureViewDimension::e2DArray);
        tex(26, V | F | C, TextureSampleType::Float);
        tex(27, F | C, TextureSampleType::Float, TextureViewDimension::e2DArray);
        tex(28, F, TextureSampleType::Float, TextureViewDimension::e2DArray);
        for (int k : {21, 22, 25}) add(k, k == 25 ? F : F | V | C).buffer.type = BufferBindingType::ReadOnlyStorage;
        tex(10, F | V | C, TextureSampleType::Float);
        tex(15, F | V | C, TextureSampleType::Float, TextureViewDimension::e2DArray);
        if (shadows) {
            add(3, F | V).sampler.type = SamplerBindingType::Comparison;
            for (int k : {4, 5, 6, 7}) tex(k, F | V, TextureSampleType::Depth);
            tex(16, F, TextureSampleType::Float, TextureViewDimension::e2DArray);
        }
        // Tree selection also samples the horizon and the weather, without binding a shadow target.
        const auto sunStages = shadows ? F | V : C | V;
        tex(14, sunStages, TextureSampleType::Float, TextureViewDimension::e2DArray);
        add(31, sunStages).buffer.type = BufferBindingType::Uniform;
        BindGroupLayoutDescriptor d{};
        d.entryCount = e.size();
        d.entries = e.data();
        return device.CreateBindGroupLayout(&d);
    };
    frameLayout = make(true);
    depthLayout = make(false);
}

Texture Wild::Impl::shadowTarget(const char* stage) {
    for (auto& p : r.passes)
        if (p.stage == stage && p.depth.view) return r.depthTexture(p);
    throw runtime_error("Missing shadow map");
}

Texture Wild::Impl::dome(const Json& db) const {
    const auto& all = db.at("resources");
    for (size_t i = 0; i < all.size(); ++i) {
        const auto& t = all[i];
        if (t.is_object() && t.value("type", "") == "texture" && t.value("format", "") == "rgba16float" && t.at("size")[0] == 4096 &&
            t.at("size")[1] == 1024)
            return r.textures[i];
    }
    throw runtime_error("Missing cloud map");
}

void Wild::Impl::groups(const Json& db) {
    source = &db;
    auto make = [&](bool shadows, bool blank = false) {
        vector<BindGroupEntry> e;
        auto tex = [&](uint32_t binding, const Texture& t, bool array = false) {
            auto& x = e.emplace_back();
            x.binding = binding;
            TextureViewDescriptor v{};
            v.dimension = array ? TextureViewDimension::e2DArray : TextureViewDimension::e2D;
            x.textureView = t.CreateView(&v);
        };
        auto smp = [&](uint32_t binding, const Sampler& s) {
            auto& x = e.emplace_back();
            x.binding = binding;
            x.sampler = s;
        };
        auto& u = e.emplace_back();
        u.binding = 0;
        u.buffer = frames;
        u.size = sizeof(FrameData);
        smp(1, repeat);
        smp(2, edge);
        tex(8, textures["heights"]);
        tex(9, textures["ranges"]);
        tex(18, textures["far"]);
        tex(11, textures["eco"]);
        tex(12, textures["eco2"]);
        tex(13, textures["road"]);
        tex(17, textures["noise"]);
        tex(19, textures["sastav"]);
        tex(20, textures["dress"]);
        tex(23, textures["mire"]);
        tex(24, printMap, true);
        tex(26, waveMap);
        tex(27, textures["pastures"], true);
        tex(28, treadMap, true);
        for (const auto* b : {&roadCells, &roadLine, &holeBuffer}) {
            auto& x = e.emplace_back();
            x.binding = b == &roadCells ? 21 : b == &roadLine ? 22 : 25;
            x.buffer = *b;
            x.size = b->GetSize();
        }
        tex(10, textures["normal"]);
        tex(15, textures["ground"], true);
        if (shadows) {
            smp(3, compare);
            tex(4, blank ? blankDepth : shadowTarget("district0"));
            tex(5, blank ? blankDepth : shadowTarget("district1"));
            tex(6, blank ? blankDepth : shadowTarget("shadow"));
            tex(7, blank ? blankDepth : nearMap);
            tex(16, textures["groundNormal"], true);
        }
        tex(14, textures["horizon"], true);
        auto& s = e.emplace_back();
        s.binding = 31;
        s.buffer = r.buffers[db.at("lighting").get<int>()];
        s.size = s.buffer.GetSize();
        BindGroupDescriptor d{};
        d.layout = shadows ? frameLayout : depthLayout;
        d.entryCount = e.size();
        d.entries = e.data();
        return device.CreateBindGroup(&d);
    };
    frameGroup = make(true);
    shadowGroup = make(true, true);
    depthGroup = make(false);
}

void Wild::Impl::pipeline(RenderPipeline& target, const ShaderModule& code, const PipelineSpec& s, int samples, bool async) {
    const bool depth = s.target == WildView::District || s.target == WildView::Near;
    vector<BindGroupLayout> l{depth && s.extra.empty() && !s.scans ? depthLayout : frameLayout};
    l.insert(l.end(), s.extra.begin(), s.extra.end());
    PipelineLayoutDescriptor ld{};
    ld.bindGroupLayoutCount = l.size();
    ld.bindGroupLayouts = l.data();
    RenderPipelineDescriptor d{};
    d.layout = device.CreatePipelineLayout(&ld);
    d.vertex.module = code;
    d.vertex.entryPoint = s.vertex;
    d.vertex.bufferCount = s.buffers.size();
    d.vertex.buffers = s.buffers.data();
    d.primitive.topology = s.strip ? PrimitiveTopology::TriangleStrip : PrimitiveTopology::TriangleList;
    d.primitive.frontFace = FrontFace::CCW;
    d.primitive.cullMode = s.cull;
    DepthStencilState z{};
    z.format = depth ? TextureFormat::Depth32Float : TextureFormat::Depth24Plus;
    // Retain the water surface in depth even though shallow water
    // blends with the floor. Otherwise the later sky pass overwrites
    // water wherever the seabed falls outside the terrain hierarchy.
    z.depthWriteEnabled = !s.blend || s.waterSurface;
    z.depthCompare = s.waterDistance ? CompareFunction::Equal : inFront(z.format);
    if (s.waterDistance) z.depthWriteEnabled = false;
    if (!depth && s.bias) {
        z.depthBias = -int(s.bias);
        z.depthBiasSlopeScale = -s.bias * .35f;
    }
    if (depth) {
        z.depthBias = int(2 * (1 + s.bias));
        z.depthBiasSlopeScale = 1.6f + s.bias;
    }
    d.depthStencil = &z;
    d.multisample.count = samples;
    FragmentState f{};
    ColorTargetState t{};
    t.format = depth ? TextureFormat::RGBA8Unorm : TextureFormat::RGBA16Float;
    t.writeMask = depth ? ColorWriteMask::None : s.waterDistance ? ColorWriteMask::Alpha : ColorWriteMask::All;
    BlendState b{};
    if (s.blend) {
        b.color.srcFactor = BlendFactor::SrcAlpha;
        b.color.dstFactor = BlendFactor::OneMinusSrcAlpha;
        b.alpha.srcFactor = BlendFactor::Zero;
        b.alpha.dstFactor = BlendFactor::One;
        t.blend = &b;
    }
    f.module = code;
    f.entryPoint = s.fragment ? s.fragment : "";
    f.targetCount = 1;
    f.targets = &t;
    // Depth-only passes of the main graph still carry a colour attachment.
    static ShaderModule blank;
    if (depth && !s.fragment) {
        if (!blank) {
            ShaderSourceWGSL w{};
            w.code = "@fragment fn none() -> @location(0) vec4f {return vec4f(0.);}";
            ShaderModuleDescriptor md{};
            md.nextInChain = &w;
            blank = device.CreateShaderModule(&md);
        }
        f.module = blank;
        f.entryPoint = "none";
    }
    d.fragment = &f;
    if (async) builds.start(target, d);
    else target = device.CreateRenderPipeline(&d);
}

void Wild::Impl::init(const Json& scene, const Assets& assets) {
    r.loading(.51);
    raw("heights", TextureFormat::R16Uint, land_.w, land_.h, land_.heights, 2);
    raw("ranges", TextureFormat::RG32Float, land_.w / 64, land_.h / 64, land_.ranges, 8);
    // Single 32-bit fetch for height, diffuse horizon and drainage.
    // Compute conservative min/max envelopes once and release the mapping.
    {
        const auto ranges=openPart("skyline");
        const auto& f=ranges.db;
        constexpr int n=farCells+1, blocks=farCells/patchCells;
        if(f.at("version")!=1 || f.at("w")!=n || f.at("h")!=n || f.at("step")!=farStep ||
           f.at("x0")!=farX || f.at("z0")!=farZ || f.at("packed").at(1)!=n*n*4)
            throw runtime_error("Skyline data mismatch. Rebuild tools/karta/skyline.py");
        const auto* samples=ranges.at<uint32_t>(f.at("packed"));
        raw("far",TextureFormat::R32Uint,n,n,samples,4);
        for(int level=0;level<rangeLevels;++level){
            const int count=blocks>>level;
            auto& bounds=farBounds[level];
            bounds.reserve(count*count);
            for(int y=0;y<count;++y)for(int x=0;x<count;++x){
                glm::vec2 b(1e9f,-1e9f);
                if(level==0){
                    for(int j=0;j<=patchCells;++j){
                        const auto* row=samples+(y*patchCells+j)*n+x*patchCells;
                        for(int i=0;i<=patchCells;++i){
                            const float v=float(row[i]&65535u)*.0625f-256.f;
                            b={min(b.x,v),max(b.y,v)};
                        }
                    }
                }else for(int k=0;k<4;++k){
                    const auto v=farBounds[level-1][(2*y+(k>>1))*count*2+2*x+(k&1)];
                    b={min(b.x,v.x),max(b.y,v.y)};
                }
                bounds.push_back(b);
            }
        }
    }
    upload(land, "normal");
    {
        const vector<glm::vec4> none(1024 + 2 * 4 * Wild::mostHoles, glm::vec4(0.f));
        holeBuffer = buffer(none.size() * 16, BufferUsage::Storage, none.data());
    }
    for (auto n : {"eco", "eco2", "road", "horizon", "noise", "dress", "mire"}) upload(maps, n);
    upload(openPart("pastures"), "pastures");
    // The composed stands are optional. Without them nothing lies round anything.
    if (hasPart("sastav")) upload(openPart("sastav"), "sastav");
    else {
        const uint8_t empty[4]{};
        raw("sastav", TextureFormat::RGBA8Unorm, 1, 1, empty, 4);
    }
    {
        TextureDescriptor d{};
        d.size = {Imprint::side, Imprint::side, 2};
        d.mipLevelCount = Imprint::levels;
        d.format = TextureFormat::RGBA8Unorm;
        d.usage = TextureUsage::TextureBinding | TextureUsage::CopyDst;
        printMap = device.CreateTexture(&d);
        d.size = {Imprint::detail, Imprint::detail, 2};
        d.mipLevelCount = 1;
        treadMap = device.CreateTexture(&d);
    }
    for (auto n : {"ground", "groundNormal"}) upload(scans, n);

    for (auto [name, to] : {pair{"cells", &roadCells}, pair{"segments", &roadLine}}) *to = buffer(roads.db.at(name).at(1), BufferUsage::Storage, roads.at<char>(roads.db.at(name)));

    SamplerDescriptor s{};
    s.minFilter = s.magFilter = FilterMode::Linear;
    s.mipmapFilter = MipmapFilterMode::Linear;
    s.addressModeU = s.addressModeV = AddressMode::Repeat;
    s.maxAnisotropy = 16;
    repeat = device.CreateSampler(&s);
    s.addressModeU = s.addressModeV = AddressMode::ClampToEdge;
    s.maxAnisotropy = 1;
    edge = device.CreateSampler(&s);
    SamplerDescriptor c{};
    c.minFilter = c.magFilter = FilterMode::Linear;
    c.compare = CompareFunction::LessEqual;
    compare = device.CreateSampler(&c);

    TextureDescriptor td{};
    td.size = {4096, 4096, 1};
    td.format = TextureFormat::Depth32Float;
    td.usage = TextureUsage::RenderAttachment | TextureUsage::TextureBinding;
    nearMap = device.CreateTexture(&td);
    td.format = TextureFormat::RGBA8Unorm;
    td.usage = TextureUsage::RenderAttachment;
    nearColor = device.CreateTexture(&td);
    td.size = {1, 1, 1};
    td.format = TextureFormat::Depth32Float;
    td.usage = TextureUsage::RenderAttachment | TextureUsage::TextureBinding;
    blankDepth = device.CreateTexture(&td);

    frames = buffer(stride * WildView::Count, BufferUsage::Uniform);
    patchBuffer = buffer(sizeof(PatchData) * 8192, BufferUsage::Vertex);
    vector<uint32_t> index;
    for (int q = 0; q < 4; ++q)
        for (int y = 0; y < patchCells / 2; ++y)
            for (int x = 0; x < patchCells / 2; ++x) {
                const uint32_t a = (y + (q >> 1) * patchCells / 2) * (patchCells + 1) + x + (q & 1) * patchCells / 2;
                const uint32_t b = a + 1, c0 = a + patchCells + 1, d = c0 + 1;
                index.insert(index.end(), {a, c0, b, b, c0, d});
            }
    gridCount = uint32_t(index.size());
    grid = buffer(index.size() * 4, BufferUsage::Index, index.data());
    // Height bounds for each quadtree node.
    int bw = land_.w / patchCells, bh = land_.h / patchCells;
    auto& base = bounds.emplace_back(size_t(bw) * bh);
    for (int y = 0; y < bh; ++y)
        for (int x = 0; x < bw; ++x) {
            glm::vec2 b(1e9f, -1e9f);
            for (int oy = 0; oy < 2; ++oy)
                for (int ox = 0; ox < 2; ++ox) {
                    const float* p = land_.ranges + 2 * (min(bh - 1, y + oy) * bw + min(bw - 1, x + ox));
                    b.x = min(b.x, p[0]);
                    b.y = max(b.y, p[0] + p[1] * 65535.f);
                }
            base[size_t(y) * bw + x] = b;
        }
    while (int(bounds.size()) < levels) {
        const auto& from = bounds.back();
        vector<glm::vec2> next(size_t(bw / 2) * (bh / 2));
        for (int y = 0; y < bh / 2; ++y)
            for (int x = 0; x < bw / 2; ++x) {
                glm::vec2 b(1e9f, -1e9f);
                for (int k = 0; k < 4; ++k) {
                    auto v = from[size_t(2 * y + (k >> 1)) * bw + 2 * x + (k & 1)];
                    b.x = min(b.x, v.x);
                    b.y = max(b.y, v.y);
                }
                next[size_t(y) * (bw / 2) + x] = b;
            }
        bounds.push_back(move(next));
        bw /= 2;
        bh /= 2;
    }
    r.loading(.56);
    layouts();
    initWake();
    groups(scene);
    auto code = shader({"sky", "frame", "light", "road", "relief", "land", "landdepth"});
    static VertexAttribute attr[2];
    attr[0] = {};
    attr[0].format = VertexFormat::Float32x4;
    attr[1] = attr[0];
    attr[1].offset = 16;
    attr[1].shaderLocation = 1;
    VertexBufferLayout vb{};
    vb.arrayStride = sizeof(PatchData);
    vb.stepMode = VertexStepMode::Instance;
    vb.attributeCount = 2;
    vb.attributes = attr;
    PipelineSpec spec;
    spec.buffers = {vb};
    r.loading(.59);
    bankLayout = layoutOf({textureEntry(15, ShaderStage::Fragment)});
    spec.extra = {bankLayout};
    twin(ground, code, spec);
    spec.target = WildView::Cube0;
    pipeline(groundCube, code, spec);
    spec.extra.clear();
    spec.vertex = "vsDepth";
    spec.fragment = nullptr;
    spec.target = WildView::District;
    spec.cull = CullMode::None;
    spec.scans = true;
    pipeline(groundDepth, code, spec);
    r.loading(.64);
    loadWoods(scene, assets);
    loadBanks();
    r.loading(.67);
    initWoods();
    r.loading(.70);
    initScatter();
    r.loading(.73);
    initSpray();
    r.loading(.76);
    initFauna();
    r.loading(.79);
    initLakes(land.db, scene);
    r.loading(.83);
    initSites();
    builds.finish();
    r.check();
}

// A caster can reach the camera if some point on its ray away from the sun
// lies in the camera frustum. Each pair of planes with opposite signs gives
// a bound on that ray. Form it in double precision, then expand for the next
// frame's camera, wind and shadow filtering. The same volume clips terrain
// patches and individual crowns. Keep the actual light projection unchanged.
void Wild::Impl::shadowVolume(const glm::dvec3& sun) {
    const auto& planes = views[WildView::Main];
    auto& count = sunVolume.mode.z;
    count = 0;
    auto add = [&](glm::dvec4 p) {
        double n = length(glm::dvec3(p));
        if (!(n > .0001) || count >= std::size(sunVolume.receivers)) return;
        p /= n;
        p.w += 9.;
        sunVolume.receivers[count++] = glm::vec4(p);
    };
    for (int i = 0; i < 6; ++i) {
        const double a = dot(glm::dvec3(planes[i]), sun);
        if (!(a >= 0.)) continue;
        add(planes[i]);
        if (a < .0001) continue;
        for (int j = 0; j < 6; ++j) {
            if (i / 2 == j / 2) continue;
            const double b = dot(glm::dvec3(planes[j]), sun);
            if (b < -.0001) add(planes[j] * a - planes[i] * b);
        }
    }
}

void Wild::Impl::select(WildView::Id id, const FrameData& base, const glm::dvec4* planes, const glm::dvec3& from, double shrink, double limit) {
    copy(planes, planes + 6, views[id]);
    array<vector<pair<double, PatchData>>, 5> list;
    const double cell = land_.step;
    auto visible = [&](const glm::dvec3& lo, const glm::dvec3& hi) {
        const auto c = (lo + hi) * .5, e = (hi - lo) * .5;
        for (int k = 0; k < 6; ++k) {
            glm::dvec3 n(planes[k]);
            if (dot(n, c) + planes[k].w + dot(glm::abs(n), e) < 0.) return false;
        }
        if (id == WildView::Near) {
            for (uint32_t k = 0; k < sunVolume.mode.z; ++k) {
                const auto& p = sunVolume.receivers[k];
                glm::dvec3 n(p);
                if (dot(n, c) + p.w + dot(glm::abs(n), e) < 0.) return false;
            }
        }
        return true;
    };
    auto range = [&](const glm::dvec3& lo, const glm::dvec3& hi) {
        auto q = glm::max(glm::max(lo - from, from - hi), glm::dvec3(0.));
        return length(q);
    };
    auto data = [&](int x, int y, int level) {
        const double end = reach(level) * shrink, wide = ldexp(1., level);
        return PatchData{{float(x * patchCells * wide), float(y * patchCells * wide), float(wide), float(level)},
                         {float(end * .72), float(end * .97), 0.f, 0.f}};
    };
    // Below the survey's own grid the ground is cut finer still, for the eye and for the shadows close to it.
    const int least = (id == WildView::Main || id == WildView::Near) && base.relief.x > .5f ? finest : 0;
    function<bool(int, int, int)> walk = [&](int x, int y, int level) -> bool {
        const int coarse = max(level, 0), across = land_.w / (patchCells << coarse);
        const auto b = bounds[coarse][size_t(y >> (coarse - level)) * across + (x >> (coarse - level))];
        const double size = patchCells * cell * ldexp(1., level);
        const glm::dvec3 lo(land_.x0 + x * size, b.x, land_.z0 + y * size), hi(lo.x + size, b.y, lo.z + size);
        const double d = range(lo, hi);
        if (d > reach(level) * shrink && level < levels - 1) return false;
        if (d > limit) return true;
        if (b.y < -3. && id != WildView::Main) return true; // open sea
        if (!visible(lo, hi) || (id == WildView::Main && horizon.hides(from, lo, hi))) return true;
        if (level == least || d > reach(level - 1) * shrink) {
            list[0].push_back({d, data(x, y, level)});
            return true;
        }
        for (int q = 0; q < 4; ++q)
            if (!walk(2 * x + (q & 1), 2 * y + (q >> 1), level - 1)) {
                const glm::dvec3 l(lo.x + (q & 1) * size * .5, b.x, lo.z + (q >> 1) * size * .5);
                const glm::dvec3 r(l.x + size * .5, b.y, l.z + size * .5);
                if (visible(l, r)) list[1 + q].push_back({range(l, r), data(x, y, level)});
            }
        return true;
    };
    const int top = levels - 1;
    for (int y = 0; y < land_.h / (patchCells << top); ++y)
        for (int x = 0; x < land_.w / (patchCells << top); ++x) walk(x, y, top);
    if(limit>8000.){
        // A 64-cell patch spans 1, 2, 4 or 8 km. Finer children have
        // collapsed their odd vertices before a coarser neighbour starts.
        constexpr int blocks=farCells/patchCells;
        auto outer=[&](auto&& self,int x,int z,int level)->void {
            const int n=blocks>>level;
            const auto high=farBounds[level][z*n+x];
            const int step=1<<level;
            const double span=farStep*patchCells*step;
            const glm::dvec3 lo(farX+x*span,high.x-112.,farZ+z*span);
            const glm::dvec3 hi(lo.x+span,high.y+1.,lo.z+span);
            if(lo.x>=land_.x0 && hi.x<=land_.x0+land_.w*cell &&
               lo.z>=land_.z0 && hi.z<=land_.z0+land_.h*cell)return;
            if(high.y < -3. || !visible(lo,hi))return;
            const double d=range(lo,hi);
            if(d>limit)return;
            const double end=4600.*step*shrink;
            if(level && d<end*.5){
                for(int k=0;k<4;++k)self(self,x*2+(k&1),z*2+(k>>1),level-1);
                return;
            }
            const float fade=level==rangeLevels-1?1e9f:float(end);
            const float stride_=float(step*patchCells);
            PatchData p{{x*stride_,z*stride_,float(step),float(level)}, {fade*.71f,fade*.97f,1.f,0.f}};
            list[0].push_back({d,p});
        };
        constexpr int count=blocks>>(rangeLevels-1);
        for(int z=0;z<count;++z)for(int x=0;x<count;++x)outer(outer,x,z,rangeLevels-1);
    }
    for (int k = 0; k < 5; ++k) {
        // From near to far. The ground close by goes ahead of the trees, which hide most of the rest.
        if (id == WildView::Main) sort(list[k].begin(), list[k].end(), [](const auto& a, const auto& b) { return a.first < b.first; });
        const auto close = count_if(list[k].begin(), list[k].end(), [](const auto& a) { return a.first < 40.; });
        runs[id][k] = {uint32_t(patches.size()), uint32_t(list[k].size()), uint32_t(close)};
        for (const auto& a : list[k]) patches.push_back(a.second);
    }
}

void Wild::Impl::planesOf(const glm::dmat4& vp, glm::dvec4* out) {
    auto t = transpose(vp);
    const glm::dvec4 p[] = {t[3] + t[0], t[3] - t[0], t[3] + t[1], t[3] - t[1], t[2], t[3] - t[2]};
    for (int k = 0; k < 6; ++k) out[k] = p[k] / length(glm::dvec3(p[k]));
}

uint32_t Wild::Impl::code(int kind, double yaw, double scale, uint32_t shade) {
    const auto turn = uint32_t(int(floor(yaw / 6.283185307179586 * 256.)) & 255);
    const auto size = uint32_t(glm::clamp(int(lround((scale - .3) / 1.7 * 255.)), 0, 254));
    return uint32_t(kind) | turn << 6 | size << 14 | shade << 22;
}

void Wild::Impl::turnTo(int which) {
    if (which == viewer) return;
    viewer = which;
    const bool first = !aside.map;
    if (first) {
        TextureDescriptor d{};
        d.size = {nearMap.GetWidth(), nearMap.GetHeight(), 1};
        d.format = nearMap.GetFormat();
        d.usage = nearMap.GetUsage();
        aside.map = device.CreateTexture(&d);
    }
    swap(nearMap, aside.map);
    if (first) aside.frame = frameGroup, groups(*source);
    else swap(frameGroup, aside.frame);
    swap(fresh, aside.fresh), swap(close, aside.close), swap(lit, aside.lit), swap(horizon, aside.horizon);
}

void Wild::Impl::initLakes(const Json& survey, const Json& scene) {
    vector<glm::vec4> data;
    for (const auto& l : survey.at("lakes")) {
        data.push_back({l.at("x"), l.at("z"), l.at("a"), l.at("b")});
        data.push_back({l.at("yaw"), l.at("level"), 0.f, 0.f});
    }
    lakeCount = uint32_t(data.size() / 2);
    lakeBuffer = buffer(data.size() * 16, BufferUsage::Vertex, data.data());
    static VertexAttribute a[2];
    a[0].format = a[1].format = VertexFormat::Float32x4;
    a[1].offset = 16;
    a[1].shaderLocation = 1;
    VertexBufferLayout vb{};
    vb.arrayStride = 32;
    vb.stepMode = VertexStepMode::Instance;
    vb.attributeCount = 2;
    vb.attributes = a;
    PipelineSpec s;
    s.buffers = {vb};
    s.blend = true;
    s.cull = CullMode::None;
    s.waterSurface = true;
    initOcean();
    auto entry = textureEntry(0, ShaderStage::Fragment);
    entry.texture.viewDimension = TextureViewDimension::e2D;
    auto layout = layoutOf({entry,textureEntry(1,ShaderStage::Fragment)});
    BindGroupEntry e[2]{};
    e[0].textureView = dome(scene).CreateView();
    e[1].binding = 1;
    e[1].textureView = oceanHistory.CreateView();
    BindGroupDescriptor g{};
    g.layout = layout;
    g.entryCount = 2;
    g.entries = e;
    lakeGroup = device.CreateBindGroup(&g);
    s.extra = {layout};
    const auto water = shader({"sky", "frame", "light", "lake", "adriatic", "sea"});
    twin(lakeMain, water, s);
    // Blended RGB consumes source alpha for coverage. Resolve log distance
    // separately on just the samples that passed the surface depth test.
    auto depthOnly = s;
    depthOnly.blend = false;
    depthOnly.waterDistance = true;
    depthOnly.fragment = "fsLakeDistance";
    twin(lakeDistance, water, depthOnly);
    s.buffers.clear();
    s.vertex = "vsSea", s.fragment = "fsSea";
    twin(seaMain, water, s);
    depthOnly.buffers.clear();
    depthOnly.vertex = "vsSea";
    depthOnly.fragment = "fsSeaDistance";
    twin(seaDistance, water, depthOnly);
}

void Wild::Impl::drawLakes(RenderPassEncoder& pass) {
    const uint32_t offset = stride * WildView::Main;
    pass.SetPipeline(lakeMain);
    pass.SetBindGroup(0, frameGroup, 1, &offset);
    pass.SetBindGroup(1, lakeGroup);
    pass.SetVertexBuffer(0, lakeBuffer);
    pass.Draw(6, lakeCount);
    pass.SetPipeline(seaMain);
    pass.Draw(230 * 240 * 6);
    pass.SetPipeline(lakeDistance);
    pass.Draw(6, lakeCount);
    pass.SetPipeline(seaDistance);
    pass.Draw(230 * 240 * 6);
}

void Wild::Impl::initSites() {
    auto part = openPart("sites");
    const auto& db = part.db;
    auto stream = [&](const char* name, BufferUsage usage) { return buffer(db.at(name).at(1), usage, part.at<char>(db.at(name))); };
    // Chunks are not stored in draw order (in particular the two boat
    // levels). Keep the global base and local indices. A page includes a
    // guard of one uint16 span so a draw crossing its end remains intact.
    const auto& vertices = db.at("vertices");
    const size_t bytes = vertices.at(1).get<size_t>();
    const auto* source = part.at<char>(vertices);
    constexpr size_t pageBytes = size_t(sitePage) * 16;
    constexpr size_t guardBytes = 65535u * 16;
    for (size_t start = 0; start < bytes; start += pageBytes)
        siteVertices.push_back(buffer(min(bytes - start, pageBytes + guardBytes), BufferUsage::Vertex, source + start));
    siteIndices = stream("indices", BufferUsage::Index);
    siteFrames = stream("frames", BufferUsage::Vertex);
    fallVertices = stream("fallVertices", BufferUsage::Vertex);
    fallIndices = stream("fallIndices", BufferUsage::Index);
    mistBuffer = stream("mist", BufferUsage::Vertex);
    mistCount = db.at("mistCount");
    auto read = [](const Json& list, vector<Chunk>& to) {
        for (const auto& c : list)
            to.push_back({c.at("first"), c.at("count"), {c.at("centre")[0], c.at("centre")[1], c.at("centre")[2]}, c.at("radius"), c.value("reach", 12000.), c.value("base", 0)});
    };
    read(db.at("chunks"), sites);
    read(db.at("falls"), falls);
    const auto F = ShaderStage::Fragment;
    auto layout = layoutOf({textureEntry(0, F), textureEntry(1, F)});
    BindGroupEntry e[2]{};
    e[0].textureView = upload(part, "build").CreateView();
    e[1].binding = 1;
    e[1].textureView = upload(part, "buildNormal").CreateView();
    BindGroupDescriptor g{};
    g.layout = layout;
    g.entryCount = 2;
    g.entries = e;
    siteGroup = device.CreateBindGroup(&g);
    static VertexAttribute a[4], w[3], m[1];
    a[0].format = VertexFormat::Snorm16x4; // place and the first half of the texture's place
    a[1].format = VertexFormat::Snorm16x2, a[1].offset = 8, a[1].shaderLocation = 1;
    a[2].format = VertexFormat::Snorm8x4, a[2].offset = 8, a[2].shaderLocation = 2; // the last two bytes of these four hold the normal
    a[3].format = VertexFormat::Unorm8x4, a[3].offset = 12, a[3].shaderLocation = 3;
    static VertexAttribute frame_[2];
    frame_[0].format = frame_[1].format = VertexFormat::Float32x4;
    frame_[0].shaderLocation = 4, frame_[1].offset = 16, frame_[1].shaderLocation = 5;
    w[0].format = w[1].format = VertexFormat::Float32x3;
    w[1].offset = 12, w[1].shaderLocation = 1;
    w[2].format = VertexFormat::Float32x2, w[2].offset = 24, w[2].shaderLocation = 2;
    m[0].format = VertexFormat::Float32x4;
    VertexBufferLayout vb{}, wb{}, mb{};
    vb.arrayStride = 16, vb.attributeCount = 4, vb.attributes = a;
    VertexBufferLayout fb{};
    fb.arrayStride = 32, fb.attributeCount = 2, fb.attributes = frame_, fb.stepMode = VertexStepMode::Instance;
    wb.arrayStride = 32, wb.attributeCount = 3, wb.attributes = w;
    mb.arrayStride = 16, mb.attributeCount = 1, mb.attributes = m, mb.stepMode = VertexStepMode::Instance;
    PipelineSpec s;
    s.buffers = {vb, fb};
    s.extra = {layout};
    s.cull = CullMode::None;
    s.vertex = "vsSite";
    s.fragment = "fsSite";
    auto code = shader({"sky", "frame", "light", "road", "relief", "land", "fronts", "ironwork", "adriatic", "mooring", "sites"});
    twin(siteMain, code, s);
    s.target = WildView::Cube0;
    pipeline(siteCube, code, s);
    PipelineSpec z;
    // The shadow pass cuts the same gaps between balusters as the colour pass.
    static VertexAttribute shadowAttributes[] = {a[0], a[1], a[3]};
    VertexBufferLayout db1 = vb;
    db1.attributeCount = 3;
    db1.attributes = shadowAttributes;
    z.buffers = {db1, fb};
    z.vertex = "vsDepth";
    z.fragment = "fsSolid";
    z.cull = CullMode::None;
    z.target = WildView::District;
    auto depthCode = shader({"sky", "frame", "ironwork", "adriatic", "mooring", "sitedepth"});
    pipeline(siteDepth, depthCode, z);
    z.target = WildView::Near;
    pipeline(siteNear, depthCode, z);
    initChips(layout);
    PipelineSpec f;
    f.buffers = {wb};
    f.blend = true;
    f.cull = CullMode::None;
    f.vertex = "vsFall";
    f.fragment = "fsFall";
    auto water = shader({"sky", "frame", "light", "fall"});
    twin(fallMain, water, f);
    f.buffers = {mb};
    f.vertex = "vsMist";
    f.fragment = "fsMist";
    twin(mistMain, water, f);
    if (GetEnvironmentVariableW(L"COAST_HOLES", nullptr, 0)) {
        ShaderSourceWGSL w{};
        w.code = "@vertex fn vs(@builtin(vertex_index) i:u32) -> @builtin(position) vec4f {return vec4f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.,.0000066,1.);}\n@fragment fn fs() -> @location(0) vec4f {return vec4f(60.,0.,60.,1.);}\n";
        ShaderModuleDescriptor d{};
        d.nextInChain = &w;
        f.buffers = {}, f.blend = false, f.vertex = "vs", f.fragment = "fs";
        twin(bare, device.CreateShaderModule(&d), f);
    }
}
void Wild::nothing(RenderPassEncoder& pass) const {
    static const bool wanted = GetEnvironmentVariableW(L"COAST_HOLES", nullptr, 0) != 0;
    if (!wanted) return;
    pass.SetPipeline(impl->bare);
    impl->bind(pass, WildView::Main);
    pass.Draw(3);
}

bool Wild::Impl::shows(const Chunk& c, WildView::Id id, double scale) const {
    const double d = length(c.centre - eye) - c.radius;
    if (d > c.reach * scale) return false;
    for (int k = 0; k < 6; ++k)
        if (dot(glm::dvec3(views[id][k]), c.centre) + views[id][k].w < -c.radius) return false;
    return true;
}

void Wild::Impl::drawSites(RenderPassEncoder& pass, WildView::Id id) {
    const bool depth = id == WildView::District || id == WildView::Near;
    const double scale = id == WildView::Main ? lens / 1400. : id >= WildView::Mirror0 ? .42 : id >= WildView::Cube0 ? .12 : 1.;
    size_t boundPage = siteVertices.size();
    bool ready = false;
    for (const auto& c : sites) {
        if (!shows(c, id, scale)) continue;
        if (!ready) {
            pass.SetPipeline(id == WildView::Main ? siteMain.get() : id >= WildView::Cube0 ? siteCube : id == WildView::Near ? siteNear : siteDepth);
            bind(pass, id);
            if (!depth) pass.SetBindGroup(1, siteGroup);
            pass.SetVertexBuffer(1, siteFrames);
            pass.SetIndexBuffer(siteIndices, IndexFormat::Uint16);
            ready = true;
        }
        const auto page = uint32_t(c.base) / sitePage;
        if (page != boundPage) {
            pass.SetVertexBuffer(0, siteVertices[page]);
            boundPage = page;
        }
        pass.DrawIndexed(c.count, 1, c.first, int32_t(uint32_t(c.base) % sitePage), uint32_t(&c - sites.data()));
    }
}

void Wild::Impl::drawFalls(RenderPassEncoder& pass) {
    bool ready = false;
    for (const auto& c : falls) {
        if (!shows(c, WildView::Main, 1.)) continue;
        if (!ready) {
            pass.SetPipeline(fallMain);
            bind(pass, WildView::Main);
            pass.SetVertexBuffer(0, fallVertices);
            pass.SetIndexBuffer(fallIndices, IndexFormat::Uint32);
            ready = true;
        }
        pass.DrawIndexed(c.count, 1, c.first);
    }
    if (!ready || !mistCount) return;
    pass.SetPipeline(mistMain);
    pass.SetVertexBuffer(0, mistBuffer);
    pass.Draw(6, mistCount);
}

void Wild::Impl::bind(RenderPassEncoder& pass, WildView::Id id) {
    const uint32_t offset = stride * id;
    const bool depth = id == WildView::District || id == WildView::Near;
    pass.SetBindGroup(0, depth ? depthGroup : frameGroup, 1, &offset);
}

void Wild::Impl::drawGround(RenderPassEncoder& pass, WildView::Id id, Reach part) {
    pass.SetPipeline(id == WildView::Main ? ground : id >= WildView::Cube0 ? groundCube : groundDepth);
    bind(pass, id);
    if (id == WildView::District || id == WildView::Near) { // it reads the scans, but not the map it is drawn into
        const uint32_t offset = stride * id;
        pass.SetBindGroup(0, shadowGroup, 1, &offset);
    }
    if (id == WildView::Main || id >= WildView::Cube0) pass.SetBindGroup(1, bankGroup);
    pass.SetVertexBuffer(0, patchBuffer);
    pass.SetIndexBuffer(grid, IndexFormat::Uint32);
    for (int k = 0; k < 5; ++k) {
        const auto& run = runs[id][k];
        const uint32_t first = part == Distant ? run.close : 0, end = part == Close ? run.close : run.count;
        if (end > first) pass.DrawIndexed(k ? gridCount / 4 : gridCount, end - first, k ? (k - 1) * gridCount / 4 : 0, 0, run.first + first);
    }
}
} // namespace coast
