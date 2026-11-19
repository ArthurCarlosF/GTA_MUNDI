#pragma once
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace Planet::Minimap {
constexpr double Pi=3.14159265358979323846;
constexpr double Radius=6378137.;
constexpr int Zoom=17;
constexpr int TilePixels=256;
struct Position {double x,y;};
struct Bounds {double west,south,east,north;};
inline Position project(double latitude,double longitude,int zoom=Zoom) {
 if(!std::isfinite(latitude)||!std::isfinite(longitude)||zoom<0||zoom>22)
  throw std::invalid_argument("Invalid minimap coordinates or zoom");
 const double n=double(1<<zoom),lat=std::clamp(latitude,-85.0511287798066,85.0511287798066)*Pi/180.;
 const double lon=longitude-360.*std::floor((longitude+180.)/360.);
 return {(lon+180.)/360.*n,std::clamp((1.-std::asinh(std::tan(lat))/Pi)*.5*n,0.,n-1e-9)};
}
inline Bounds bounds(int x,int y,int zoom=Zoom) {
 const double span=2.*Pi*Radius/double(1<<zoom);
 return {x*span-Pi*Radius,Pi*Radius-(y+1)*span,(x+1)*span-Pi*Radius,Pi*Radius-y*span};
}
inline double latitudeAt(double row,int zoom=Zoom) {
 return std::atan(std::sinh(Pi*(1.-2.*row/double(1<<zoom))))*180./Pi;
}
inline double metersPerPixel(double latitude,int zoom=Zoom) {
 return 2.*Pi*Radius*std::cos(latitude*Pi/180.)/(TilePixels*double(1<<zoom));
}
}
