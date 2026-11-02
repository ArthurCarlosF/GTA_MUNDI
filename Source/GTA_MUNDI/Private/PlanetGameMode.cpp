#include "PlanetGameMode.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "PlanetPlayerController.h"
#include "PlanetHUD.h"
#include "GeoWorldActor.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "GameFramework/PlayerController.h"
APlanetGameMode::APlanetGameMode(){
 DefaultPawnClass=APlanetCharacter::StaticClass();PlayerControllerClass=APlanetPlayerController::StaticClass();HUDClass=APlanetHUD::StaticClass();
 LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);
}
FVector APlanetGameMode::FromGeo(Planet::Geo G)const{
 auto P=LocalFrame->local(Earth.ecef(G));return FVector(P.x,P.y,P.z)*100-FVector(GetWorld()->OriginLocation);
}
Planet::Geo APlanetGameMode::ToGeo(FVector P)const{
 P=(P+FVector(GetWorld()->OriginLocation))/100;return Earth.geographic(LocalFrame->absolute({P.X,P.Y,P.Z}));
}
FVector APlanetGameMode::GravityAt(FVector P)const{
 P=(P+FVector(GetWorld()->OriginLocation))/100;
 auto G=LocalFrame->localVector(Earth.gravity(LocalFrame->absolute({P.X,P.Y,P.Z})));return FVector(G.x,G.y,G.z)*100;
}
void APlanetGameMode::StartPlay(){
 FString Text;TSharedPtr<FJsonObject> Config;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("start_location.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Config)&&Config.IsValid()){
  bool Configured=false;Config->TryGetBoolField(TEXT("configured"),Configured);
  if(Configured)StartGeo={Config->GetNumberField(TEXT("latitude")),Config->GetNumberField(TEXT("longitude")),Config->GetNumberField(TEXT("altitude_ellipsoid_m"))};
 }
 LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);
 auto Sun=GetWorld()->SpawnActor<ADirectionalLight>();Sun->SetActorRotation(FRotator(-48,-28,0));if(auto Light=Sun->FindComponentByClass<UDirectionalLightComponent>()){Light->SetIntensity(5);Light->bAtmosphereSunLight=true;}
 auto Sky=GetWorld()->SpawnActor<ASkyLight>();Sky->GetLightComponent()->SetIntensity(1.3);GetWorld()->SpawnActor<ASkyAtmosphere>();
 GeoWorld=GetWorld()->SpawnActor<AGeoWorldActor>();bool Ready=GeoWorld->Initialize(this);
 if(!Ready)UE_LOG(LogTemp,Error,TEXT("Missing regional data: run python Tools/prepare_world.py"));
 Super::StartPlay();
 if(auto PC=GetWorld()->GetFirstPlayerController())if(auto Pawn=PC->GetPawn())Pawn->SetActorLocation(FVector(0,0,250));
 FVector CarPosition(600,0,220);double Yaw=0,Lat,Lon,H;
 if(Config.IsValid()&&Config->TryGetNumberField(TEXT("vehicle_latitude"),Lat)&&Config->TryGetNumberField(TEXT("vehicle_longitude"),Lon)&&Config->TryGetNumberField(TEXT("vehicle_altitude_ellipsoid_m"),H))CarPosition=FromGeo({Lat,Lon,H})+FVector(0,0,200);
 if(Config.IsValid())Config->TryGetNumberField(TEXT("vehicle_yaw_degrees"),Yaw);
 Vehicle=GetWorld()->SpawnActor<APlanetVehicle>(CarPosition,FRotator(0,Yaw,0));
}
