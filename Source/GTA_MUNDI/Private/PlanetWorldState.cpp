#include "PlanetWorldState.h"
#include "GeoWorldActor.h"
#include "Engine/World.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Net/UnrealNetwork.h"
APlanetWorldState::APlanetWorldState(){LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);}
void APlanetWorldState::BeginPlay(){InitializeWorld();Super::BeginPlay();}
void APlanetWorldState::InitializeWorld(){
 if(Initialized)return;Initialized=true;
 FString Text;TSharedPtr<FJsonObject> Config;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("start_location.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Config)&&Config.IsValid())
  StartGeo={Config->GetNumberField(TEXT("latitude")),Config->GetNumberField(TEXT("longitude")),Config->GetNumberField(TEXT("altitude_ellipsoid_m"))};
 LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);
 if(GetNetMode()!=NM_DedicatedServer){
  auto Sun=GetWorld()->SpawnActor<ADirectionalLight>();auto Light=Sun->FindComponentByClass<UDirectionalLightComponent>();Light->SetMobility(EComponentMobility::Movable);Light->SetIntensity(5);Light->SetAtmosphereSunLight(true);Sun->SetActorRotation(FRotator(-48,-28,0));
  auto Sky=GetWorld()->SpawnActor<ASkyLight>();Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);Sky->GetLightComponent()->SetIntensity(1.3);GetWorld()->SpawnActor<ASkyAtmosphere>();
 }
 GeoWorld=GetWorld()->SpawnActor<AGeoWorldActor>();
 if(!GeoWorld->Initialize(this))UE_LOG(LogTemp,Error,TEXT("Missing regional data"));
 OnRep_Removed();
}
FVector APlanetWorldState::FromGeo(Planet::Geo G)const{auto P=Planet::enuToUnreal(LocalFrame->local(Earth.ecef(G)));return FVector(P.x,P.y,P.z)*100-FVector(GetWorld()->OriginLocation);}
Planet::Geo APlanetWorldState::ToGeo(FVector P)const{P=(P+FVector(GetWorld()->OriginLocation))/100;return Earth.geographic(LocalFrame->absolute(Planet::unrealToEnu({P.X,P.Y,P.Z})));}
FVector APlanetWorldState::GravityAt(FVector P)const{P=(P+FVector(GetWorld()->OriginLocation))/100;auto G=Planet::enuToUnreal(LocalFrame->localVector(Earth.gravity(LocalFrame->absolute(Planet::unrealToEnu({P.X,P.Y,P.Z})))));return FVector(G.x,G.y,G.z)*100;}
void APlanetWorldState::RecordRemoval(const FString& Id){if(!HasAuthority())return;RemovedBuildingIds.AddUnique(Id);ForceNetUpdate();}
void APlanetWorldState::OnRep_Removed(){if(GeoWorld)GeoWorld->ApplyRemoved(RemovedBuildingIds);}
void APlanetWorldState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps)const{Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(APlanetWorldState,RemovedBuildingIds);}
