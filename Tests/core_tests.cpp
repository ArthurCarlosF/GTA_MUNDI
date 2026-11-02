#include "../Source/GTA_MUNDI/Public/PlanetCore/Geodesy.h"
#include <iostream>
#include <cstdlib>
using namespace Planet;
int checks=0;
void check(bool b,const char* name){++checks;if(!b){std::cerr<<"FAIL: "<<name<<"\n";std::exit(1);}}
int main(){
 Body b; auto p=b.ecef({0,0,0});check(std::abs(p.x-6378137)<1e-8&&p.y==0&&p.z==0,"equator ECEF");
 p=b.ecef({90,0,0});check(std::abs(p.z-6356752.314245)<1e-6,"polar reference");
 Frame f(b,{-19.9,-44.1,850});check(f.local(f.origin).norm()<1e-9,"origin");
 for(auto v:{Vec{1,2,3},Vec{1e6,-2e6,3e6},Vec{.001,.002,.003}})check((f.local(f.absolute(v))-v).norm()<2e-9,"double precision ENU roundtrip");
 auto g=b.gravity(f.origin);check(g.dot(f.origin)<0,"radial direction");check(std::abs(g.norm()-b.mu/std::pow(f.origin.norm(),2))<1e-12,"gravity magnitude");
 check(std::abs(b.gravity({2*b.a,0,0}).norm()/b.gravity({b.a,0,0}).norm()-.25)<1e-14,"altitude inverse square");
 check(std::abs(f.east.dot(f.up))<1e-14&&std::abs(f.north.dot(f.up))<1e-14,"orthogonal surface basis");
 auto localG=f.localVector(g);check((f.absolute(localG)-f.origin-g).norm()<1e-8,"gravity frame transform");
 auto a=tile({-.001,-.001,0});check(a.lat==-1&&a.lon==-1,"negative tile indices");
 check(tile({0.002,0.002,0})==Tile{1,1},"tile boundary");
 auto curve=f.local(b.ecef({-19.9,-44.099,850}));check(curve.z<0,"ellipsoid curvature");
 bool threw=false;try{b.ecef({91,0,0});}catch(const std::invalid_argument&){threw=true;}check(threw,"reject invalid latitude");
 std::cout<<checks<<" checks passed\n";
}
