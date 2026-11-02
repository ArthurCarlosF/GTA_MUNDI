#pragma once
#include <cmath>
#include <stdexcept>
namespace Planet {
constexpr double Pi=3.14159265358979323846;
struct Vec { double x,y,z;
 Vec operator+(Vec b) const{return {x+b.x,y+b.y,z+b.z};}
 Vec operator-(Vec b) const{return {x-b.x,y-b.y,z-b.z};}
 Vec operator*(double s) const{return {x*s,y*s,z*s};}
 double dot(Vec b) const{return x*b.x+y*b.y+z*b.z;}
 double norm() const{return std::sqrt(dot(*this));}
};
struct Geo {double lat,lon,alt;};
// ENU is right-handed; Unreal uses East/South/Up for a left-handed scene.
inline Vec enuToUnreal(Vec v){return {v.x,-v.y,v.z};}
inline Vec unrealToEnu(Vec v){return {v.x,-v.y,v.z};}
struct Body {
 double a=6378137.0, inverseFlattening=298.257223563, mu=3.986004418e14;
 Vec ecef(Geo p) const {
  if(!std::isfinite(p.lat)||!std::isfinite(p.lon)||!std::isfinite(p.alt)||std::abs(p.lat)>90||std::abs(p.lon)>180) throw std::invalid_argument("Invalid geographic coordinate");
  double f=1/inverseFlattening,e2=f*(2-f),t=p.lat*Pi/180,l=p.lon*Pi/180;
  double n=a/std::sqrt(1-e2*std::sin(t)*std::sin(t));
  return {(n+p.alt)*std::cos(t)*std::cos(l),(n+p.alt)*std::cos(t)*std::sin(l),(n*(1-e2)+p.alt)*std::sin(t)};
 }
 Vec gravity(Vec p) const {double r=p.norm(); if(r<1) throw std::invalid_argument("Gravity undefined at center"); return p*(-mu/(r*r*r));}
 Geo geographic(Vec p) const {
  const double f=1/inverseFlattening,e2=f*(2-f),b=a*(1-f),rho=std::hypot(p.x,p.y);
  if(p.norm()<1)throw std::invalid_argument("Geographic coordinate undefined at center");
  if(rho<1e-8)return {p.z>0?90.:-90.,0.,std::abs(p.z)-b};
  double lat=std::atan2(p.z,rho*(1-e2)),alt=0;
  for(int i=0;i<12;++i){double s=std::sin(lat),n=a/std::sqrt(1-e2*s*s);alt=rho/std::cos(lat)-n;double next=std::atan2(p.z,rho*(1-e2*n/(n+alt)));if(std::abs(next-lat)<1e-15){lat=next;break;}lat=next;}
  double s=std::sin(lat);alt=rho/std::cos(lat)-a/std::sqrt(1-e2*s*s);
  return {lat*180/Pi,std::atan2(p.y,p.x)*180/Pi,alt};
 }
};
struct Frame {
 Vec origin,east,north,up;
 Frame(const Body& b, Geo g) : origin(b.ecef(g)) {
 double t=g.lat*Pi/180,l=g.lon*Pi/180;
 east={-std::sin(l),std::cos(l),0}; north={-std::sin(t)*std::cos(l),-std::sin(t)*std::sin(l),std::cos(t)}; up={std::cos(t)*std::cos(l),std::cos(t)*std::sin(l),std::sin(t)};
 }
 Vec localVector(Vec d) const {return {d.dot(east),d.dot(north),d.dot(up)};}
 Vec local(Vec p) const {return localVector(p-origin);}
 Vec absolute(Vec p) const {return origin+east*p.x+north*p.y+up*p.z;}
};
// Global latitude/longitude grid; independent of the floating local origin.
struct Tile {int lat,lon; bool operator==(Tile b)const{return lat==b.lat&&lon==b.lon;}};
inline Tile tile(Geo p,double degrees=0.002){return {int(std::floor(p.lat/degrees)),int(std::floor(p.lon/degrees))};}
}
