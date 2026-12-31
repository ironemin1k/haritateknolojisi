// Exposed tree roots, cut banks and the drainage lines they feed.
#include "wild_parts.h"

namespace coast {
namespace {
using glm::vec2;
using glm::vec3;
using glm::vec4;
// The last visible roots are 82 m from the eye. Leave room for the
// longest runnel, its footprint, and the 3 m hysteresis of the page.
constexpr int side = 768, patch = 56;
constexpr float width = 192.f, density = side / width;
constexpr float resident = 93.f;
struct RootVertex {
    vec3 anchor; // horizontal position and height above the displaced ground
    vec3 offset, normal;
    vec2 uv;
    float layer;
};
static_assert(sizeof(RootVertex) == 48);
vec3 xyz(vec2 p, float y) { return {p.x, y, p.y}; }
vec2 left(vec2 v) { return {-v.y, v.x}; }

struct BankTree {
    vec2 p, down;
    float size, radius, exposure;
    int bark;
    uint32_t seed, index;
};

struct BankBuilder {
    const WildGround& surface;
    vec2 origin;
    vector<RootVertex> vertices;
    vector<uint32_t> indices, fine;
    // A single stamp on the existing terrain, not a second, coplanar mesh.
    // Soil, channel, contact occlusion, water retained in a hollow.
    vector<glm::u8vec4> bed;
    uint32_t seed = 0;
    bool detail = false;
    void switchDetail() {
        indices.swap(fine);
        detail=!detail;
    }
    float random() {
        seed = seed * 1664525u + 1013904223u;
        return float(seed >> 8) / 16777216.f;
    }
    float height(vec2 p) const { return float(surface.height(p.x, p.y)); }
    void quad(uint32_t i, uint32_t step) {
        indices.insert(indices.end(), {i, i+1, i+step, i+step, i+1, i+step+1});
    }
    void stamp(vec2 xz, float radius, vec4 colour) {
        const vec2 p = (xz-origin)*density-.5f;
        const float r = radius*density, scale = 1.f/(r*r);
        const int x1 = min(int(p.x+r),patch-1), z1 = min(int(p.y+r),patch-1);
        for (int z=max(0,int(p.y-r)); z<=z1; ++z)
            for (int x=max(0,int(p.x-r)); x<=x1; ++x) {
                const vec2 v = vec2(x,z)-p;
                const float k = 1.f-glm::dot(v,v)*scale;
                if (k <= 0.f) continue;
                auto& a = bed[z*patch+x];
                a = glm::max(a, glm::u8vec4(colour*(255.f*k)));
            }
    }

    // March over the survey triangles. There is no continuation uphill.
    // Where the flow loses its head, let the rock hold a shallow lens.
    void drainage(vec2 p, vec2 direction, float supply) {
        float y = height(p);
        for (int i=0; i<32; ++i) {
            vec2 next=p, forward=direction;
            float score=0.f, drop=0.f;
            for (float angle : {0.f, .38f, -.38f, .8f, -.8f, 1.42f, -1.42f}) {
                const vec2 dir = glm::normalize(direction+angle*left(direction));
                const vec2 q = p+.135f*dir;
                const float dh = y-height(q);
                const float gain = dh/(1.f+.64f*angle*angle);
                if (gain>score) score=gain, next=q, forward=dir, drop=dh;
            }
            const float life = supply*(1.f-glm::smoothstep(21.f,32.f,float(i)));
            const float pool = (1.f-glm::smoothstep(.005f,.035f,drop))*supply;
            stamp(p,.18f+.16f*pool,vec4(.06f*life,life,.21f*life,pool));
            // Retain a little film where the grade breaks at the foot.
            if (drop<.003f) break;
            direction=glm::normalize(forward+left(forward)*(.38f*random()-.19f));
            p=next;
            y=height(p);
        }
    }

