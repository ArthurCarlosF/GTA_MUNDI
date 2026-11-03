#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "ProceduralMeshComponent.h"
#include "GeoWorldActor.h"
#include "PlanetWorldState.h"

class FWorldSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase& Test;
 const double Started=FPlatformTime::Seconds();
 TWeakObjectPtr<UWorld> FirstWorld;
 TWeakObjectPtr<AActor> FirstTile;
 FString RemovedId;
 FVector TileCenter=FVector::ZeroVector;
 FIntVector FirstOrigin=FIntVector::ZeroValue;
 int32 Phase=0;

public:
 explicit FWorldSmokeCommand(FAutomationTestBase& InTest):Test(InTest){}

 bool Update() override {
  if(FPlatformTime::Seconds()-Started>150) {
   Test.AddError(FString::Printf(TEXT("World smoke timed out in phase %d"),Phase));
   return true;
  }

  UWorld* World=nullptr;
  for(const FWorldContext& Context:GEngine->GetWorldContexts()) {
   UWorld* Candidate=Context.World();
   if(Candidate&&Candidate->IsGameWorld()&&Candidate->GetNetMode()==NM_Standalone) {
    World=Candidate;
    break;
   }
  }
  if(!World)return false;
  APlanetWorldState* State=World->GetGameState<APlanetWorldState>();
  if(!State||!State->GeoWorld||State->GeoWorld->LoadedCount()==0)return false;

  if(Phase==0) {
   APlayerController* Controller=World->GetFirstPlayerController();
   APawn* Pawn=Controller?Controller->GetPawn():nullptr;
   if(!Pawn)return false;
   const FVector Player=Pawn->GetActorLocation();
   AActor* Building=nullptr;
   double Nearest=TNumericLimits<double>::Max();
   for(TActorIterator<AActor> Actor(World);Actor;++Actor) {
    if(!Actor->ActorHasTag(TEXT("GeoBuilding")))continue;
    const double Distance=FVector::DistSquared2D(Player,Actor->GetActorLocation());
    if(Distance<Nearest) {
     Building=*Actor;
     Nearest=Distance;
    }
   }
   if(!Building)return false;

   const FVector Location=Building->GetActorLocation();
   for(TActorIterator<AActor> Actor(World);Actor;++Actor) {
    if(FVector::DistSquared2D(Actor->GetActorLocation(),Location)>1.)continue;
    const auto* Surface=Actor->FindComponentByClass<UProceduralMeshComponent>();
    if(Surface&&Surface!=Actor->GetRootComponent()) {
     FirstTile=*Actor;
     break;
    }
   }
   if(!FirstTile.IsValid())return false;
   FirstWorld=World;
   FirstOrigin=World->OriginLocation;
   TileCenter=Location+FVector(FirstOrigin);
   RemovedId=Building->Tags[0].ToString();
   State->GeoWorld->RemoveBuilding(Building);
   Test.TestTrue(TEXT("Building removal records a stable geographic ID"),State->RemovedBuildingIds.Contains(RemovedId));
   Test.TestTrue(TEXT("Removal wrote the isolated world save"),FPaths::FileExists(FPaths::ProjectSavedDir()/TEXT("game_state.json")));
   if(!Test.TestTrue(TEXT("Far landmark can load its geographic tiles"),State->GeoWorld->TeleportToLandmark(TEXT("CDI Jatob"),Pawn)))return true;
   Phase=1;
   return false;
  }

  if(Phase==1) {
   if(FirstTile.IsValid()||World->OriginLocation==FirstOrigin)return false;
   Test.TestTrue(TEXT("Distant tiles unload and the local origin rebases"),State->GeoWorld->LoadedCount()>0);
   Phase=2;
   UGameplayStatics::OpenLevel(World,FName(TEXT("/Game/Maps/Bootstrap")));
   return false;
  }

  if(World==FirstWorld.Get())return false;
  Test.TestTrue(TEXT("A new world restored the removed ID from disk"),State->RemovedBuildingIds.Contains(RemovedId));
  Test.TestTrue(TEXT("The original tile can load again"),State->GeoWorld->EnsureLoadedAt(TileCenter-FVector(World->OriginLocation)));
  const FName RemovedTag(*RemovedId);
  for(TActorIterator<AActor> Actor(World);Actor;++Actor) {
   if(Actor->ActorHasTag(RemovedTag)) {
    Test.AddError(TEXT("The removed building reappeared after reopening the map"));
    break;
   }
  }
  return true;
 }
};

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlanetWorldSmoke,"GTA_MUNDI.WorldSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)

bool FPlanetWorldSmoke::RunTest(const FString& Parameters) {
 const FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("Saved/WorldTests"));
 const FString Save=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir());
 if(!TestTrue(TEXT("World smoke runs with an isolated save directory"),FPaths::IsUnderDirectory(Save,Root)))return false;
 ADD_LATENT_AUTOMATION_COMMAND(FWorldSmokeCommand(*this));
 return true;
}
#endif
