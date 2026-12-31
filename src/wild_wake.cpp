#include "wild_parts.h"
namespace coast {
void Wild::Impl::initWake() {
    using W = Wake;
    const auto C = ShaderStage::Compute;
    auto u = bufferEntry(0, C, BufferBindingType::Uniform);
    u.buffer.hasDynamicOffset = true;
    u.buffer.minBindingSize = sizeof(W::Step);
    BindGroupLayoutEntry output{};
    output.binding = 2;
    output.visibility = C;
    output.storageTexture.access = StorageTextureAccess::WriteOnly;
    output.storageTexture.format = TextureFormat::RGBA16Float;
    output.storageTexture.viewDimension = TextureViewDimension::e2D;
    auto input = textureEntry(1, C);
    input.texture.viewDimension = TextureViewDimension::e2D;
    auto layout = layoutOf({u, input, output});
    impulses = buffer(sizeof(W::Step) * W::limit, BufferUsage::Uniform);
    TextureDescriptor d{};
    d.size = {W::N,W::N,1};
    d.format = TextureFormat::RGBA16Float;
    d.usage = TextureUsage::TextureBinding | TextureUsage::CopyDst;
    waveMap = device.CreateTexture(&d);
    d.usage = TextureUsage::TextureBinding | TextureUsage::StorageBinding | TextureUsage::CopySrc;
    for (int v = 0; v < 2; ++v) {
        for (auto& t : waves[v]) t = device.CreateTexture(&d);
        for (int p = 0; p < 2; ++p) {
            BindGroupEntry e[3]{};
            e[0].binding = 0, e[0].buffer = impulses, e[0].size = sizeof(W::Step);
            e[1].binding = 1, e[1].textureView = waves[v][p].CreateView();
            e[2].binding = 2, e[2].textureView = waves[v][1-p].CreateView();
            BindGroupDescriptor g{};
            g.layout = layout, g.entryCount = 3, g.entries = e;
            waveGroup[v][p] = device.CreateBindGroup(&g);
        }
    }
    propagate = compute(shader({"sky","frame","wake"}),layout);
    const auto sheetLayout = layoutOf({bufferEntry(0, ShaderStage::Vertex, BufferBindingType::ReadOnlyStorage)});
    slices = buffer(sizeof(W::Slice) * W::life * W::sources, BufferUsage::Storage);
    sheetGroup = groupOf(sheetLayout,{slices});
    PipelineSpec spec;
    spec.extra = {sheetLayout};
    spec.cull = CullMode::None;
    spec.blend = true;
    twin(sheetMain, shader({"sky","frame","light","sheets"}), spec);
}
const Wake& Wild::stir(const Frame& f, const Road& road, int viewer) {
    auto& w = impl->wakes[viewer];
    w.advance(f,road);
    return w;
}
void Wild::Impl::evolve(CommandEncoder& enc, int v) {
    const auto& w = wakes[v];
    sheetCount = uint32_t(w.sheets.size());
    if (sheetCount) queue.WriteBuffer(slices,0,w.sheets.data(),w.sheets.size()*sizeof(Wake::Slice));
    if (!w.valid) return;
    if (!w.steps.empty()) {
        queue.WriteBuffer(impulses,0,w.steps.data(),w.steps.size()*sizeof(Wake::Step));
        auto pass = enc.BeginComputePass();
        pass.SetPipeline(propagate);
        const uint32_t viewOffset = stride * WildView::Main;
        pass.SetBindGroup(0, depthGroup, 1, &viewOffset);
        for (uint32_t i=0; i<w.steps.size(); ++i) {
            const uint32_t offset = uint32_t(sizeof(Wake::Step)) * i;
            pass.SetBindGroup(1,waveGroup[v][parity[v]],1,&offset);
            pass.DispatchWorkgroups(Wake::N/8,Wake::N/8);
            parity[v] ^= 1;
        }
        pass.End();
    }
    // A separate sampled image keeps the terrain bindings stable, even when
    // the two players take different numbers of simulation steps.
    TexelCopyTextureInfo from{}, to{};
    from.texture = waves[v][parity[v]], to.texture = waveMap;
    const Extent3D size{Wake::N,Wake::N,1};
    enc.CopyTextureToTexture(&from,&to,&size);
}
void Wild::Impl::drawWake(RenderPassEncoder& pass) {
    if (!sheetCount) return;
    pass.SetPipeline(sheetMain);
    bind(pass,WildView::Main);
    pass.SetBindGroup(1,sheetGroup);
    // 28 segments of membrane, 32 drops and 4 parcels of mist.
    pass.Draw(6 * (28 + 36),sheetCount);
}
} // namespace coast
