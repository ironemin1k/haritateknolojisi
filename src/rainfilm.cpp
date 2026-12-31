#include "rainfilm.h"
#include "scene.h"
#include "foundry.h"
#include "articulation.h"
#include "wake.h"
#include <algorithm>
#include <cmath>

namespace coast {
using glm::vec2;
using glm::vec4;
namespace {
float cube(float v) { return v*v*v; }
float sq(float v) { return v*v; }
constexpr float dt = 1.f/RainFilm::hz;
constexpr float binWidth = .014f;
}

float RainFilm::random() {
    rng ^= rng<<13;
    rng ^= rng>>17;
    rng ^= rng<<5;
    return float(rng>>8)*(1.f/16777216.f);
}

void RainFilm::fit(const Casting& model) {
    float bottom = 10.f, top = -10.f, half = 0.f;
    for(const auto& g:model.panes[0]){
        bottom=min(bottom,g.at.y);
        top=max(top,g.at.y);
        half=max(half,abs(g.at.z));
    }
    if(top-bottom < .18f || half < .23f){
        half=float(model.halfWidth)*.82f;
        top=float(model.high.y)*.93f;
        bottom=top*.61f;
    }
    const float rise=top-bottom+.026f;
    layout.glass={half+.015f,bottom-.013f,rise,0.f};
    layout.shell={model.high.x,model.high.x-model.low.x,model.halfWidth,0.f};
    panels[0]={layout.glass.x,rise};
    panels[1]={layout.shell.z,layout.shell.y};
    panels[2]={layout.shell.z,float(model.high.y)};
    panels[3]=panels[4]={layout.shell.y*.5f,float(model.high.y)};
    float foot=0.f, crown=0.f;
    int n=0, m=0;
    for(const auto& g:model.panes[0]){
        if(g.at.y<bottom+.045f) {foot+=g.at.x;++n;}
        if(g.at.y>top-.045f) {crown+=g.at.x;++m;}
    }
    const float x=n ? foot/n : float(model.high.x)*.42f;
    sill={x,layout.glass.y,((m ? crown/m : x-.32f)-x)/rise};
    const auto& hood=model.bounds[Casting::Hood];
    const float front=hood.any() ? min(hood.high.y,bottom) : bottom-.08f;
    nose={layout.shell.x,front,(front-sill.y)/max(.1f,layout.shell.x-x)};
    int size=0;
    for(auto& panel:panels) {
        panel.first=size;
        panel.pitch=int(2.f*panel.half/binWidth)+3;
        panel.rows=int(panel.high/binWidth)+3;
        size+=panel.pitch*panel.rows;
    }
    bins.resize(size);
    const float reach=min(.88f*half,1.01f*rise);
    blades[0]={{-.675f*half,.002f},reach,.037f};
    blades[1]={{.083f*half,.004f},reach*.96f,.037f};
    mount(model.joints);
}

void RainFilm::mount(shared_ptr<const Articulation> active) {
    tracks=move(active);
    if(tracks) {
        const float stroke=.5f-.5f*cosf(6.2831853f*oldPhase);
        for(int i=0;i<2;++i) blades[i]=rubber(i,stroke);
    }
}

RainFilm::Blade RainFilm::rubber(int index,float stroke) const {
    if(unsigned(index)>=tracks->blades) return {{},0.f,0.f};
    const auto p=tracks->sample(index,stroke);
    const auto v=vec2(p.z-p.x,p.w-p.y);
    return {{p.x,p.y-layout.glass.y},length(v),atan2f(v.y,v.x)};
}

// Fixed bins in panel space. Each pair is visited once; a merged drop keeps
// its water and both components of momentum. Pinned beads have zero momentum.
void RainFilm::join() {
    if(drops.empty()) return;
    fill(bins.begin(),bins.end(),-1);
    links.resize(drops.size());
    float largest=0.f;
    for (int i=0; i<int(drops.size()); ++i) {
        auto& d = drops[i];
        if(d.volume < .018f) continue;
        const auto& panel=panels[d.panel];
        const int columns=panel.pitch;
        const int x=clamp(1+int((d.at.x+panel.half)/binWidth),1,columns-2);
        const int y=clamp(1+int(d.at.y/binWidth),1,panel.rows-2);
        const int home=panel.first+x+y*columns;
        d.mm=cbrtf(d.volume);
        // A large volume carried at a blade tip can span more than one cell.
        const int span=1+int(.001f*(d.mm+largest)/binWidth);
        const int left=min(x,span), right=min(columns-1-x,span);
        const int last=home+min(panel.rows-1-y,span)*columns;
        for(int row=home-min(y,span)*columns;row<=last;row+=columns)
            for(int k=row-left;k<=row+right;++k)
                for(int j=bins[k]; j>=0; j=links[j]){
                    auto& b=drops[j];
                    if(b.volume<=0.f) continue;
                    const auto v=d.at-b.at;
                    const float gap2=dot(v,v);
                    if(gap2>sq(.001f*(d.mm+b.mm))) continue;
                    const float volume=d.volume+b.volume;
                    const float weight=b.volume/volume;
                    d.at+=weight*(b.at-d.at);
                    d.velocity+=weight*(b.velocity-d.velocity);
                    d.pin+=weight*(b.pin-d.pin);
                    d.volume=volume;
                    b.volume=0.f;
                    d.mm=cbrtf(volume);
                    ++merges;
                }
        links[i]=bins[home];
        bins[home]=int16_t(i);
        largest=max(largest,d.mm);
    }
    erase_if(drops,[](const Bead& d){return d.volume<.018f;});
}

void RainFilm::step(float phase, vec2 wind, vec2 grade) {
    // Both arcs follow the measured lower edge of this car's windscreen.
    const float sweep=.5f-.5f*cosf(6.2831853f*phase);
    const auto before=blades;
    vec2 axes[2],previousAxis[2];
    for(int i=0;i<2;++i){
        auto& b=blades[i];
        if(tracks) b=rubber(i,sweep);
        else b.angle=.037f+(i ? 1.455f : 1.74f)*sweep;
        previousAxis[i]={cosf(before[i].angle),sinf(before[i].angle)};
        axes[i]={cosf(b.angle),sinf(b.angle)};
        layout.blade[i]=vec4(b.pivot,b.reach,b.angle);
    }
    layout.glass.w=phase-floorf(phase);
    const float rush=wind.y*abs(wind.y);
    const float lateral=wind.x*(abs(wind.x)+.21f*abs(wind.y));
    const float front=clamp(.59f+wind.y*.037f,.12f,2.f);
    const float incidence[5]={4290.f*front,350.f,320.f*clamp(1.f-.018f*wind.y,.37f,2.f),
                              118.f*clamp(1.f+.09f*wind.x,.14f,2.f),118.f*clamp(1.f-.09f*wind.x,.14f,2.f)};
    for(int p=0;p<5;++p){
        const float half=panels[p].half, high=panels[p].high;
        due[p]+=dt*rain*half*high*incidence[p];
        const int n=int(due[p]);
        due[p]-=float(n);
        for(int i=0; i<n; ++i){
            const float r=.56f+2.15f*sq(random());
            // A saturated panel still collects rain. Feed already pinned
            // water at a random site instead of starving either region.
            if(drops.size()>=capacity) {
                for(int trial=0;trial<24;++trial) {
                    auto& d=drops[rng%drops.size()];
                    random();
                    if(d.panel!=p || d.volume>15.f) continue;
                    d.volume+=cube(r);
                    d.mm=0.f;
                    break;
                }
                continue;
            }
            drops.push_back({{(2.f*random()-1.f)*half,random()*high},{0.f,0.f},
                             cube(r),.72f+.61f*random(),0.f,p});
        }
    }
    const size_t count=drops.size();
    for(size_t i=0;i<count;++i){
        auto& d=drops[i];
        const bool paint=d.panel==1;
        const float half=panels[d.panel].half, high=panels[d.panel].high;
        const float radius=d.radius();
        // Evaporation scales with exposed area. Contact-line hysteresis
        // arrests a small bead until gravity, airflow or a collision frees it.
        d.volume-=dt*radius*radius*(.065f+.0036f*abs(wind.y)+.37f*(1.f-rain));
        if(d.volume<.018f) continue;
        const float side=d.at.x/half;
        vec2 force=paint ? vec2(grade.x+1.45f*side+.021f*lateral,
                               grade.y+(d.at.y<high*.36f ? -.83f : .18f)+.0108f*rush)
                         : vec2(grade.x+.016f*lateral+side*.0023f*abs(rush),-6.2f+.0105f*rush);
        if(d.panel==2) force=vec2(grade.x+.024f*lateral-.13f*side,-8.7f-.0021f*rush);
        if(d.panel>=3) force=vec2(-grade.y-.014f*rush,-9.4f+.0022f*abs(rush));
        const float speed=length(d.velocity);
        const float forceSize=length(force);
        const float threshold=(paint ? 5.1f : 22.f)*d.pin/max(.12f,radius*radius);
        if(forceSize<threshold && speed<.021f) d.velocity=vec2(0.f);
        else {
            const float resist=min(forceSize,.47f*threshold);
            const vec2 acceleration=force*(1.f-resist/max(.01f,forceSize));
            d.velocity=(d.velocity+dt*acceleration)/(1.f+dt*(5.7f+4.3f*speed));
            d.velocity/=max(1.f,length(d.velocity)/1.11f);
        }
        const vec2 start=d.at;
        d.at+=dt*d.velocity;
        if(d.panel==0){
            for(int k=0;k<2;++k){
                const auto& b=blades[k];
                if(b.reach<.01f) continue;
                const vec2 axis=axes[k];
                const vec2 normal(-axis.y,axis.x);
                const vec2 offset=d.at-b.pivot;
                const float r=dot(offset,axis);
                if(r<(tracks ? -.003f : .052f) || r>b.reach+.007f) continue;
                const float gap=dot(offset,normal);
                // A hinged arm translates both ends of its rubber lip. Use
                // signed distances to the old and new segments so short,
                // opposed and steeply raked blades clear their actual arc.
                const vec2 prior=previousAxis[k];
                const vec2 oldNormal(-prior.y,prior.x);
                const float travel=dot(d.at-before[k].pivot,oldNormal)-gap;
                if(abs(travel)<.000001f) continue;
                const float direction=travel>0.f?1.f:-1.f;
                if(dot(start-before[k].pivot,oldNormal)*direction<-.007f || gap*direction>.007f) continue;
                d.at=b.pivot+axis*(r+.001f)+normal*(direction*.006f);
                d.velocity=normal*clamp(travel/dt,-.64f,.64f)+.15f*axis;
                ++swept;
            }
            // Surface tension pins a meniscus at the seal. A large parcel
            // drains sideways; positive air shear can pull it back up.
            const float lip=.0035f+.0015f*sinf(d.at.x*32.f);
            if(d.at.y<=lip && d.velocity.y<=0.f) {
                d.at.y=lip;
                d.velocity.y=0.f;
                d.velocity.x+=(d.at.x>0.f?.032f:-.032f);
                d.volume*=expf(-dt*(.51f+.008f*d.volume));
            }
        }
        if(abs(d.at.x)>half || d.at.y<0.f || d.at.y>high){
            d.volume=0.f;
            ++drained;
            continue;
        }
        // A receding contact line leaves tiny daughter drops. Transfer
        // volume, including when a large stream splits at the wiper tip.
        d.trail+=length(d.at-start);
        if(drops.size()<capacity && ((d.trail>.015f && d.volume>4.f && drops.size()<capacity*4/5) || d.volume>180.f)){
            const bool split=d.volume>180.f;
            const float vol=split ? .34f*d.volume : min(.05f*d.volume,.39f+random()*.81f);
            d.volume-=vol;
            d.trail=0.f;
            const vec2 tail=d.velocity/max(.01f,length(d.velocity));
            const vec2 origin=split ? d.at+vec2(.014f,0.f)*(random()<.5f?1.f:-1.f) : d.at-tail*.009f;
            if(!split) d.velocity*=1.f+vol/d.volume;
            drops.push_back({origin,split?d.velocity:vec2(0.f),vol,d.pin,0.f,d.panel});
        }
    }
    join();
}

void RainFilm::paint() {
    splats.clear();
    for(const auto& d:drops) {
        const float half=panels[d.panel].half, high=panels[d.panel].high;
        const float base=float(boundary[d.panel])/height;
        const float rowsUsed=float(boundary[d.panel+1])/height-base;
        const vec2 scale(.5f/half,rowsUsed/high);
        const vec2 at=vec2(.5f,base)+d.at*scale;
        const float speed=length(d.velocity);
        const vec2 axis=speed>.005f ? d.velocity/speed : vec2(1.f,0.f);
        const float radius=d.radius();
        const float span=.001f*radius*(d.panel==0?1.52f:2.12f);
        const float reach=span+speed*.013f;
        const vec2 cross(-axis.y,axis.x);
        const float depth=.66f*radius*sqrtf(span/reach);
        splats.push_back({vec4(at,depth,float(d.panel)),vec4(scale*axis*reach,scale*cross*span)});
    }
}

bool RainFilm::update(const Frame& f, const Casting& model, double shelter,const Wake* wake,
                      shared_ptr<const Articulation> active) {
    const int64_t now=int64_t(floor(f.t*hz+1e-6));
    const float phase=float(f.car.wiper);
    const bool reset=recipe!=f.livery.recipe || f.t<last;
    if(reset) {
        *this={};
        recipe=f.livery.recipe;
        rng=0x9e3779b9u ^ (uint32_t(recipe)+1u)*0x85ebca6bu;
        oldPhase=phase;
        tick=now-1;
        fit(model);
        drops.reserve(capacity);
        splats.reserve(capacity);
    }
    // Keep the existing water. Reseed just the two endpoints on a wreck
    // swap, so a missing blade cannot wipe the pane from its old location.
    if(!active) active=model.joints;
    if(active!=tracks) mount(move(active));
    if(last==f.t || tick==now) return false;
    const auto& c=f.car;
    const auto delta=V(c.body[3])-origin;
    const bool cut=reset || placement!=c.placement || f.t-last>.15 || length(delta)>10.;
    if(cut) {spray.clear(); thrown={};}
    placement=c.placement;
    origin=V(c.body[3]);
    last=f.t;
    rain=float(clip(f.clock.rain*(1.-shelter)*(1.-f.clock.flakes(f.car.pos.y))));
    const bool empty=drops.empty();
    const bool entry=wake && ( !spray.empty() || (c.v>0. && any_of(wake->previous.begin(),wake->previous.end(),
                     [](const auto& j){return j.flow.w>2.4f && j.face.z>.05f;})));
    if(empty && rain<.001f && phase==0.f && oldPhase==0.f && !entry) { tick=now; return false; }
    const V axis=V(c.frame[0]), side=V(c.frame[2]);
    const vec2 air(float(dot(c.air.wind,side)-c.vy),float(c.v-dot(c.air.wind,axis)));
    const vec2 grade(float(-9.81*side.y),float(9.81*axis.y));
    // Do not advance on a paused photograph. A hidden view can resume at
    // most one blade cycle behind, never feed a long stall into one step.
    const int n=int(min<int64_t>(now-tick,hz));
    float turns=phase-oldPhase;
    if(turns<-.5f || (phase==0.f && oldPhase>0.f)) turns+=1.f;
    const glm::vec3 shift=cut ? glm::vec3(0.f) : glm::vec3(delta/double(n));
    for(int i=1;i<=n;++i) {
        if(entry) splash(f,*wake,shift);
        step(oldPhase+turns*float(i)/n,air,grade);
    }
    oldPhase=phase;
    tick=now;
    layout.shell.w=(!drops.empty() || phase>0.f) ? 1.f : 0.f;
    if(drops.empty() && empty && !reset && phase==0.f) return false;
    paint();
    return true;
}
} // namespace coast
