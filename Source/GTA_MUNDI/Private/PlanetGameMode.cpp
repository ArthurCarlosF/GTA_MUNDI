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
#include "Engine/World.h"
#include "TimerManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformTime.h"
#include "HAL/FileManager.h"
APlanetGameMode::APlanetGameMode(){
 PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.bStartWithTickEnabled=false;
 DefaultPawnClass=APlanetCharacter::StaticClass();PlayerControllerClass=APlanetPlayerController::StaticClass();HUDClass=APlanetHUD::StaticClass();
 LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);
}
FVector APlanetGameMode::FromGeo(Planet::Geo G)const{
 auto P=Planet::enuToUnreal(LocalFrame->local(Earth.ecef(G)));return FVector(P.x,P.y,P.z)*100-FVector(GetWorld()->OriginLocation);
}
Planet::Geo APlanetGameMode::ToGeo(FVector P)const{
 P=(P+FVector(GetWorld()->OriginLocation))/100;return Earth.geographic(LocalFrame->absolute(Planet::unrealToEnu({P.X,P.Y,P.Z})));
}
FVector APlanetGameMode::GravityAt(FVector P)const{
 P=(P+FVector(GetWorld()->OriginLocation))/100;
 auto G=Planet::enuToUnreal(LocalFrame->localVector(Earth.gravity(LocalFrame->absolute(Planet::unrealToEnu({P.X,P.Y,P.Z})))));return FVector(G.x,G.y,G.z)*100;
}
void APlanetGameMode::StartPlay(){
 FString Text;TSharedPtr<FJsonObject> Config;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("start_location.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Config)&&Config.IsValid()){
  bool Configured=false;Config->TryGetBoolField(TEXT("configured"),Configured);
  if(Configured)StartGeo={Config->GetNumberField(TEXT("latitude")),Config->GetNumberField(TEXT("longitude")),Config->GetNumberField(TEXT("altitude_ellipsoid_m"))};
 }
 LocalFrame=MakeUnique<Planet::Frame>(Earth,StartGeo);
 auto Sun=GetWorld()->SpawnActor<ADirectionalLight>();if(auto Light=Sun->FindComponentByClass<UDirectionalLightComponent>()){Light->SetMobility(EComponentMobility::Movable);Light->SetIntensity(5);Light->SetAtmosphereSunLight(true);}Sun->SetActorRotation(FRotator(-48,-28,0));
 auto Sky=GetWorld()->SpawnActor<ASkyLight>();Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);Sky->GetLightComponent()->SetIntensity(1.3);GetWorld()->SpawnActor<ASkyAtmosphere>();
 GeoWorld=GetWorld()->SpawnActor<AGeoWorldActor>();bool Ready=GeoWorld->Initialize(this);
 if(!Ready)UE_LOG(LogTemp,Error,TEXT("Missing regional data: run python Tools/prepare_world.py"));
 Super::StartPlay();
 if(auto PC=GetWorld()->GetFirstPlayerController())if(auto Pawn=PC->GetPawn())Pawn->SetActorLocation(FVector(0,0,250));
 FVector CarPosition(600,0,220);double Yaw=0,Lat,Lon,H;
 if(Config.IsValid()&&Config->TryGetNumberField(TEXT("vehicle_latitude"),Lat)&&Config->TryGetNumberField(TEXT("vehicle_longitude"),Lon)&&Config->TryGetNumberField(TEXT("vehicle_altitude_ellipsoid_m"),H))CarPosition=FromGeo({Lat,Lon,H})+FVector(0,0,200);
 if(Config.IsValid())Config->TryGetNumberField(TEXT("vehicle_yaw_degrees"),Yaw);Yaw=-Yaw;
 Vehicle=GetWorld()->SpawnActor<APlanetVehicle>(CarPosition,FRotator(0,Yaw,0));
 if(auto PC=GetWorld()->GetFirstPlayerController()){PC->SetControlRotation(FRotator(-12,Yaw,0));if(auto Pawn=PC->GetPawn())Pawn->SetActorRotation(FRotator(0,Yaw,0));}
