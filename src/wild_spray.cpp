// The pieces and the dust of spray.h on the graphics card.
#include "wild_parts.h"
#include "spray.h"
namespace coast {
using namespace wildparts;
void Wild::Impl::initSpray() {
    static_assert(mostBits == Spray::most && mostDust == Spray::mostClouds);
    const auto V = ShaderStage::Vertex, F = ShaderStage::Fragment;
    const auto R = BufferBindingType::ReadOnlyStorage;
    bitBuffer = buffer(size_t(mostBits + mostDust) * sizeof(Spray::Bit), BufferUsage::Storage);
    TextureDescriptor td{};
    td.size = {64, 64, 1};
    td.format = TextureFormat::RGBA16Float;
    td.usage = TextureUsage::RenderAttachment | TextureUsage::TextureBinding;
    swatches = device.CreateTexture(&td);
    bitPaintLayout = layoutOf({bufferEntry(0, F, R)});
    bitPaintGroup = groupOf(bitPaintLayout, {bitBuffer});
    BindGroupLayoutEntry e[2] = {bufferEntry(0, V, R), {}};
    e[1].binding = 1, e[1].visibility = V;
    e[1].texture.sampleType = TextureSampleType::UnfilterableFloat, e[1].texture.viewDimension = TextureViewDimension::e2D;
    BindGroupLayoutDescriptor ld{};
    ld.entryCount = 2, ld.entries = e;
    bitLayout = device.CreateBindGroupLayout(&ld);
    BindGroupEntry g[2]{};
    g[0].binding = 0, g[0].buffer = bitBuffer, g[0].size = bitBuffer.GetSize();
    g[1].binding = 1, g[1].textureView = swatches.CreateView();
    BindGroupDescriptor gd{};
    gd.layout = bitLayout, gd.entryCount = 2, gd.entries = g;
    bitGroup = device.CreateBindGroup(&gd);
    // ---- the colours: one point of a small picture for each
    const auto paint = shader({"sky", "frame", "light", "road", "relief", "land", "spray"});
    {
        BindGroupLayout l[] = {frameLayout, bitPaintLayout};
        PipelineLayoutDescriptor pd{};
        pd.bindGroupLayoutCount = 2, pd.bindGroupLayouts = l;
        RenderPipelineDescriptor d{};
        d.layout = device.CreatePipelineLayout(&pd);
        d.vertex.module = paint, d.vertex.entryPoint = "vsSwatch";
        ColorTargetState t{};
        t.format = td.format;
        FragmentState f{};
        f.module = paint, f.entryPoint = "fsSwatch", f.targetCount = 1, f.targets = &t;
        d.fragment = &f;
        swatchPipe = device.CreateRenderPipeline(&d);
    }
    const auto code = shader({"sky", "frame", "light", "road", "relief", "land", "spray", "sprayed"});
    PipelineSpec s;
    s.extra = {bitLayout}, s.cull = CullMode::None, s.vertex = "vsBit", s.fragment = "fsBit";
    twin(bitMain, code, s);
    s.blend = true, s.vertex = "vsDust", s.fragment = "fsDust";
    twin(dustMain, code, s);
}
void Wild::sprayed(const void* bits, int count, const void* clouds, int cloudCount) {
    auto& m = *impl;
    m.bitCount = min(count, Impl::mostBits), m.dustCount = min(cloudCount, Impl::mostDust);
    if (m.bitCount) r.queue.WriteBuffer(m.bitBuffer, 0, bits, size_t(m.bitCount) * sizeof(Spray::Bit));
    if (m.dustCount) r.queue.WriteBuffer(m.bitBuffer, size_t(Impl::mostBits) * sizeof(Spray::Bit), clouds, size_t(m.dustCount) * sizeof(Spray::Bit));
}
void Wild::Impl::paintSwatches(CommandEncoder& enc) {
    if (!bitCount && !dustCount) return;
    RenderPassColorAttachment c{};
    c.view = swatches.CreateView();
    c.loadOp = LoadOp::Clear, c.storeOp = StoreOp::Store;
    RenderPassDescriptor d{};
    d.colorAttachmentCount = 1, d.colorAttachments = &c;
    auto pass = enc.BeginRenderPass(&d);
    const uint32_t offset = stride * WildView::Main;
    pass.SetPipeline(swatchPipe);
    pass.SetBindGroup(0, shadowGroup, 1, &offset);
    pass.SetBindGroup(1, bitPaintGroup);
    // Only the rows that hold something.
    const auto rows = [&](int first, int count) {
        if (!count) return;
        const uint32_t from = uint32_t(first) / 64u, to = uint32_t(first + count + 63) / 64u;
        pass.SetScissorRect(0, from, 64, to - from);
        pass.Draw(3);
    };
    rows(0, bitCount), rows(mostBits, dustCount);
    pass.End();
}
void Wild::Impl::drawBits(RenderPassEncoder& pass) {
    if (!bitCount) return;
    pass.SetPipeline(bitMain);
    bind(pass, WildView::Main);
    pass.SetBindGroup(1, bitGroup);
    pass.Draw(60, uint32_t(bitCount));
}
void Wild::dust(RenderPassEncoder& pass) const {
    auto& m = *impl;
    m.drawBlots(pass);
    m.drawWake(pass);
    if (!m.dustCount) return;
    pass.SetPipeline(m.dustMain);
    m.bind(pass, WildView::Main);
    pass.SetBindGroup(1, m.bitGroup);
    pass.Draw(6, uint32_t(m.dustCount), 0, uint32_t(Impl::mostBits));
}
} // namespace coast