    // Find a transverse break in the hillside. Fit the scar to the actual
    // contour, not a disk around the trunk. Either end dies inside the bank.
    struct Shelf {vec2 p, down; float extent, rise, phase;};
    struct Rim {vec2 p; float depth;};
    Rim lip(const Shelf& shelf,float u) const {
        const float w=1.f-glm::smoothstep(.42f,1.f,abs(u));
        const float fold=.068f*sinf(u*7.f+shelf.phase)+.043f*sinf(16.f*u)+.025f*cosf(32.f*u+shelf.phase);
        const vec2 axis=left(shelf.down);
        const vec2 p=shelf.p+axis*(shelf.extent*u);
        const float shift=glm::clamp((height(p)-height(shelf.p))*.74f,-.28f,.28f);
        const vec2 at=p+shelf.down*(shift+shelf.extent*(fold-.14f*u*u));
        const float drop=height(at-shelf.down*.25f)-height(at+shelf.down*.21f);
        return {at,shelf.rise*w*(.85f+fold*2.3f)*glm::smoothstep(.067f,.226f,drop)};
    }
    Shelf cut(const BankTree& tree,float phase) {
        const vec2 d=tree.down, across=left(d);
        const float s=tree.size;
        Shelf best{};
        float maxScore=.0f;
        for(int i=0;i<7;++i){
            const vec2 at=tree.p+s*(d*(.49f+.65f*random())+across*(random()-.5f));
            const float before=height(at-d*.37f)-height(at);
            const float after=height(at)-height(at+d*.37f);
            const float support=min(height(at+d*.34f+across*.32f),height(at+d*.34f-across*.32f));
            const float gain=after+.48f*(after-before);
            // Larger root plates can retain soil over shallow sloping rock.
            // Keep a real downward step and reject unsupported air pockets.
            const float needed=glm::mix(.174f,.096f,glm::smoothstep(.12f,.25f,tree.radius));
            if(gain<=maxScore || before<.009f || after<needed || height(at)-support>.68f)continue;
            maxScore=gain;
            best={at,d,s*(.83f+random()*1.31f),min(.219f,s*(.115f+.23f*gain)),phase};
        }
        return best;
    }
    void ledge(const Shelf& shelf) {
        constexpr int segments=32;
        const uint32_t first=uint32_t(vertices.size());
        for(int i=0;i<=segments;++i){
            const float u=2.f*i/segments-1.f;
            const auto edge=lip(shelf,u);
            const float h=edge.depth;
            const float w=glm::smoothstep(.0f,.078f,h);
            const vec2 d=shelf.down;
            const float under=(1.f-w)*.075f;
            const vec2 profile[]={{-.47f,-.075f},{-.34f,.13f*h},{-.16f,.71f*h},
                                  {-.045f,h},{.015f,.89f*h},{-.021f,.48f*h},
                                  {-.052f,.28f*h},{.064f,-.093f}};
            for(int k=0;k<8;++k){
                const vec2 v=edge.p+profile[k].x*d;
                vertices.push_back({xyz(v,profile[k].y-under),{},xyz(d,k<4?1.f:.03f),
                                    {u,profile[k].y},0.f});
                if(i && k)quad(first+uint32_t((i-1)*8+k-1),8);
            }
            if(w>.01f){
                stamp(edge.p-d*.32f,.49f,{.77f*w,0.f,.22f*w,0.f});
                stamp(edge.p,.23f,{.70f*w,0.f,.82f*w,0.f});
            }
        }
    }
    struct Point { vec2 p; float y,r; };
    // Tubular roots use a tangent frame along the centreline. Branches
    // start inside a parent and the tips taper back beneath the bank.
    template<size_t M> void tube(const Point (&line)[M], int faces, int bark) {
        // Round the elbows in world space; changing tangent abruptly at
        // an erosion step used to pinch off one side of the tube.
        constexpr size_t N=2*M-1;
        Point path[N];
        vec3 axes[N];
        for(size_t k=0;k<M;++k) axes[k*2]=xyz(line[k].p,height(line[k].p)+line[k].y);
        for(size_t k=1;k<N;k+=2) axes[k]=(axes[k-1]+axes[k+1])*.5f;
        for(size_t k=2;k<N-1;k+=2) axes[k]=.5f*axes[k]+.25f*(axes[k-1]+axes[k+1]);
        for(size_t k=1;k<N;k+=2) axes[k]=.5f*axes[k]+.25f*(axes[k-1]+axes[k+1]);
        for(size_t k=0;k<N;++k) {
            const vec2 p(axes[k].x,axes[k].z);
            path[k]={p,axes[k].y-height(p),.5f*(line[k/2].r+line[(k+1)/2].r)};
        }
        auto axis=[&](size_t i) { return axes[i]; };
        float distance=random()*1.8f;
        const uint32_t first=uint32_t(vertices.size());
        for (size_t i=0; i<N; ++i) {
            const auto& q=path[i];
            if (i) distance+=length(axis(i)-axis(i-1));
            const vec3 along=glm::normalize(axis(min(i+1,N-1))-axis(i?i-1:0));
            const vec3 U=glm::normalize(cross(along,vec3(0,1,0)));
            const vec3 V=cross(U,along);
            stamp(q.p,.13f+q.r*1.55f,vec4(.38f,0.f,.91f,0.f));
            for (int k=0; k<=faces; ++k) {
                const float u=float(k)/faces, a=6.2831853f*u;
                const vec3 n=cosf(a)*U+sinf(a)*V;
                const vec3 offset=q.r*(1.f+.085f*sinf(3.f*a+distance*2.f))*n;
                vertices.push_back({xyz(q.p,q.y),offset,n,{u,distance*.76f},float(bark+1)+(detail?128.f:0.f)});
                if (i && k) quad(first+uint32_t((i-1)*(faces+1)+k-1),uint32_t(faces+1));
            }
        }
    }