#if !UE_BUILD_SHIPPING
 if(FParse::Param(FCommandLine::Get(),TEXT("MeasurePerformance"))){FParse::Value(FCommandLine::Get(),TEXT("BenchmarkWarmup="),PerformanceWarmup);PerformanceWarmup=FMath::Max(8.f,PerformanceWarmup);PerformanceStart=PreviousFrame=FPlatformTime::Seconds();SetActorTickEnabled(true);}
 // Optional native QA capture; regular launches do not schedule screenshots or exit.
 float CaptureAfter=0,ExitAfter=0;
 if(FParse::Value(FCommandLine::Get(),TEXT("CaptureAfter="),CaptureAfter)&&CaptureAfter>0){
  // Automated captures must not inherit mouse movement from other desktop work.
  if(auto PC=GetWorld()->GetFirstPlayerController())PC->SetIgnoreLookInput(true);
  FTimerHandle CaptureTimer;GetWorld()->GetTimerManager().SetTimer(CaptureTimer,FTimerDelegate::CreateWeakLambda(this,[this](){if(auto PC=GetWorld()->GetFirstPlayerController())PC->ConsoleCommand(TEXT("HighResShot 1280x720"));}),CaptureAfter,false);
 }
 if(FParse::Value(FCommandLine::Get(),TEXT("ExitAfter="),ExitAfter)&&ExitAfter>0){
  FTimerHandle ExitTimer;GetWorld()->GetTimerManager().SetTimer(ExitTimer,FTimerDelegate::CreateWeakLambda(this,[](){FPlatformMisc::RequestExit(false);}),ExitAfter,false);
 }
#endif
}
void APlanetGameMode::Tick(float dt){
 Super::Tick(dt);if(PerformanceStart<=0)return;
 double Now=FPlatformTime::Seconds(),Elapsed=Now-PerformanceStart;
 if(PreviousFrame-PerformanceStart>=PerformanceWarmup&&PreviousFrame-PerformanceStart<PerformanceWarmup+22&&Now-PreviousFrame>0)FrameSeconds.Add(Now-PreviousFrame);PreviousFrame=Now;
 if(Elapsed<PerformanceWarmup+22||FrameSeconds.Num()==0)return;
 double Sum=0,Maximum=0;for(double Value:FrameSeconds){Sum+=Value;Maximum=FMath::Max(Maximum,Value);}FrameSeconds.Sort();
 TSharedRef<FJsonObject> Report=MakeShared<FJsonObject>();Report->SetStringField(TEXT("scope"),TEXT("Actual game process wall frame intervals, DirectX 11, after configurable wall-time warmup"));Report->SetNumberField(TEXT("warmup_seconds"),PerformanceWarmup);
 Report->SetNumberField(TEXT("sample_count"),FrameSeconds.Num());Report->SetNumberField(TEXT("average_fps"),FrameSeconds.Num()/Sum);Report->SetNumberField(TEXT("p95_frame_ms"),FrameSeconds[FMath::Min(FrameSeconds.Num()-1,int32(FrameSeconds.Num()*.95))]*1000);
 Report->SetNumberField(TEXT("max_frame_ms"),Maximum*1000);Report->SetNumberField(TEXT("process_physical_memory_mib"),FPlatformMemory::GetStats().UsedPhysical/(1024.*1024.));Report->SetNumberField(TEXT("loaded_tiles"),GeoWorld?GeoWorld->LoadedCount():0);
 FString Text;FJsonSerializer::Serialize(Report,TJsonWriterFactory<>::Create(&Text));FString Directory=FPaths::ProjectSavedDir()/TEXT("Diagnostics");IFileManager::Get().MakeDirectory(*Directory,true);FFileHelper::SaveStringToFile(Text,*(Directory/TEXT("runtime_benchmark.json")));
 SetActorTickEnabled(false);PerformanceStart=0;
}
