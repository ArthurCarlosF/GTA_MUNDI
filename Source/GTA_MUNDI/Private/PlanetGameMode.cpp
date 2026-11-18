#include "PlanetGameMode.h"
#include "PlanetCharacter.h"
#include "PlanetProtagonist.h"
#include "PlanetVehicle.h"
#include "PlanetPlayerController.h"
#include "PlanetHUD.h"
#include "PlanetWorldState.h"
#include "PlanetPedestrian.h"
#include "PlanetLogin.h"
#include "Engine/NetConnection.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/PlayerState.h"
#include "Misc/DateTime.h"
#include "GeoWorldActor.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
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
 DefaultPawnClass=APlanetProtagonist::StaticClass();PlayerControllerClass=APlanetPlayerController::StaticClass();HUDClass=APlanetHUD::StaticClass();
 GameStateClass=APlanetWorldState::StaticClass();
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
 auto State=GetGameState<APlanetWorldState>();State->InitializeWorld();GeoWorld=State->GeoWorld;bool Ready=GeoWorld!=nullptr;
 if(!Ready)UE_LOG(LogTemp,Error,TEXT("Missing regional data: run python Tools/prepare_world.py"));
 Super::StartPlay();
 if(auto PC=GetWorld()->GetFirstPlayerController())if(auto Pawn=PC->GetPawn())Pawn->SetActorLocation(FVector(0,0,250));
 FVector CarPosition(600,0,220);double Yaw=0,Lat,Lon,H;
 if(Config.IsValid()&&Config->TryGetNumberField(TEXT("vehicle_latitude"),Lat)&&Config->TryGetNumberField(TEXT("vehicle_longitude"),Lon)&&Config->TryGetNumberField(TEXT("vehicle_altitude_ellipsoid_m"),H))CarPosition=FromGeo({Lat,Lon,H})+FVector(0,0,200);
 if(Config.IsValid())Config->TryGetNumberField(TEXT("vehicle_yaw_degrees"),Yaw);Yaw=-Yaw;
 SpawnYaw=float(Yaw);
 Vehicle=GetWorld()->SpawnActor<APlanetVehicle>(CarPosition,FRotator(0,Yaw,0));
 FTimerHandle NPCTimer;GetWorld()->GetTimerManager().SetTimer(NPCTimer,this,&APlanetGameMode::SpawnPedestrians,5,false);
 if(auto PC=GetWorld()->GetFirstPlayerController()){PC->SetControlRotation(FRotator(-12,Yaw,0));if(auto Pawn=PC->GetPawn())Pawn->SetActorRotation(FRotator(0,Yaw,0));}