    void drip(vec2 p, float head, vec2 across) {
        // A wet thread under a root. Gravity and beading are evaluated on
        // the thread in the material. It doesn't enter the shadow pass.
        const uint32_t first=uint32_t(vertices.size());
        const float phase=random();
        for (int k=0; k<4; ++k) {
            const float edge=(k&1)?1.f:-1.f;
            vertices.push_back({xyz(p,k<2?head:-.035f),xyz(across,0.f)*(.034f*edge),
                                vec3(head,phase,0.f),{edge,k<2?0.f:1.f},-1.f});
        }
        quad(first,2);
    }

    // Strands in the undercut fan out of the same layer of humus. Some
    // re-enter the lower bank, others end in the air and feed a drip.
    void fringe(const BankTree& tree,const Shelf& shelf) {
        const int groups=2+int(random()*4.f);
        for(int i=0;i<groups;++i){
            const float u=1.55f*((i+random())/groups-.5f);
            const vec2 d=shelf.down, across=left(d);
            const int hairs=2+int(random()*5.f);
            for(int j=0;j<hairs;++j){
                const auto rim=lip(shelf,u+.086f*(random()-.5f));
                if(rim.depth<.045f)continue;
                const vec2 foot=rim.p-.026f*d;
                const float taper=(j==0?.012f:.004f)+random()*.004f;
                const float curl=.14f*random()-.07f;
                const float end=(j==0?.38f:-.37f)*rim.depth;
                Point path[6];
                for(int m=0;m<6;++m) {
                    const float t=m*.2f;
                    const vec2 p=foot+d*(.059f*sinf(2.02f*t))+across*(curl*t+.009f*sinf(u*7.f+t*5.f+j));
                    path[m]={p,glm::mix(.72f*rim.depth,end,t*t),taper*(1.f-.88f*t)};
                }
                tube(path,4,tree.bark);
                if(!j && end>.027f){
                    drip(path[5].p,end,across);
                    drainage(path[5].p,d,.84f+.16f*random());
                }
            }
        }
    }
    // Weathered chips driven into pockets below the break. The bottom
    // ring is buried on all sides, even where the surface falls away.
    void scree(vec2 p,vec2 down,float r){
        constexpr int sides=6;
        const uint32_t first=uint32_t(vertices.size());
        const float yaw=random()*3.14f,wide=.55f+.31f*random();
        const vec2 axis=left(down)*cosf(yaw)+down*sinf(yaw);
        const float tone=random();
        const float rise=.38f+.55f*random();
        for(int i=0;i<=sides;++i){
            const float theta=float(i%sides)*6.2831853f/sides;
            const vec2 v=axis*cosf(theta)+left(axis)*sinf(theta)*wide;
            const float scale=1.f+.17f*cosf(3.f*theta+yaw);
            const vec2 profile[]={{1.f,-.81f},{.87f,.21f},{.52f,.66f},{0.f,.84f}};
            for(int j=0;j<4;++j){
                const vec2 q=p+v*(r*scale*profile[j].x);
                const float h=r*(rise*profile[j].y+.11f*dot((q-p)/r,down));
                vertices.push_back({xyz(q,h),{},xyz(v,float(j)*.5f),{tone,profile[j].y},-2.f});
                if(i && j)quad(first+uint32_t((i-1)*4+j-1),4);
            }
        }
        stamp(p,.10f+r*1.6f,{.25f,0.f,.68f,0.f});
    }
    void litter(const BankTree& tree){
        const vec2 d=tree.down,across=left(d);
        const float s=tree.size;
        const int clumps=2+int(4.f*random());
        for(int i=0;i<clumps;++i){
            vec2 p=tree.p+s*((.33f+1.49f*random())*d+(random()-.5f)*2.97f*across);
            const float scale=.47f+.53f*random();
            stamp(p,s*.76f,{.42f,0.f,.14f,0.f});
            const int chips=3+int(6.f*random());
            for(int j=0;j<chips;++j){
                const vec2 at=p+scale*((random()-.5f)*.71f*across+random()*.51f*d);
                const float r=scale*(.027f+.121f*random()*random());
                scree(at,d,r);
            }
            if(random()>.53f)continue;
            // A dropped branch lies mostly across the fall line.
            const float yaw=random()*1.57f-.78f;
            const vec2 along=across*cosf(yaw)+d*sinf(yaw);
            Point twig[6];
            for(int j=0;j<6;++j){
                const float t=j*.2f;
                twig[j]={p+scale*(along*t+d*(.09f*random()-.045f)),.009f,.016f*(1.f-.86f*t)};
            }
            tube(twig,4,tree.bark);
        }
    }

