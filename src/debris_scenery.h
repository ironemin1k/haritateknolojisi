#pragma once
#include "debris_contact.h"

namespace coast::scenery {
inline Cuboid box(const Road::House& o) {
    return {o.centre,glm::dmat3(V(o.cosine,0,-o.sine), V(0,1,0), V(o.sine,0,o.cosine)),o.half};
}

// Tyre against an oriented box. Project the round tread and both sidewalls
// analytically. The radius must not change as a free wheel spins.
inline double drum(const Cuboid& wheel,const Cuboid& wall,V& n) {
    const auto axle=wheel.axes[1];
    const V delta=wheel.at-wall.at;
    double depth=1e6;
    auto axis=[&](V dir) {
        const double sq=dot(dir,dir);
        if(sq<1e-16) return true;
        dir/=sqrt(sq);
        const double y=abs(dot(dir,axle));
        const double extent=wheel.half.y*y+wheel.half.x*sqrt(max(0.,1.-y*y));
        const double gap=dot(delta,dir);
        const double overlap=extent+wall.radius(dir)-abs(gap);
        if(overlap<=0.) return false;
        if(overlap<depth) {depth=overlap;n=gap<0. ? -dir : dir;}
        return true;
    };
    if(!axis(axle)) return 0.;
    for(int i=0;i<3;++i) if(!axis(wall.axes[i]) || !axis(cross(axle,wall.axes[i]))) return 0.;
    for(int j=0;j<8;++j) {
        const V corner=wall.axes*V(j&1?wall.half.x:-wall.half.x,j&2?wall.half.y:-wall.half.y,j&4?wall.half.z:-wall.half.z);
        const V radial=corner-delta;
        if(!axis(radial-axle*dot(axle,radial))) return 0.;
    }
    return depth;
}
inline double overlap(const Lom::Body& b,const Cuboid& wall,V& normal) {
    const Cuboid moving{b.pos,glm::mat3_cast(b.rot),b.half};
    return b.panel>=Wreck::Wheel ? drum(moving,wall,normal) : touch(moving,wall,normal);
}

struct Hit {
    V at{};
    double energy=0.;
};
inline bool resolve(Lom::Body& b,const Cuboid& wall,Hit& hit) {
    V n;
    const double depth=overlap(b,wall,n);
    if(!(depth>0.)) return false;
    b.pos+=n*(depth+.0001);
    // The support point of a flat face is not unique. Project the wall
    // onto that face so an edge strike produces torque and a flat hit
    // has no arbitrary preference for one corner.
    const auto axes=glm::mat3_cast(b.rot);
    const V local=transpose(axes)*n;
    V q=transpose(axes)*(nearestIn(wall,b.pos)-b.pos);
    if(b.panel>=Wreck::Wheel) {
        const V radial(local.x,0.,local.z);
        const double r=length(radial);
        if(r>1e-6) q=radial*(-b.half.x/r)+V(0,q.y,0);
        else {
            const double d=hypot(q.x,q.z);
            if(d>b.half.x) {q.x*=b.half.x/d;q.z*=b.half.x/d;}
        }
        q.y=abs(local.y)>1e-6 ? -copysign(b.half.y,local.y) : clamp(q.y,-b.half.y,b.half.y);
    } else for(int k=0;k<3;++k)
        q[k]=abs(local[k])>1e-6 ? -copysign(b.half[k],local[k]) : clamp(q[k],-b.half[k],b.half[k]);
    const V lever=axes*q;
    hit.at=b.pos+lever;
    const auto response=[&](V d){return d+cross(partResponse(b,cross(lever,d)),lever);};
    const V velocity=b.vel+cross(b.spin,lever);
    const double closing=-dot(n,velocity);
    if(closing<=0.) return true;
    const V along=response(n);
    const double effective=1./dot(n,along);
    const double bounce=closing<.8 ? 0. : b.panel>=Wreck::Wheel ? .29 : .13;
    const double j=(1.+bounce)*closing*effective;
    V kick=n*j;
    const V after=velocity+j*along;
    const V slip=after-n*dot(after,n);
    if(length(slip)>.0001) {
        const V dir=normalize(slip);
        const double friction=b.panel>=Wreck::Wheel ? .70 : .42;
        kick-=dir*min(friction*j,length(slip)/dot(dir,response(dir)));
    }
    b.vel+=kick;
    b.spin+=partResponse(b,cross(lever,kick));
    hit.energy=.5*b.mass*effective*closing*closing;
    return true;
}

// Test the swept distance of the fastest point, including rotation. One
// interval cannot carry even the thinnest panel across a wall. Only shed
// vehicle parts pay this cost, and only near a static obstacle.
template<class Visit> inline void advance(Lom::Body& b,double dt,bool close,Visit&& visit) {
    const double travel=(length(b.vel)+length(b.half)*length(b.spin))*dt;
    const int steps=close ? clamp(int(ceil(travel/.031)),1,64) : 1;
    const double h=dt/steps;
    for(int step=0;step<steps;++step) {
        b.pos+=b.vel*h;
        const double speed=length(b.spin);
        if(speed>1e-5) b.rot=normalize(glm::angleAxis(speed*h,b.spin/speed)*b.rot);
        if(close) visit();
    }
}

inline bool fixed(const Road::Landscape::Object& o) {
    return o.energy>=1e11 || o.kind=="tree";
}
// A neighbouring body can push a link back through a wall after its own
// integration. Reproject those contacts after the last pair in this step.
inline void finish(Lom::Body& b,const Road::Landscape& world) {
    const auto cell=world.cells.find(world.key(b.pos.x,b.pos.z));
    if(cell==world.cells.end()) return;
    const double radius=length(b.half);
    for(int pass=0;pass<3;++pass) {
        bool changed=false;
        for(int id:cell->second) {
            const auto& o=world.objects[id];
            if(!fixed(o) || abs(b.pos.y-o.centre.y)>radius+o.half.y) continue;
            const auto wall=box(o);
            if(length(nearestIn(wall,b.pos)-b.pos)>radius) continue;
            Hit hit;
            if(resolve(b,wall,hit)) changed=true;
        }
        if(!changed) break;
    }
}
inline void movePart(Lom::Body& b,double h,const Road::Landscape& world,vector<Lom::Noise>& noises) {
    world.grow(b.pos.x,b.pos.z);
    const auto found=world.cells.find(world.key(b.pos.x,b.pos.z));
    const double size=length(b.half)+h*length(b.vel)+.04;
    bool close=false;
    if(found!=world.cells.end()) for(int id:found->second) {
        const auto& o=world.objects[id];
        if(fixed(o) && length(nearestIn(box(o),b.pos)-b.pos)<size) {close=true;break;}
    }
    Hit loud;
    advance(b,h,close,[&]{
        for(int id:found->second) {
            const auto& o=world.objects[id];
            if(!fixed(o) || abs(b.pos.y-o.centre.y)>o.half.y+size) continue;
            const auto wall=box(o);
            if(length(nearestIn(wall,b.pos)-b.pos)>size) continue;
            Hit hit;
            if(resolve(b,wall,hit) && hit.energy>loud.energy) loud=hit;
        }
    });
    if(loud.energy>2.*b.mass) noises.push_back({loud.at,b.parts[0].layer,loud.energy,false});
}
}
