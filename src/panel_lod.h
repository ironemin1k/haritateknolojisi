#pragma once
// Included after Bin in the foundry. A vertex carries one flat material
// and one transform. A positional weld across either boundary paints the
// wrong face and can stretch a triangle between two moving panels.
vector<uint32_t> thinPanels(const Bin& b, const vector<uint32_t>& idx, size_t target, float error, int level) {
    struct Surface {
        vector<unsigned> indices;
        double area=0.;
    };
    vector<Surface> surfaces;
    array<int,Casting::Slots*256> lookup{};
    std::map<unsigned,int> moving;
    double area=0.;
    size_t count=0;
    for (size_t i=0;i<idx.size();i+=3) {
        const auto a=idx[i], c=idx[i+1], d=idx[i+2];
        if (b.last[a]<level) continue;
        const auto key=b.tag[a]&65535u;
        const unsigned joint=b.movement.empty() ? 0u : b.movement[a]>>8;
        int& bucket=joint ? moving[key|(joint<<16)] : lookup.at(key);
        if (!bucket) surfaces.emplace_back(),bucket=int(surfaces.size());
        auto& s=surfaces[bucket-1];
        s.indices.insert(s.indices.end(),{a,c,d});
        const double twice=length(cross(b.pos[c]-b.pos[a],b.pos[d]-b.pos[a]));
        s.area+=twice,area+=twice;
        ++count;
    }
    vector<uint32_t> kept;
    if (!count) return kept;
    kept.reserve(min(count,target)*3);
    // Compact before reduction so the cost follows each panel's own size.
    // Spend more triangles on broad silhouettes as screen coverage falls.
    vector<unsigned> local(b.pos.size(),~0u), original;
    vector<vec3> pos,normal;
    vector<unsigned> next,rough;
    const float weights[3]={.28f,.28f,.28f};
    for (auto& s:surfaces) {
        auto& face=s.indices;
        const double geometry=double(face.size()/3)/count;
        const double share=mix(geometry,area>0.?s.area/area:geometry,level==1?.18:level==2?.36:.62);
        const size_t budget=max<size_t>(level<3?4:1,size_t(lround(target*share)))*3;
        if (count<=target || face.size()<=budget) {
            kept.insert(kept.end(),face.begin(),face.end());
            continue;
        }
        original.clear(),pos.clear(),normal.clear();
        for (auto& i:face) {
            auto& slot=local[i];
            if (slot==~0u) {
                slot=unsigned(pos.size()),original.push_back(i);
                pos.push_back(b.pos[i]),normal.push_back(b.nrm[i]);
            }
            i=slot;
        }
        const float extent=max(.0001f,meshopt_simplifyScale(&pos[0].x,pos.size(),sizeof(vec3)));
        const bool paint=b.painted[b.tag[original[0]]&255u];
        const float tolerance=paint && level<=2 ? error*.50f : error;
        next.resize(face.size());
        next.resize(meshopt_simplifyWithAttributes(next.data(),face.data(),face.size(),&pos[0].x,pos.size(),sizeof(vec3),
            &normal[0].x,sizeof(vec3),weights,3,nullptr,budget,min(1.f,tolerance/extent),
            meshopt_SimplifyPermissive|meshopt_SimplifyPrune,nullptr));
        if (level>=(paint?3:2) && next.size()>budget*2) {
            rough.resize(next.size());
            rough.resize(meshopt_simplifySloppy(rough.data(),next.data(),next.size(),&pos[0].x,pos.size(),sizeof(vec3),
                nullptr,budget,min(1.f,error*2.f/extent),nullptr));
            if (!rough.empty() || level>=3) next.swap(rough);
        }
        for (auto v:next) kept.push_back(original[v]);
        for (auto i:original) local[i]=~0u;
    }
    return kept;
}
