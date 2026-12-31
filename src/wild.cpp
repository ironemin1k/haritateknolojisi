// The mountains as the rest of the game sees them.
#include "wild_parts.h"
#include "paving.h"
namespace coast {

Wild::Wild(Renderer& renderer, const Assets& assets, const WildSurvey& survey) : r(renderer) {
    const auto& ground = survey.ground;
    impl = make_unique<Impl>(renderer, survey);
    impl->init(assets.db, assets);
    cerr << "Mountains ready, " << ground.w << "x" << ground.h << " survey" << endl;
}
Wild::~Wild() = default;
BindGroupLayout Wild::frame() const { return impl->frameLayout; }
ShaderModule Wild::code(initializer_list<string> files) const { return impl->shader(files); }
void Wild::bindFrame(RenderPassEncoder& pass, WildView::Id id, bool shadows) const {
    const uint32_t offset = stride * id;
    pass.SetBindGroup(0, shadows ? impl->shadowGroup : impl->frameGroup, 1, &offset);
}

void Wild::prepare(CommandEncoder& enc, const FrameInput& in, bool districtChanged, const glm::dmat4& district) {
    auto& m = *impl;
    m.turnTo(in.viewer);
    m.patches.clear();
    const glm::dvec3 watch = in.eye + lag; // where the detail is measured from
    m.eye = watch;
    FrameData base{};
    base.eye = glm::vec4(in.eye, float(in.time));
    // A small sorted neighbourhood for the water contact shadow. No
    // draw call per hull, and no cost for a cliff or inland camera.
    double range[10];
    for (double& v : range) v=152.;
    if (in.eye.y<152.) for (const auto& b : m.survey_.moorings) {
        const double dist=length(b.at-in.eye);
        if (dist>=range[9]) continue;
        int k=9;
        while (k && dist<range[k-1]) {
            range[k]=range[k-1];
            base.boats[k]=base.boats[k-1];
            --k;
        }
        range[k]=dist;
        base.boats[k]=glm::vec4(b.at.x,b.at.z,b.sail ? b.halfLength : -b.halfLength,b.yaw);
    }
    base.town = in.town;
    base.coast = in.coast;
    base.car = in.car;
    base.floorpan = in.floorpan;
    base.axles = in.axles;
    base.centre = glm::vec4(in.centre, float(in.wind));
    base.opts = glm::vec4(0.f, float(r.fineness() / (in.fov * .01745329)), 0.f, 0.f);
    base.grain = glm::vec4(float(in.finer), float(exp2(in.finer)), Renderer::samples == 1 ? 5.588238f * in.phase : 0.f, float(Renderer::samples));
    m.prepareBanks(base, in.eye);
    base.season = in.season;
    base.climate = in.climate;
    if (in.prints) {
        auto& prints = *in.prints;
        if (!prints.land) {
            for (const auto& p : m.survey_.pits) prints.pits.push_back({p.x, p.z, p.a, p.b, p.yaw, p.level, p.seed});
            prints.land = &m.survey_, prints.mire = [](const void* s, double x, double z) {
                return exposedMire(*static_cast<const WildSurvey*>(s),x,z);
            };
        }
        prints.visit(in.eye.x, in.eye.z);
        m.sendPrints(*in.prints, in.viewer ? 1 : 0, watch);
        base.relief.y = 1.f, base.relief.z = in.viewer ? 1.f : 0.f;
    }
    base.relief.w = float(WildSurvey::brim);
    base.waterGrid = m.wakes[in.viewer].area;
    auto fill = [&](WildView::Id id, const glm::dmat4& vp, double shrink, double limit) {
        auto& f = m.view[id];
        f = base;
        f.vp = glm::mat4(vp);
        glm::dvec4 planes[6];
        Impl::planesOf(vp, planes);
        for (int k = 0; k < 6; ++k) f.planes[k] = glm::vec4(planes[k]);
        f.relief.x = id == WildView::District ? 0.f : 1.f; // the lasting shadow maps do not follow the eye
        m.select(id, f, planes, watch, shrink, limit);
        r.queue.WriteBuffer(m.frames, stride * id, &f, sizeof(f));
    };
    const auto forward = -glm::dvec3(glm::inverse(in.view)[2]);
    const glm::dvec3 flat = normalize(glm::dvec3(forward.x, 0., forward.z) + glm::dvec3(1e-6, 0., 0.));
    const double wide = 92.;
    glm::dvec3 centre = in.eye + flat * 62.;
    const auto side = normalize(cross(glm::dvec3(0., 1., 0.), in.sun)), up = cross(in.sun, side);
    const double texel = 2. * wide / 4096.;
    // Stand on whole texels so the shadows never crawl.
    const double a = round(dot(centre, side) / texel) * texel, b = round(dot(centre, up) / texel) * texel;
    const double c = dot(centre, in.sun);
    const glm::dvec3 at = side * a + up * b + in.sun * c;
    const auto look = glm::lookAt(at + in.sun * 420., at, glm::dvec3(0., 1., 0.));
    const auto close = glm::orthoRH_ZO(-wide, wide, -wide, wide, 1., 840.) * look;
    // The leaves sway slowly: every second frame keeps the close shadows of the one before.
    // With two views they take turns.
    if (in.cut && in.viewer) m.stagger = 2;
    m.fresh = in.cut || !m.fresh || length(in.eye - m.lit) > 6. || (in.viewer && m.stagger-- > 0);
    if (m.fresh) m.close = close, m.lit = in.eye;
    base.close = glm::mat4(m.close);
    base.lodEye = glm::vec4(watch, 0.f);
    const double ppr = r.fineness() / (in.fov * .01745329), sight = min(ppr, 1750. * 60. / max(20., in.fov));
    base.opts.w = float(in.snow);
    m.lens = sight;
    m.horizon.look(m.survey_, in.eye, in.buried);
    m.horizon.pierce(in.eye, in.mouth);
    // A half-height view shows less vertical detail. Keep the near road and
    // its markings intact, but submit fewer distant terrain patches per view.
    fill(WildView::Main, in.proj * in.view, r.halves ? .83 : 1., 1e6);
    m.evolve(enc, in.viewer);
    if(!in.viewer)m.evolveOcean(enc,in.time);
    base.dir = glm::vec4(in.sun, 1.f);
    if (m.fresh) {
        m.shadowVolume(in.sun);
        fill(WildView::Near, m.close, r.halves ? .78 : 1., 400.);
    }
    if (districtChanged) fill(WildView::District, district, 1., 2600.);
    glm::dvec4 planes[6];
    for (auto& w : m.viewWoods) w.active = false;
    Impl::planesOf(in.proj * in.view, planes);
    m.selectWoods(WildView::Main, planes, watch, 1e6, r.halves ? sight * .86 : sight);
    if (m.fresh) {
        Impl::planesOf(m.close, planes);
        m.selectWoods(WildView::Near, planes, watch, 600., r.halves ? sight * .8 : sight);
    }
    if (districtChanged) {
        Impl::planesOf(district, planes);
        m.selectWoods(WildView::District, planes, in.eye, 3000., sight);
    }
    patches = int(m.patches.size());
}
void Wild::reflection(WildView::Id id, const glm::dmat4& vp, const glm::dvec3& centre) {
    auto& m = *impl;
    const bool glass = id >= WildView::Mirror0;
    auto& f = m.view[id];
    f = m.view[WildView::Main];
    f.vp = glm::mat4(vp);
    f.eye = glm::vec4(centre, f.eye.w);
    f.opts.z = 1.f;
    // Reflection targets are single-sample even with MSAA on the road.
    // Fix the coverage pattern in the atlas between frames.
    f.grain = {0.f, 1.f, 0.f, 1.f};
    f.relief.x = 0.f;
    glm::dvec4 planes[6];
    Impl::planesOf(vp, planes);
    // CPU stand selection and GPU tree selection must use the SAME face.
    // The copy above still holds the six planes of the forward camera.
    for (int k = 0; k < 6; ++k) f.planes[k] = glm::vec4(planes[k]);
    m.select(id, f, planes, centre, glass ? .39 : .22, 1e6);
    f.lodEye = f.eye;
    f.dir = glm::vec4(0.f);
    m.selectWoods(id, planes, centre, 1800., glass ? 460. : 140.);
    r.queue.WriteBuffer(m.frames, stride * id, &f, sizeof(f));
}
void Wild::flush(CommandEncoder& enc) {
    auto& m = *impl;
    // The mirror selections follow the main and cube runs. Never truncate
    // their vertices after the corresponding draw offsets have been recorded.
    const size_t bytes = m.patches.size() * sizeof(PatchData);
    if (bytes > m.patchBuffer.GetSize()) m.patchBuffer = m.buffer(bytes * 2, BufferUsage::Vertex);
    if (!m.patches.empty()) r.queue.WriteBuffer(m.patchBuffer, 0, m.patches.data(), m.patches.size() * sizeof(PatchData));
    for (int id = 0; id < WildView::Count; ++id) m.cullWoods(enc, WildView::Id(id));
    m.strew(enc, m.lens, r.halves);
    m.paintSwatches(enc);
    if (!m.fresh) return;
    RenderPassColorAttachment c{};
    c.view = m.nearColor.CreateView();
    c.loadOp = LoadOp::Clear;
    c.storeOp = StoreOp::Discard;
    RenderPassDepthStencilAttachment z{};
    z.view = m.nearMap.CreateView();
    z.depthLoadOp = LoadOp::Clear;
    z.depthStoreOp = StoreOp::Store;
    z.depthClearValue = 1.f;
    RenderPassDescriptor d{};
    d.colorAttachmentCount = 1;
    d.colorAttachments = &c;
    d.depthStencilAttachment = &z;
    auto pass = enc.BeginRenderPass(&d);
    draw(pass, WildView::Near);
    pass.End();
}
bool Wild::pose(int buffer, int instance, const float* original, const float* now, glm::vec4 wound) {
    auto& m = *impl;
    uint32_t id = 0;
    if (buffer == WildSurvey::buffer) id = m.planted[instance / WildSurvey::block][instance % WildSurvey::block];
    else {
        auto it = m.origin.find(int64_t(buffer) << 32 | uint32_t(instance));
        if (it == m.origin.end()) return m.old.contains(buffer);
        id = it->second;
    }
    auto held = m.posed.find(id);
    if (!now || (wound.x==0.f && !memcmp(original, now, 64))) {
        if (held == m.posed.end()) return true;
        m.stumps.erase(held->second);
        m.freePoses.push_back(held->second);
        m.posed.erase(held);
        r.queue.WriteBuffer(m.plantBuffer, size_t(id) * sizeof(Plant), &m.plants[id], sizeof(Plant));
        return true;
    }
    if (held == m.posed.end()) {
        if (m.freePoses.empty()) return true;
        held = m.posed.emplace(id, m.freePoses.back()).first;
        m.freePoses.pop_back();
    }
    const auto& p = m.plants[id];
    Posed q;
    q.m = glm::mat4(glm::dmat4(glm::make_mat4(now)) * inverse(glm::dmat4(glm::make_mat4(original))));
    q.plant = glm::vec4(p.p, 0.f);
    q.w = glm::uvec4(p.w, 0, 0, 0);
    // Flexible shrubs reuse the same four lanes as cut trunks. Do not
    // lose precision in the two coordinates of the contact patch.
    if (wound.x<0.f) {
        q.plant.w=wound.x;
        q.w.y=glm::floatBitsToUint(wound.y);
        q.w.z=glm::floatBitsToUint(wound.z);
        q.w.w=glm::floatBitsToUint(wound.w);
    }
    // For wounded stems pack the bark layer
    // into the low bits of the cut height (precision better than 0.04 mm).
    if (wound.x>0.f) {
        q.plant.w=wound.x;
        q.w.y=glm::floatBitsToUint(wound.y);
        q.w.z=(glm::floatBitsToUint(wound.z)&0xffffff00u) | uint32_t(m.barkLayer[p.w&63u]);
        q.w.w=glm::floatBitsToUint(wound.w);
    }
    if(wound.x>=1.f)m.stumps[held->second]=p.p;
    else m.stumps.erase(held->second);
    r.queue.WriteBuffer(m.poseBuffer, held->second * sizeof(Posed), &q, sizeof q);
    Plant mark{{float(held->second), 0.f, 0.f}, p.w | 255u << 14};
    r.queue.WriteBuffer(m.plantBuffer, size_t(id) * sizeof(Plant), &mark, sizeof mark);
    return true;
}

bool Wild::hides(const glm::dvec3& low, const glm::dvec3& high) const { return impl->horizon.hides(impl->eye, low, high); }
void Wild::loose(const vector<Stone>& stones) {
    auto& m = *impl;
    m.looseCount = uint32_t(min(stones.size(), size_t(mostStones)));
    if (!m.looseCount) return;
    array<Posed, mostStones> all;
    for (uint32_t k = 0; k < m.looseCount; ++k) {
        const auto& s = stones[k];
        const int kind = m.looseKinds[s.model % 3];
        const auto& model = m.kinds[kind];
        // The packed size drives culling and detail; the matrix carries what its eight bits cannot.
        const double wanted = s.radius * 1.12 / (model.centre.w * model.tint.w);
        const uint32_t w = Impl::code(kind, 0., wanted, uint32_t(k * 37 + 11) & 1023u);
        const double size = (double(w >> 14 & 255) / 255. * 1.7 + .3) * model.tint.w, rest = wanted * model.tint.w / size;
        all[k].m = glm::mat4(glm::translate(glm::dmat4(1.), s.pos) * glm::mat4_cast(s.turn) * glm::scale(glm::dmat4(1.), glm::dvec3(rest)) *
                             glm::translate(glm::dmat4(1.), -glm::dvec3(model.centre) * size));
        all[k].plant = glm::vec4(0.f);
        all[k].w = glm::uvec4(w, s.snow, 0, 0);
    }
    r.queue.WriteBuffer(m.poseBuffer, Impl::maxPoses * sizeof(Posed), all.data(), m.looseCount * sizeof(Posed));
}
void Wild::draw(RenderPassEncoder& pass, WildView::Id id) {
    const bool main = id == WildView::Main;
    impl->drawGround(pass, id, main ? Impl::Close : Impl::All);
    impl->drawWoods(pass, id);
    impl->drawBanks(pass, id);
    impl->drawSites(pass, id);
    impl->drawChips(pass, id);
    impl->drawFauna(pass, id);
    if (!main) return;
    impl->drawScatter(pass);
    impl->drawBits(pass);
    impl->drawGround(pass, id, Impl::Distant);
    impl->drawLakes(pass);
    impl->drawFalls(pass);
}
} // namespace coast
