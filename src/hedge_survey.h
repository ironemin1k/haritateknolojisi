#pragma once
#include "bridge_contact.h"
namespace coast {
// radovi.Yard.hedge builds a long horizontal leaf quad over short vertical
// strips. Read the real rectangle (not a radius around the forecourt).
// Classify by material, both triangulated faces and the lower corners so
// creepers, flower boxes and other uses of the leaf sheet stay untouched.
template<class Part>
void surveyHedges(const Part& sites,WildSurvey& wild) {
    const auto& db=sites.db;
    const auto* v=sites.template at<BridgeContact::Packed>(db.at("vertices"));
    const auto* id=sites.template at<uint16_t>(db.at("indices"));
    const auto* frame=sites.template at<float>(db.at("frames"));
    const size_t nv=size_t(db.at("vertices").at(1))/16,ni=size_t(db.at("indices").at(1))/2;
    const size_t frames=size_t(db.at("frames").at(1))/32;
    size_t j=0;
    int rows=0;
    for (const auto& mesh:db.at("chunks")) {
        if (j>=frames) throw std::runtime_error("Missing hedge frame");
        const auto* f=frame+8*j++;
        if (mesh.value("reach",0)!=5200) continue;
        const size_t base=mesh.at("base"),first=mesh.at("first"),count=mesh.at("count");
        if (first>ni || count>ni-first || base>=nv) throw std::runtime_error("Invalid yard range");
        const auto corner=[&](size_t k) {
            const size_t i=base+id[k];
            if (i>=nv) throw std::runtime_error("Missing hedge vertex");
            return glm::dvec3(f[0],f[1],f[2])+glm::dvec3(v[i].xyz[0],v[i].xyz[1],v[i].xyz[2])*(f[3]/32767.);
        };
        const auto leaf=[&](size_t k){return base+id[k]<nv && v[base+id[k]].colour[3]==23;};
        for (size_t k=first;k+2<first+count;k+=3) {
            if (!leaf(k)||!leaf(k+1)||!leaf(k+2)) continue;
            const auto a=corner(k),b=corner(k+1),c=corner(k+2);
            if (abs(a.y-b.y)>.01 || abs(a.y-c.y)>.01 || length(c-a)<12.) continue;
            auto x=b-a,z=c-b;
            if (length(x)<length(z)) std::swap(x,z);
            const double l=length(x),w=length(z);
            if (w<.43 || w>.9 || l>100. || abs(dot(x,z))>.03*l*w) continue;
            const auto mid=(a+c)*.5;
            const double yaw=atan2(-x.z,x.x);
            // The packer groups the two windings, so the second half
            // of a quad is often dozens of triangles after the first.
            bool paired=false;
            for (size_t r=first;r+2<first+count;r+=3) if (leaf(r) &&
                length(corner(r)-a)<.01 && length(corner(r+1)-c)<.01 &&
                length(corner(r+2)-(a+c-b))<.015) { paired=true; break; }
            if (!paired) continue;
            double foot=a.y;
            for (size_t r=first;r<first+count;++r) if (leaf(r)) {
                const auto p=corner(r);
                if (hypot(p.x-a.x,p.z-a.z)<.03 && p.y<a.y && a.y-p.y<2.) foot=std::min(foot,p.y);
            }
            const double height=a.y-foot-.1;
            if (height<.45 || height>1.7) continue;
            const int n=int(ceil(l/.74));
            for (int i=0;i<n;++i) {
                const auto p=mid+x*((i+.5)/n-.5);
                wild.hedges.push_back({{p.x,foot+.1,p.z},yaw,l/(2.*n),w*.5,height});
            }
            ++rows;
        }
    }
    std::cerr<<"Yard hedges "<<rows<<" rows, "<<wild.hedges.size()<<" plants"<<std::endl;
}
} // namespace coast
