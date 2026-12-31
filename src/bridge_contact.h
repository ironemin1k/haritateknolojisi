#pragma once
// The banked road ribbons are painted on the ground, except on structures.
// Index the actual asphalt triangles while sites.bin is already mapped.
// This includes the thin fan of triangles at a stitched abutment.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <unordered_map>
#include <vector>
namespace coast {
struct BridgeContact {
    struct Packed {
        int16_t xyz[3], uv[2];
        int8_t normal[2];
        uint8_t colour[4];
    };
    static_assert(sizeof(Packed) == 16);
    struct Corner { float x,y,z,s,u; };
    struct Face { Corner a,b,c; int road; bool tunnel; };
    struct Hit { double y, s, u; int road; };
    std::vector<Face> faces;
    bool fittedTunnels = false;
    std::unordered_map<int,std::vector<uint32_t>> cells;
    static int tile(double x) { return int(std::floor(x * .25)); }
    static int key(int x,int z) { return x + 16384*z; }

    template<class Part> void read(const Part& sites) {
        const auto& db=sites.db;
        if (!db.value("streetDetail",0)) return; // unprocessed art packs use the survey
        // Only index the fitted floors. Older packs still have a second,
        // level strip protruding downhill from each portal.
        fittedTunnels = db.value("fittedTunnels",0) != 0;
        const auto& vertices=db.at("vertices");
        const auto& indices=db.at("indices");
        const auto& frames=db.at("frames");
        const auto* v=sites.template at<Packed>(vertices);
        const auto* index=sites.template at<uint16_t>(indices);
        const auto* frame=sites.template at<float>(frames);
        const size_t nv=size_t(vertices.at(1))/sizeof(Packed), ni=size_t(indices.at(1))/sizeof(uint16_t);
        if (db.at("chunks").size() > size_t(frames.at(1))/(8*sizeof(float))) throw std::runtime_error("Missing site frames");
        size_t j=0;
        for (const auto& mesh : db.at("chunks")) {
            const auto* f=frame+8*j++;
            const int reach=mesh.value("reach",0);
            const bool tunnel=fittedTunnels && reach==900;
            if (!tunnel && reach!=5200 && reach!=9000) continue;
            const size_t base=mesh.at("base"), first=mesh.at("first"), count=mesh.at("count");
            if (base>=nv || first>ni || count>ni-first || count%3) throw std::runtime_error("Invalid bridge range");
            if (v[base].colour[3]!=11 || v[base].colour[2]<128) continue;
            const int road=v[base].colour[2]-128;
            const auto corner=[&](const Packed& p) {
                return Corner{f[0]+p.xyz[0]*(f[3]/32767.f), f[1]+p.xyz[1]*(f[3]/32767.f), f[2]+p.xyz[2]*(f[3]/32767.f),
                    f[5]+p.uv[1]*(f[6]/32767.f)+std::max(0.f,f[7]-1.f), f[4]+p.uv[0]*(f[6]/32767.f)};
            };
            for (size_t k=first;k<first+count;k+=3) {
                const auto a=base+index[k], b=base+index[k+1], c=base+index[k+2];
                if (std::max({a,b,c})>=nv) throw std::runtime_error("Invalid bridge vertex");
                if (v[a].colour[3]!=11 || v[b].colour[3]!=11 || v[c].colour[3]!=11) continue;
                const Corner p=corner(v[a]), q=corner(v[b]), r=corner(v[c]);
                const uint32_t id=uint32_t(faces.size());
                faces.push_back({p,q,r,road,tunnel});
                const int x0=tile(std::min({p.x,q.x,r.x})), x1=tile(std::max({p.x,q.x,r.x}));
                const int z0=tile(std::min({p.z,q.z,r.z})), z1=tile(std::max({p.z,q.z,r.z}));
                for (int z=z0;z<=z1;++z)
                    for (int x=x0;x<=x1;++x) cells[key(x,z)].push_back(id);
            }
        }
    }
    // Barycentric coordinates in map space. Several bridges can share the
    // same map cell. Use ride height to reject the ceiling of an underpass.
    bool query(double x,double z,double y,Hit& hit) const {
        const auto it=cells.find(key(tile(x),tile(z)));
        if (it==cells.end()) return false;
        double best=1e12;
        for (const auto id : it->second) {
            const auto& t=faces[id];
            const double bx=t.b.x-t.a.x, bz=t.b.z-t.a.z, cx=t.c.x-t.a.x, cz=t.c.z-t.a.z;
            const double dx=x-t.a.x, dz=z-t.a.z, det=bx*cz-bz*cx;
            if (std::abs(det)<1.e-9) continue;
            const double b=(dx*cz-dz*cx)/det;
            if (b< -1.e-7 || b>1.0000001) continue;
            const double c=(dz*bx-dx*bz)/det;
            if (c< -1.e-7 || b+c>1.0000001) continue;
            const double a=1.-b-c, top=a*t.a.y+b*t.b.y+c*t.c.y, gap=std::abs(y-top);
            if (y<top-1.4 || (t.tunnel && y>top+6.) || gap>=best) continue;
            hit={top,a*t.a.s+b*t.b.s+c*t.c.s,a*t.a.u+b*t.b.u+c*t.c.u,t.road};
            best=gap;
        }
        return best<1e12;
    }
};
} // namespace coast