#if !UE_BUILD_SHIPPING
 if(FParse::Param(FCommandLine::Get(),TEXT("MeasurePerformance"))){FParse::Value(FCommandLine::Get(),TEXT("BenchmarkWarmup="),PerformanceWarmup);PerformanceWarmup=FMath::Max(8.f,PerformanceWarmup);PerformanceStart=PreviousFrame=FPlatformTime::Seconds();SetActorTickEnabled(true);}
 // Optional native QA capture; regular launches do not schedule screenshots or exit.
 float CaptureAfter=0,ExitAfter=0;
 if(FParse::Value(FCommandLine::Get(),TEXT("CaptureAfter="),CaptureAfter)&&CaptureAfter>0){
  // Automated captures must not inherit mouse movement from other desktop work.
  if(auto PC=GetWorld()->GetFirstPlayerController())PC->SetIgnoreLookInput(true);
  FString CharacterView;
  if(FParse::Value(FCommandLine::Get(),TEXT("CharacterView="),CharacterView)) {
   FTimerHandle PortraitTimer;
   GetWorld()->GetTimerManager().SetTimer(PortraitTimer,FTimerDelegate::CreateWeakLambda(this,[this,CharacterView](){
    auto PC=GetWorld()->GetFirstPlayerController();auto Pawn=PC?PC->GetPawn():nullptr;
    if(!Pawn)return;
    const bool Face=CharacterView.Equals(TEXT("Face"),ESearchCase::IgnoreCase);
    const FVector Up=Pawn->GetActorUpVector(),Forward=Pawn->GetActorForwardVector();
    const FVector Target=Pawn->GetActorLocation()+Up*(Face?65.:0.);
    const FVector Eye=Target+Forward*(Face?140.:350.);
    if(auto View=GetWorld()->SpawnActor<ACameraActor>(Eye,FRotationMatrix::MakeFromXZ(Target-Eye,Up).Rotator())) {
     View->GetCameraComponent()->SetFieldOfView(Face?38.f:65.f);
     PC->SetViewTarget(View);
    }
   }),FMath::Max(1.f,CaptureAfter-2.f),false);
  }
  FTimerHandle CaptureTimer;GetWorld()->GetTimerManager().SetTimer(CaptureTimer,FTimerDelegate::CreateWeakLambda(this,[this](){if(auto PC=GetWorld()->GetFirstPlayerController())PC->ConsoleCommand(TEXT("HighResShot 1280x720"));}),CaptureAfter,false);
 }
 if(FParse::Value(FCommandLine::Get(),TEXT("ExitAfter="),ExitAfter)&&ExitAfter>0){
  FTimerHandle ExitTimer;GetWorld()->GetTimerManager().SetTimer(ExitTimer,FTimerDelegate::CreateWeakLambda(this,[](){FPlatformMisc::RequestExit(false);}),ExitAfter,false);
 }
