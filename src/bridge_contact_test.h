#pragma once
#include "bridge_contact.h"
// Exercise the public contact path at four interior points on each rendered
// triangle. Derive reference points by interpolation in 3D, independently of
// the horizontal point-location code used by the wheels.
static void checkBridgeContact(const Road& road) {
    const auto& mesh=road.world.wild.bridges;
    require(mesh && !mesh->faces.empty(), "No packed bridge decks");
    size_t total=0, misses=0, wrong=0, high=0, below=0, tubes=0, above=0;
    double error=0., worst=0., where=0., offset=0.;
    map<string,int> failures;
    for (const auto& t : mesh->faces) {
        require(t.road>=0 && t.road<int(road.ways.size()), "Bridge road ID");
        const auto& w=road.ways[t.road];
        for (int i=0;i<4;++i) {
            const double a=i==0?.94:i==3?1./3.:.03, b=i==1?.94:i==3?1./3.:.03, c=1.-a-b;
            const double x=t.a.x*a+t.b.x*b+t.c.x*c, z=t.a.z*a+t.b.z*b+t.c.z*c;
            const double y=t.a.y*a+t.b.y*b+t.c.y*c, s=w.base+t.a.s*a+t.b.s*b+t.c.s*c, u=t.a.u*a+t.b.u*b+t.c.u*c;
            double top=0.;
            Spot at{};
            ++total;
            if (!road.deck(x,z,y,top,&at)) {
                ++misses, ++failures[w.name];
                if (misses<=4) cerr << "  missing " << w.name << " at " << s-w.base << " across " << u << endl;
                continue;
            }
            if (&road.way(at.s)!=&w) ++wrong;
            const double gap=abs(top-y);
            error+=gap;
            if (gap>worst) worst=gap, where=s, offset=u;
            if (gap>.02) ++high, ++failures[w.name];
            BridgeContact::Hit hit{};
            if (mesh->query(x,z,y-2.,hit) && hit.y>y-1.4) ++below;
            if (t.tunnel) {
                ++tubes;
                if (mesh->query(x,z,y+6.5,hit) && abs(hit.y-y)<.1) ++above;
            }
        }
    }
    cerr << "Deck faces " << mesh->faces.size() << " probes " << total << " missing " << misses << " wrong road " << wrong
         << " above 2 cm " << high << " ceiling hits " << below << endl;
    cerr << "Contact error mm mean " << error*1000./max(size_t(1),total-misses) << " max " << worst*1000.
         << " at " << road.way(where).name << " " << where-road.way(where).base << " across " << offset << endl;
    for (const auto& [name,count] : failures) cerr << "  " << name << " bad samples " << count << endl;
    cerr << "Tunnel samples " << tubes << " mistaken roof contacts " << above << endl;
    require(!mesh->fittedTunnels || tubes>0, "Missing fitted tunnel floors");
    require(!misses && !wrong && !high && !below && !above, "Deck contact must follow the road mesh");
    cerr << "Deck contact passed" << endl;
}