    void grow(const BankTree& tree) {
        seed=tree.seed;
        const vec2 p=tree.p, down=tree.down;
        const float s=tree.size;
        const float phase=random()*6.28f;
        const float exposed=tree.exposure;
        const Shelf shelf=exposed>.31f && s>.43f ? cut(tree,phase) : Shelf{};
        const bool eroded=shelf.rise>.042f;
        // A pocket of litter extends uphill to the next break in grade.
        // Leave interruptions in it where the bedrock breaches the soil.
        stamp(p,tree.radius*2.4f,{.8f,0.f,.88f,0.f});
        for(int i=0;i<12;++i){
            const vec2 q=p+s*((random()-.63f)*2.38f*down+(random()-.5f)*3.64f*left(down));
            stamp(q,s*(.43f+.78f*random()),{.42f+.54f*random(),0.f,.19f,0.f});
        }
        if(eroded)ledge(shelf);
        static const bool trace=GetEnvironmentVariableW(L"COAST_BANK_TRACE",nullptr,0)!=0;
        if(trace && eroded)cerr<<"SHELF "<<tree.index<<" centre "<<shelf.p.x<<" "<<shelf.p.y
                                <<" rise "<<shelf.rise<<" half-width "<<shelf.extent<<endl;
        const int roots=1+int(random()*1.65f+exposed*1.81f);
        const float fan=1.36f+random()*2.16f;
        const float aspect=(random()-.5f)*1.44f;
        for (int arm=0; arm<roots; ++arm) {
            const float a=aspect+fan*((arm+.58f*random()+.21f)/roots-.5f);
            const vec2 d=cosf(a)*down+sinf(a)*left(down), sideway=left(d);
            const float bend=random()-.5f;
            const float reach=s*(1.07f+1.26f*random()+.25f*exposed);
            const float girth=tree.radius*(.117f+.166f*random())*(arm==0?1.12f:.86f);
            const float sink=.38f+.43f*random();
            const float wane=phase+arm*3.71f;
            const float pocket=.055f+.081f*random();
            Point path[12];
            for (int k=0; k<12; ++k) {
                const float t=k/11.f;
                const float curve=bend*t+.077f*sinf(t*8.f+wane)+.034f*(random()-.5f);
                const vec2 q=p+d*(tree.radius*.32f+t*reach)+s*curve*min(1.f,t*6.f)*sideway;
                const float expose=glm::smoothstep(-.62f,.50f,cosf(a));
                // Continue the cambium vertically inside the collar, then
                // splay out into the slope. Vary shoulder height per arm.
                const float shoulder=tree.radius*(.72f+.39f*sinf(wane)+.14f*exposed);
                const float flare=1.f-glm::smoothstep(.14f,1.79f,length(q-p)/tree.radius);
                const float drop=height(p)-height(q);
                const float reveal=glm::smoothstep(.05f,.4f,drop);
                float body=.039f*sinf(13.f*t+wane)-.037f+.046f*reveal;
                if(eroded){
                    const float off=dot(q-shelf.p,down);
                    const float lateral=dot(q-shelf.p,left(down))/shelf.extent;
                    body+=shelf.rise/s*glm::smoothstep(-.42f,-.07f,off)*
                          (1.f-glm::smoothstep(.0f,.24f,off))*(1.f-glm::smoothstep(.46f,1.f,abs(lateral)));
                }
                const float lower=body-.09f*(1.f-expose)*glm::smoothstep(0.f,.35f,t)
                    -pocket*glm::smoothstep(.25f,.93f,cosf(11.f*t-wane))
                    -.24f*glm::smoothstep(sink-.24f,sink+.19f,t);
                const float top=glm::mix(lower,(shoulder+drop*.54f)/s,flare);
                const float bulge=.83f+1.16f*flare+.15f*sinf(wane+t*17.f);
                path[k]={q,s*top,girth*bulge*(1.f-.94f*t)*(.96f+random()*.08f)};
                if(top>-.09f)stamp(q,girth*2.7f+.14f,{.52f,0.f,.49f,0.f});
            }
            tube(path,13,tree.bark);
            switchDetail();
            const int forks=int(.9f+random()*2.45f);
            for(int branch=0;branch<forks;++branch){
                const auto& start=path[branch+3];
                Point fork[7];
                const float turn=(branch==1?-1.f:1.f)*(.27f+.44f*random());
                for(int k=0;k<7;++k){
                    const float t=k/6.f;
                    vec2 q=start.p+s*((.41f+.24f*branch)*t*d+(turn*t+.062f*sinf(8.f*t))*sideway);
                    const float y=start.y*(1.f-t*t)+s*(-.145f*t+.048f*sinf(t*10.f));
                    fork[k]={q,y,start.r*(.42f-.39f*t)};
                }
                tube(fork,4,tree.bark);
            }
            switchDetail();
        }
        switchDetail();
        if(eroded)fringe(tree,shelf);
        litter(tree);
        switchDetail();
    }
};
} // namespace

void Wild::Impl::loadBanks() {
    TextureDescriptor desc{};
    desc.size={side,side,2};
    desc.format=TextureFormat::RGBA8Unorm;
    desc.usage=TextureUsage::TextureBinding | TextureUsage::CopyDst;
    bankMap=device.CreateTexture(&desc);
    BindGroupEntry entry{};
    entry.binding=15;
    entry.textureView=bankMap.CreateView();
    BindGroupDescriptor g{};
    g.layout=bankLayout;
    g.entryCount=1;
    g.entries=&entry;
    bankGroup=device.CreateBindGroup(&g);
    static VertexAttribute a[5];
    for (int i=0;i<5;++i) {
        a[i].shaderLocation=i;
        a[i].format=i<3 ? VertexFormat::Float32x3 : i==3 ? VertexFormat::Float32x2 : VertexFormat::Float32;
        a[i].offset=i==4?44:12*i;
    }
    VertexBufferLayout vb{};
    vb.arrayStride=sizeof(RootVertex);
    vb.attributeCount=5;
    vb.attributes=a;
    auto layout=layoutOf({textureEntry(0,ShaderStage::Fragment),textureEntry(1,ShaderStage::Fragment)});
    rootGroup=groupOf(layout,{},{"bark","barkNormal"});
    auto code=shader({"sky","frame","light","road","relief","banks"});
    PipelineSpec s;
    s.buffers={vb};
    s.extra={layout};
    s.cull=CullMode::None;
    twin(rootMain,code,s);
    s.target=WildView::Near;
    s.fragment="fsDepth";
    pipeline(rootShadow,code,s);
}

void Wild::Impl::prepareBanks(FrameData& frame, const glm::dvec3& from) {
    auto& page=banks[viewer];
    const vec2 eye2(from.x,from.z);
    auto describe=[&] {frame.bank=vec4(page.centre-width*.5f,float(viewer),page.trees.empty()?0.f:1.f);};
    if (glm::all(glm::lessThan(glm::abs(page.centre-eye2),vec2(3.f)))) {
        describe();
        return;
    }
    // Whole texels in world space, hysteresis on the page boundary.
    page.centre=glm::round(eye2*.25f)*4.f;
    const auto& stand=woods[WildSurvey::Trees];
    const int cx=int(floor((eye2.x-land_.x0)/cellSize));
    const int cz=int(floor((eye2.y-land_.z0)/cellSize));
    vector<BankTree> selected;
    for(int z=max(0,cz-1);z<=min(cellsZ-1,cz+1);++z)
        for(int x=max(0,cx-1);x<=min(cellsX-1,cx+1);++x){
            const int cell=z*cellsX+x;
            for(uint32_t i=stand.start[cell];i<stand.start[cell+1];++i){
                const auto& tree=plants[i];
                const vec2 p(tree.p.x,tree.p.z);
                const vec2 d=p-page.centre;
                if(dot(d,d)>resident*resident || tree.p.y<3.)continue;
                if(p.x<land_.x0+10. || p.x>land_.x0+land_.w*land_.step-10. ||
                   p.y<land_.z0+10. || p.y>land_.z0+land_.h*land_.step-10.)continue;
                const auto id=tree.w&63u;
                const auto& k=kinds[id];
                const float h=k.info.w*k.tint.w*(.3f+1.7f*float((tree.w>>14u)&255u)/255.f);
                if(k.info.y>.5f || h<4.f)continue;
                auto gradient=[&](float step){
                    return vec2(land_.height(p.x-step,p.y)-land_.height(p.x+step,p.y),
                                land_.height(p.x,p.y-step)-land_.height(p.x,p.y+step))/(2.f*step);
                };
                const vec2 downhill=.58f*gradient(1.65f)+.42f*gradient(3.2f);
                const float grade=length(downhill);
                if(grade<.29f || grade>1.15f)continue;
                // The survey measures the actual trunk at 80 cm. A thin
                // spruce and a mature oak can have the very same height.
                const float radius=float(survey_.bodies.at(id).trunk)*h/k.info.w;
                const uint32_t seed=tree.w^(i*2654435761u);
                const float grain=float((seed*2246822519u)>>8)/16777216.f;
                const float local=length(gradient(.82f));
                // A tree standing on a shelf may have little local slope
                // even though the ground falls away just beyond its roots.
                const vec2 aspect=downhill/grade;
                const vec2 nearFoot=p+aspect*.55f, farFoot=p+aspect*1.95f;
                const float fall=float((land_.height(nearFoot.x,nearFoot.y)-land_.height(farFoot.x,farFoot.y))/1.4);
                const float scar=glm::smoothstep(.28f,.85f,max(.64f*grade+.36f*local,.86f*fall));
                const float age=glm::smoothstep(.067f,.23f,radius);
                const float exposure=glm::clamp(.69f*scar+.24f*age+.51f*(grain-.5f),0.f,1.f);
                const float size=min(1.07f,radius*(1.91f+1.2f*exposure+.51f*grain));
                static const bool trace=GetEnvironmentVariableW(L"COAST_BANK_TRACE",nullptr,0)!=0;
                if(trace && length(p-eye2)<21.f)
                    cerr<<"BANK "<<i<<" pos "<<p.x<<" "<<tree.p.y<<" "<<p.y<<" r "<<radius
                        <<" slope "<<grade<<" exposure "<<exposure<<" scale "<<size<<endl;
                if(radius<.084f || exposure<.21f || (exposure<.53f && grain<.34f && fall<.53f))continue;
                const vec2 axis=downhill/grade;
                const float over=float(land_.height(p.x,p.y)-land_.height(p.x+axis.x*size,p.y+axis.y*size));
                if(over<.12f*size)continue;
                selected.push_back({p,downhill/grade,size,radius,exposure,barkLayer[id],seed,i});
            }
        }
    // The canopy indices don't change when a tree is hit. Its root ball
    // stays in the ground. Only build the trees that enter the new page.
    unordered_map<uint32_t, RootMesh> keep;
    if(!selected.empty()){
        keep.reserve(selected.size());
        page.bed.assign(side*side,glm::u8vec4(0));
        const glm::ivec2 low((page.centre-width*.5f)*density);
        for (const auto& t:selected) {
            auto& draw=keep[t.index];
            auto it=page.trees.find(t.index);
            if(it!=page.trees.end()) draw=std::move(it->second);
            else {
                draw.centre=plants[t.index].p;
                draw.origin=glm::ivec2(glm::floor(t.p*density))-patch/2;
                BankBuilder mesh{land_,vec2(draw.origin)/density};
                mesh.bed.assign(patch*patch,glm::u8vec4(0));
                mesh.vertices.reserve(3200);
                mesh.indices.reserve(15000);
                mesh.grow(t);
                draw.mainCount=uint32_t(mesh.indices.size());
                mesh.indices.insert(mesh.indices.end(),mesh.fine.begin(),mesh.fine.end());
                draw.soil=std::move(mesh.bed);
                draw.vertices=buffer(mesh.vertices.size()*sizeof(RootVertex),BufferUsage::Vertex,mesh.vertices.data());
                draw.indices=buffer(mesh.indices.size()*sizeof(uint32_t),BufferUsage::Index,mesh.indices.data());
                draw.count=uint32_t(mesh.indices.size());
            }
            // Integer texel placement and a max union make a page switch
            // invisible, even where two sets of roots interlock.
            const auto at=draw.origin-low;
            const int a=max(0,-at.x), b=min(patch,side-at.x);
            for(int row=max(0,-at.y);row<min(patch,side-at.y);++row){
                const auto* source=draw.soil.data()+row*patch;
                auto* target=page.bed.data()+(at.y+row)*side;
                for(int j=a;j<b;++j) {
                    const auto& value=source[j];
                    if(value.x|value.y|value.z|value.w)target[j+at.x]=glm::max(target[j+at.x],value);
                }
            }
        }
        TexelCopyTextureInfo dst{};
        dst.texture=bankMap;
        dst.origin={0,0,uint32_t(viewer)};
        TexelCopyBufferLayout rows{};
        rows.bytesPerRow=side*4;
        rows.rowsPerImage=side;
        const Extent3D extent{side,side,1};
        queue.WriteTexture(&dst,page.bed.data(),side*side*4,&rows,&extent);
    }
    page.trees.swap(keep);
    describe();
}
void Wild::Impl::drawBanks(RenderPassEncoder& pass,WildView::Id id){
    const auto& page=banks[viewer];
    if (page.trees.empty() || (id!=WildView::Main && id!=WildView::Near))return;
    const bool shadow=id==WildView::Near;
    const uint32_t offset=stride*id;
    pass.SetPipeline(shadow?rootShadow:rootMain.get());
    pass.SetBindGroup(0,shadow?shadowGroup:frameGroup,1,&offset);
    pass.SetBindGroup(1,rootGroup);
    // Reject whole roots before running the terrain displacement shader.
    for(const auto& [id_,tree]:page.trees){
        const vec3 delta=tree.centre-vec3(view[id].lodEye);
        const float r2=dot(delta,delta);
        if(r2>88.f*88.f)continue;
        bool visible=true;
        for(const auto& p:view[id].planes)
            if(dot(p,vec4(tree.centre,1.f)) < -6.f){visible=false;break;}
        if(!visible)continue;
        pass.SetVertexBuffer(0,tree.vertices);
        pass.SetIndexBuffer(tree.indices,IndexFormat::Uint32);
        pass.DrawIndexed(r2<40.f*40.f ? tree.count : tree.mainCount);
    }
}
} // namespace coast
