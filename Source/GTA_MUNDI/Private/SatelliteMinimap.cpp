#include "SatelliteMinimap.h"
#include "PlanetCore/Minimap.h"
#include "HttpModule.h"
#include "Interfaces/IHttpResponse.h"
#include "IImageWrapperModule.h"
#include "IImageWrapper.h"
#include "ImageUtils.h"
#include "Engine/Texture2D.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"

FString USatelliteMinimap::TileURL(int32 Source,int32 X,int32 Y) {
 if(Source==1)return FString::Printf(TEXT("https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/Hosted/Imagem_2023/MapServer/tile/17/%d/%d"),Y,X);
 const auto B=Planet::Minimap::bounds(X,Y);
 return FString::Printf(TEXT("https://geoservicos.pbh.gov.br/ortofoto/ORTOFOTO/wms?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=Ortofoto2015&STYLES=&FORMAT=image/png&TRANSPARENT=TRUE&SRS=EPSG:3857&WIDTH=256&HEIGHT=256&BBOX=%.8f,%.8f,%.8f,%.8f"),B.west,B.south,B.east,B.north);
}

bool USatelliteMinimap::HasCoverage(int32 Source,int32 X,int32 Y) {
 const double West=double(X)/double(1<<17)*360.-180.,East=double(X+1)/double(1<<17)*360.-180.;
 const double North=Planet::Minimap::latitudeAt(Y),South=Planet::Minimap::latitudeAt(Y+1);
 if(Source==1)return East>=-44.1672226721164&&West<=-44.0011728405203&&North>=-19.9889173239787&&South<=-19.7927589087926;
 return East>=-44.06836149372675&&West<=-43.848598069581854&&North>=-20.065478901746157&&South<=-19.766039796878882;
}

UTexture2D* USatelliteMinimap::Tile(int32 Source,int32 X,int32 Y) {
 if(Y<0||Y>=(1<<17)||Source<0||Source>1)return nullptr;
 X=(X%(1<<17)+(1<<17))%(1<<17);
 if(!HasCoverage(Source,X,Y))return nullptr;
 const FString Key=FString::Printf(TEXT("%d/%d/%d"),Source,X,Y);
 const double Now=FPlatformTime::Seconds();
 auto& Entry=Entries.FindOrAdd(Key);Entry.Used=Now;
 if(auto Image=Images.Find(Key))return *Image;
 if(Requests.Num()<4&&!Requests.Contains(Key)&&Now>=Entry.RetryAfter&&!FParse::Param(FCommandLine::Get(),TEXT("NoMinimapNetwork")))Request(Key,Source,X,Y);
 Trim();return nullptr;
}

void USatelliteMinimap::Request(const FString& Key,int32 Source,int32 X,int32 Y) {
 auto Request=FHttpModule::Get().CreateRequest();
 Request->SetURL(TileURL(Source,X,Y));Request->SetVerb(TEXT("GET"));Request->SetTimeout(20.f);
 Request->SetHeader(TEXT("User-Agent"),TEXT("GTA-MUNDI/1.0 geographic-map-client"));
 Request->SetHeader(TEXT("Accept"),TEXT("image/png,image/jpeg"));
 const TWeakObjectPtr<USatelliteMinimap> Weak(this);
 Request->OnProcessRequestComplete().BindLambda([Weak,Key](FHttpRequestPtr InRequest,FHttpResponsePtr Response,bool Connected){
  auto Self=Weak.Get();if(!Self)return;Self->Requests.Remove(Key);
  auto& Entry=Self->Entries.FindOrAdd(Key);Entry.RetryAfter=FPlatformTime::Seconds()+60.;
  if(!Connected||!Response.IsValid()||Response->GetResponseCode()!=200||Response->GetContent().Num()>1024*1024)return;
  const auto& Bytes=Response->GetContent();
  auto& Module=FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
  const auto Format=Module.DetectImageFormat(Bytes.GetData(),Bytes.Num());if(Format==EImageFormat::Invalid)return;
  auto Wrapper=Module.CreateImageWrapper(Format);
  if(!Wrapper.IsValid()||!Wrapper->SetCompressed(Bytes.GetData(),Bytes.Num())||Wrapper->GetWidth()!=256||Wrapper->GetHeight()!=256)return;
  TArray64<uint8> Pixels;
  if(!Wrapper->GetRaw(ERGBFormat::BGRA,8,Pixels))return;
  bool HasPixels=false;for(int64 Index=3;Index<Pixels.Num();Index+=4)if(Pixels[Index]>0){HasPixels=true;break;}
  // Transparent WMS nodata is not a loaded aerial photo.
  if(!HasPixels){Entry.RetryAfter=FPlatformTime::Seconds()+3600.;return;}
  if(auto Image=FImageUtils::ImportBufferAsTexture2D(Bytes)) {
   Self->Images.Add(Key,Image);++Self->Successes;Self->Trim();
   UE_LOG(LogTemp,Display,TEXT("Minimap aerial tile ready: %s (%d pixels)"),*Key,Image->GetSizeX());
  }
 });
 Requests.Add(Key,Request);
 if(!Request->ProcessRequest()){Requests.Remove(Key);Entries.FindChecked(Key).RetryAfter=FPlatformTime::Seconds()+60.;}
}

void USatelliteMinimap::Trim() {
 while(Entries.Num()>128||Images.Num()>64) {
  FString Oldest;double Used=DBL_MAX;
  for(const auto& Pair:Entries)if(!Requests.Contains(Pair.Key)&&Pair.Value.Used<Used&&(Images.Num()<=64||Images.Contains(Pair.Key))){Oldest=Pair.Key;Used=Pair.Value.Used;}
  if(Oldest.IsEmpty())break;
  Images.Remove(Oldest);Entries.Remove(Oldest);
 }
}

void USatelliteMinimap::BeginDestroy() {
 for(auto& Pair:Requests){Pair.Value->OnProcessRequestComplete().Unbind();Pair.Value->CancelRequest();}
 Requests.Empty();Super::BeginDestroy();
}