#endif
}
void APlanetGameMode::SpawnPedestrians(){
 FString RoutesText;TSharedPtr<FJsonObject> Routes;
 if(!FFileHelper::LoadFileToString(RoutesText,*(FPaths::ProjectDir()/TEXT("Data/generated/npc_routes.json")))||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(RoutesText),Routes)||!Routes.IsValid())return;
 int32 Seed=0;for(const auto& Entry:Routes->GetArrayField(TEXT("routes"))){
  TArray<FVector> Points;for(const auto& Point:Entry->AsObject()->GetArrayField(TEXT("points"))){auto Values=Point->AsArray();Points.Add(FromGeo({Values[0]->AsNumber(),Values[1]->AsNumber(),Values[2]->AsNumber()}));}
  if(Points.Num()<2)continue;FHitResult Floor;FCollisionQueryParams Params(SCENE_QUERY_STAT(PedestrianSpawn),false);
  FVector Spawn=Points[0];if(!GetWorld()->LineTraceSingleByChannel(Floor,Spawn+FVector(0,0,500),Spawn-FVector(0,0,1200),ECC_Visibility,Params)||Floor.ImpactNormal.Z<.6)continue;
  FActorSpawnParameters SpawnParams;SpawnParams.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
  if(auto NPC=GetWorld()->SpawnActor<APlanetPedestrian>(Floor.ImpactPoint+FVector(0,0,110),FRotator::ZeroRotator,SpawnParams))NPC->SetRoute(Points,++Seed);
  if(Seed>=8)break;
 }
 UE_LOG(LogTemp,Display,TEXT("Spawned %d mapped-route pedestrians"),Seed);
}
void APlanetGameMode::PreLogin(const FString& Options,const FString& Address,const FUniqueNetIdRepl& UniqueId,FString& ErrorMessage){
 Super::PreLogin(Options,Address,UniqueId,ErrorMessage);if(!ErrorMessage.IsEmpty())return;
 if(GetNetMode()==NM_Standalone)return;
 TArray<FString> Expired;for(const auto& Pending:PendingUntil)if(Pending.Value<FPlatformTime::Seconds())Expired.Add(Pending.Key);for(const FString& Key:Expired){PendingUntil.Remove(Key);PendingLogins.Remove(Key);}
 if(GetNumPlayers()>=8){ErrorMessage=TEXT("Servidor cheio (8 jogadores).");return;}
 FString Ticket=UGameplayStatics::ParseOption(Options,TEXT("LoginId")),Proof=UGameplayStatics::ParseOption(Options,TEXT("Ticket")),Path;PlanetLogin::FTicket Data;
 if(Ticket.IsEmpty())Ticket=UGameplayStatics::ParseOption(Options,TEXT("EncryptionToken"));
 if(!PlanetLogin::ReadTicket(Ticket,Data,Path)||!PlanetLogin::MatchesProof(Proof,Data.Proof)){ErrorMessage=TEXT("Acesso expirado, invalido ou ja utilizado.");return;}
 const FString& Name=Data.Name;
 if(auto State=GetGameState<APlanetWorldState>())for(auto Player:State->PlayerArray)if(Player&&Player->GetPlayerName()==Name){ErrorMessage=TEXT("Esta conta ja esta conectada.");return;}
 if(PendingLogins.Num()>=32||PendingLogins.FindKey(Name)){ErrorMessage=TEXT("Acesso em andamento. Tente novamente.");return;}
 if(!IFileManager::Get().Delete(*Path,false,true,true)){ErrorMessage=TEXT("Nao foi possivel confirmar acesso.");return;}
 PendingLogins.Add(Ticket,Name);
 PendingUntil.Add(Ticket,FPlatformTime::Seconds()+300);
}
APlayerController* APlanetGameMode::Login(UPlayer* NewPlayer,ENetRole InRemoteRole,const FString& Portal,const FString& Options,const FUniqueNetIdRepl& UniqueId,FString& ErrorMessage){
 if(GetNetMode()!=NM_Standalone){auto Connection=Cast<UNetConnection>(NewPlayer);if(!Connection||!Connection->IsEncryptionEnabled()){ErrorMessage=TEXT("Conexao criptografada obrigatoria.");return nullptr;}}
 return Super::Login(NewPlayer,InRemoteRole,Portal,Options,UniqueId,ErrorMessage);
}
FString APlanetGameMode::InitNewPlayer(APlayerController* PC,const FUniqueNetIdRepl& UniqueId,const FString& Options,const FString& Portal){
 FString Ticket=UGameplayStatics::ParseOption(Options,TEXT("LoginId")),Name;
 if(Ticket.IsEmpty())Ticket=UGameplayStatics::ParseOption(Options,TEXT("EncryptionToken"));
 if(GetNetMode()!=NM_Standalone){auto Until=PendingUntil.Find(Ticket);if(!Until||*Until<FPlatformTime::Seconds()||!PendingLogins.RemoveAndCopyValue(Ticket,Name))return TEXT("Entre novamente pela tela de login.");}
 FString Error=Super::InitNewPlayer(PC,UniqueId,Options,Portal);if(!Error.IsEmpty())return Error;
 if(!Name.IsEmpty()&&PC->PlayerState)PC->PlayerState->SetPlayerName(Name);
 PendingUntil.Remove(Ticket);
 return Error;
}
void APlanetGameMode::RestartPlayer(AController* NewPlayer){
 Super::RestartPlayer(NewPlayer);if(auto Pawn=NewPlayer?NewPlayer->GetPawn():nullptr){
  int32 Index=FMath::Max(0,GetNumPlayers()-1);Pawn->SetActorLocation(FVector((Index%2)*130,(Index/2)*130,250));Pawn->SetActorRotation(FRotator(0,SpawnYaw,0));
  if(auto PC=Cast<APlayerController>(NewPlayer))PC->ClientSetRotation(FRotator(-12,SpawnYaw,0),true);
 }
}
void APlanetGameMode::Logout(AController* Exiting){if(auto Car=Cast<APlanetVehicle>(Exiting?Exiting->GetPawn():nullptr))Car->ReleaseForDisconnect();Super::Logout(Exiting);}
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
