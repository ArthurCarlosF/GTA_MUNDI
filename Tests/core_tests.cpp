#include "../Source/GTA_MUNDI/Public/PlanetCore/Geodesy.h"
#include "../Source/GTA_MUNDI/Public/PlanetCore/VehicleForces.h"
#include "../Source/GTA_MUNDI/Public/PlanetCore/Minimap.h"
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
 for(double lat:{-89.9,-45.,0.,19.,89.9})for(double lon:{-179.,-44.,0.,120.})for(double alt:{-100.,850.,1e7}){
  Geo expected{lat,lon,alt};auto actual=b.geographic(b.ecef(expected));
  check(std::abs(actual.lat-lat)<1e-9&&std::abs(actual.lon-lon)<1e-9&&std::abs(actual.alt-alt)<1e-5,"geographic inverse over planet and orbit altitudes");
 }
 auto pole=b.geographic({0,0,6356752.314245});check(pole.lat==90&&std::abs(pole.alt)<1e-6,"inverse exact pole");
 Vec object{4000,5000,6},shift{2000,3000,0};auto before=f.absolute(object),after=f.absolute((object-shift)+shift);check((before-after).norm()<1e-10,"floating origin preserves ECEF");
 Frame adjacent(b,{-19.9,-44.095,850});auto seam=b.ecef({-19.9,-44.0975,850});check((f.absolute(f.local(seam))-adjacent.absolute(adjacent.local(seam))).norm()<1e-8,"neighbor frames meet in ECEF");
 check(std::abs(suspension(1200*980./4/20000,0)*4-1200*980)<1e-8,"static suspension supports chassis mass");
 check(suspension(-10,0)==0,"suspension never pulls into road");
 check(suspension(10,100)<suspension(10,0),"suspension damps upward motion");
 auto accelerate=tire(0,0,1,false,300000,.016,1200);check(accelerate.forward>0,"forward throttle");
 auto reverse=tire(0,0,-1,false,300000,.016,1200);check(reverse.forward<0,"reverse throttle");
 auto braking=tire(1000,500,-1,true,300000,.016,1200);check(braking.forward<0&&braking.right<0,"braking and lateral resistance oppose velocity");
 check(std::hypot(braking.forward,braking.right)<=300000*1.05+1e-8,"tire friction circle");
 auto airborne=tire(100,100,1,false,0,.016,1200);check(airborne.forward==0&&airborne.right==0,"no tire grip without ground contact");
 check(tire(5000,0,1,false,300000,.016,1200).forward<0,"engine does not accelerate beyond forward speed limit");
 check(tire(-1000,0,-1,false,300000,.016,1200).forward>0,"reverse speed limit");
 check(enuToUnreal({0,1,0}).y==-1,"geographic north maps to Unreal negative Y");
 check((unrealToEnu(enuToUnreal({123.,-456.,789.}))-Vec{123.,-456.,789.}).norm()<1e-12,"scene handedness roundtrip");
 auto mapOrigin=Minimap::project(0,0);check(mapOrigin.x==65536&&mapOrigin.y==65536,"Mercator equator and prime meridian");
 auto mapSpawn=Minimap::project(-19.97414126328992,-44.0440260662731);
 check(std::abs(mapSpawn.x-49500.05948733737)<1e-9&&std::abs(mapSpawn.y-72960.30699831521)<1e-9,"actual spawn agrees with independent PROJ EPSG3857");
 check(std::abs(Minimap::metersPerPixel(-19.97414126328992)-1.1224859840863661)<1e-12,"ground scale compensates for Mercator latitude distortion");
 check(Minimap::project(-19.973,-44.044).y<mapSpawn.y,"geographic north appears above player");
 check(Minimap::project(-19.974,-44.043).x>mapSpawn.x,"geographic east appears right of player");
 auto tileBounds=Minimap::bounds(49500,72960);check(tileBounds.west<-4902958.554183189&&tileBounds.east>-4902958.554183189&&tileBounds.south<-2269967.856112209&&tileBounds.north>-2269967.856112209,"requested image bounding box contains exact spawn");
 check(std::abs(tileBounds.east-Minimap::bounds(49501,72960).west)<1e-9,"adjacent imagery columns share exact edge");
 check(std::abs(tileBounds.south-Minimap::bounds(49500,72961).north)<1e-9,"adjacent imagery rows share exact edge");
 check(Minimap::project(0,180).x==Minimap::project(0,-180).x,"map wraps international date line");
 check(std::isfinite(Minimap::project(90,0).y)&&Minimap::project(90,0).y>=0,"map projection safely clamps poles");
 threw=false;try{Minimap::project(NAN,0);}catch(const std::invalid_argument&){threw=true;}check(threw,"nonfinite map position rejected");
 // Moving one tile must translate the background continuously, without resetting UVs.
 const double boundaryLon=double(49501)/double(1<<17)*360.-180.;
 auto westOfEdge=Minimap::project(-19.974,boundaryLon-1e-8),eastOfEdge=Minimap::project(-19.974,boundaryLon+1e-8);
 check(eastOfEdge.x>westOfEdge.x&&eastOfEdge.x-westOfEdge.x<1e-5,"map scrolling stays continuous across tile boundary");
 std::cout<<checks<<" checks passed\n";
}
