// The animals on the graphics card. Their bodies come from fauna_flesh.cpp.
#include "wild_parts.h"
#include "fauna.h"
#include "fauna_flesh.h"
namespace coast {
using namespace wildparts;
using glm::vec4;
void Wild::Impl::initFauna() {
    const auto V = ShaderStage::Vertex;
    vector<flesh::Corner> all;
    vector<uint32_t> order;
    vector<vec4> joints;
    array<array<flesh::Body, 3>, Fauna::Count> bodies;
    {
        vector<jthread> hands;
        for (int k = 0; k < Fauna::Count; ++k) hands.emplace_back([&bodies, k] { for (int level = 0; level < 3; ++level) bodies[k][level] = flesh::body(k, level); });
    }
    for (int k = 0; k < Fauna::Count; ++k)
        for (int level = 0; level < 3; ++level) {
            const auto& b = bodies[k][level];
            faunaFirst[k][level] = uint32_t(order.size()), faunaSize[k][level] = uint32_t(b.order.size()), faunaBase[k][level] = int(all.size());
            all.insert(all.end(), b.corners.begin(), b.corners.end()), order.insert(order.end(), b.order.begin(), b.order.end());
            if (!level) joints.insert(joints.end(), b.joint, b.joint + flesh::Bones);
        }
    faunaCorners = buffer(all.size() * sizeof(flesh::Corner), BufferUsage::Vertex, all.data());
    faunaOrder = buffer(order.size() * 4, BufferUsage::Index, order.data());
    faunaJoints = buffer(joints.size() * sizeof(vec4), BufferUsage::Storage, joints.data());
    faunaRows = buffer(640 * sizeof(Fauna::Row), BufferUsage::Storage);
    const auto R = BufferBindingType::ReadOnlyStorage;
    auto layout = layoutOf({bufferEntry(0, V | ShaderStage::Fragment, R), bufferEntry(1, V | ShaderStage::Fragment, R)});
    faunaGroup = groupOf(layout, {faunaRows, faunaJoints});
    static VertexAttribute a[2];
    a[0].format = a[1].format = VertexFormat::Float32x4, a[1].offset = 16, a[1].shaderLocation = 1;
    VertexBufferLayout vb{};
    vb.arrayStride = 32, vb.attributeCount = 2, vb.attributes = a;
    const auto code = shader({"sky", "frame", "light", "road", "relief", "land", "fauna"});
    PipelineSpec s;
    s.extra = {layout}, s.buffers = {vb}, s.cull = CullMode::None, s.vertex = "vsBeast", s.fragment = "fsBeast";
    twin(faunaMain, code, s);
    s.target = WildView::Near, s.fragment = nullptr, s.vertex = "vsBeastDepth";
    pipeline(faunaNear, code, s);
    s.target = WildView::Main;
    s.buffers = {}, s.blend = true, s.vertex = "vsBlot", s.fragment = "fsBlot";
    twin(faunaBlot, code, s);
}
void Wild::beasts(const vector<Fauna::Row>& rows, const glm::dvec3& eye) {
    auto& m = *impl;
    m.faunaRuns.clear(), m.faunaGround = 0;
    // One run for every species at every fineness; those that stand on the ground come first, they have a shadow.
    vector<pair<int, const Fauna::Row*>> order;
    for (const auto& r_ : rows) {
        const int kind = int(r_.form.y);
        const double size = kind == Fauna::Swallow ? .3 : kind == Fauna::Hen || kind == Fauna::Cat ? .4 : kind == Fauna::Vulture ? 2.4 : kind >= Fauna::birds ? 1. : 1.4, px = size * m.lens / max(1., length(glm::dvec3(r_.at) - eye));
        order.push_back({kind * 3 + (px > 150. ? 0 : px > 42. ? 1 : 2), &r_});
    }
    stable_sort(order.begin(), order.end(), [](auto& a, auto& b) { return a.first < b.first; });
    vector<Fauna::Row> packed;
    for (const auto& [key, row] : order) {
        if (packed.size() >= 640) break;
        if (m.faunaRuns.empty() || m.faunaRuns.back()[0] != uint32_t(key)) m.faunaRuns.push_back({uint32_t(key), uint32_t(packed.size()), 0u});
        ++m.faunaRuns.back()[2], packed.push_back(*row), m.faunaGround += key / 3 < Fauna::birds;
    }
    if (!packed.empty()) r.queue.WriteBuffer(m.faunaRows, 0, packed.data(), packed.size() * sizeof(Fauna::Row));
}
void Wild::Impl::drawFauna(RenderPassEncoder& pass, WildView::Id id) {
    if (faunaRuns.empty() || (id != WildView::Main && id != WildView::Near)) return;
    pass.SetPipeline(id == WildView::Main ? faunaMain.get() : faunaNear);
    if (id == WildView::Main) bind(pass, id);
    else {
        const uint32_t offset = stride * id;
        pass.SetBindGroup(0, shadowGroup, 1, &offset);
    }
    pass.SetBindGroup(1, faunaGroup);
    pass.SetVertexBuffer(0, faunaCorners);
    pass.SetIndexBuffer(faunaOrder, IndexFormat::Uint32);
    for (const auto& q : faunaRuns) {
        // In the shadow the middle body is fine enough.
        const uint32_t kind = q[0] / 3, level = id == WildView::Main ? q[0] % 3 : max(1u, q[0] % 3);
        pass.DrawIndexed(faunaSize[kind][level], q[2], faunaFirst[kind][level], faunaBase[kind][level], q[1]);
    }
}
void Wild::Impl::drawBlots(RenderPassEncoder& pass) const {
    if (!faunaGround) return;
    pass.SetPipeline(faunaBlot);
    const uint32_t offset = stride * WildView::Main;
    pass.SetBindGroup(0, frameGroup, 1, &offset);
    pass.SetBindGroup(1, faunaGroup);
    pass.Draw(6, uint32_t(faunaGround));
}
} // namespace coast
