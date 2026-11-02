#pragma once
#include <algorithm>
#include <cmath>
namespace Planet {
inline double clamp(double x,double a,double b){return std::max(a,std::min(b,x));}
inline double suspension(double compressionCm,double verticalCmPerSecond){return clamp(compressionCm*20000-verticalCmPerSecond*2200,0,1200000);}
struct TireForce {double forward,right;};
inline TireForce tire(double longitudinal,double lateral,double throttle,bool brake,double load,double dt,double mass){
 double limit=load*1.05,safeDt=std::max(dt,.008);
 double side=clamp(-lateral*mass/(4*safeDt),-limit,limit);
 double speedLimit=throttle<0?1000.:5000.;
 double engineScale=clamp(1-std::pow(longitudinal/speedLimit,2),0,1);
 double drive=throttle*220000*engineScale-longitudinal*12;
 if(brake||(throttle*longitudinal<0&&std::abs(longitudinal)>70))drive=-longitudinal*mass/(4*safeDt);
 // Friction circle bounds combined longitudinal and lateral grip.
 drive=clamp(drive,-limit,limit);double length=std::hypot(drive,side);
 if(length>limit&&length>0){drive*=limit/length;side*=limit/length;}
 return {drive,side};
}
}
