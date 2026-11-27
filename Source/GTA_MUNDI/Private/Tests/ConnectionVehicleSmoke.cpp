#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "PlanetGameMode.h"
#include "PlanetWorldState.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "GeoWorldActor.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/PlayerController.h"

class FConnectionVehicleCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;
 TArray<TSharedPtr<FJsonValue>> Samples;int32 Index=0,Phase=0,Waypoint=0;bool Initialized=false,Reverse=false;
 TWeakObjectPtr<APlanetCharacter> Character;
public:
 explicit FConnectionVehicleCommand(FAutomationTestBase* T):Test(T){}
 bool Update() override {
  const double Now=FPlatformTime::Seconds();
  if(Now-Started>600){Test->AddError(TEXT("Vehicle connection validation timed out"));return true;}
  APlanetGameMode* Mode=nullptr;for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode||!Mode->GeoWorld||!Mode->Vehicle)return false;
  auto W=Mode->GetWorld();auto State=W->GetGameState<APlanetWorldState>();auto PC=W->GetFirstPlayerController();auto Car=Mode->Vehicle.Get();
  if(!State||!PC)return false;
  if(!Character.IsValid())Character=Cast<APlanetCharacter>(PC->GetPawn());if(!Character.IsValid())return false;
  auto C=Character.Get();
  auto ToPosition=[State](const TSharedPtr<FJsonValue>& V){const auto& P=V->AsArray();return State->FromGeo({P[0]->AsNumber(),P[1]->AsNumber(),P[2]->AsNumber()});};
  if(!Initialized){
   FString Text;TSharedPtr<FJsonObject> Data;
   if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Data/generated/connection_qa.json")))||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data)){
    Test->AddError(TEXT("Missing vehicle connection QA manifest"));return true;
   }
   Samples=Data->GetArrayField(TEXT("vehicle_samples"));Initialized=true;
   if(Samples.Num()<2){Test->AddError(TEXT("Both a road bridge and tunnel are required"));return true;}
  }
  if(Index>=Samples.Num()){Car->DriveInput(0,0,true);return true;}
  const auto Sample=Samples[Index]->AsObject();const auto& Route=Sample->GetArrayField(TEXT("route"));const FString Id=Sample->GetStringField(TEXT("id"));
  auto At=[&](int32 I){return ToPosition(Route[Reverse?Route.Num()-1-I:I]);};
  const FVector Up=-State->GravityAt(At(0)).GetSafeNormal();
  if(Phase==0){
   for(const auto& P:Route)if(!Mode->GeoWorld->EnsureLoadedAt(ToPosition(P))){Test->AddError(TEXT("Vehicle route tile missing"));return true;}
   const FVector Forward=FVector::VectorPlaneProject(At(1)-At(0),Up).GetSafeNormal();
   Car->SetActorLocationAndRotation(At(0)+Up*100,FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat(),false,nullptr,ETeleportType::TeleportPhysics);
   if(auto Body=Cast<UPrimitiveComponent>(Car->GetRootComponent())){Body->SetPhysicsLinearVelocity(FVector::ZeroVector);Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);}
   if(PC->GetPawn()!=Car){C->SetActorLocation(Car->GetActorLocation()+Up*150);if(!Car->Enter(C)){Test->AddError(TEXT("Could not enter test vehicle"));return true;}}
   Car->DriveInput(0,0,true);Waypoint=1;Phase=1;PhaseStarted=Now;return false;
  }
  if(Phase==1){
   if(Now-PhaseStarted<2)return false;
   FCollisionQueryParams Params(SCENE_QUERY_STAT(VehicleConnection),false,Car);Params.AddIgnoredActor(C);
   for(int32 I=1;I<Route.Num();++I){
    const FVector A=At(I-1),B=At(I);const FQuat Orientation=FRotationMatrix::MakeFromXZ((B-A).GetSafeNormal(),Up).ToQuat();FHitResult Hit;
    const bool Blocked=W->SweepSingleByChannel(Hit,A+Up*120,B+Up*120,Orientation,ECC_PhysicsBody,FCollisionShape::MakeBox(FVector(205,100,70)),Params);
    Test->TestFalse(*FString::Printf(TEXT("%s vehicle envelope has continuous passage"),*Id),Blocked);
   }
   Phase=2;PhaseStarted=Now;return false;
  }
  if(Now-PhaseStarted>120){Test->AddError(FString::Printf(TEXT("Vehicle blocked on %s (%s), waypoint %d"),*Id,Reverse?TEXT("reverse"):TEXT("forward"),Waypoint));Car->DriveInput(0,0,true);++Index;Reverse=false;Phase=0;return false;}
  if(Waypoint>=Route.Num()){
   const double Height=FVector::DotProduct(Car->GetActorLocation()-At(Route.Num()-1),Up);
   Test->TestTrue(TEXT("Vehicle completes the structure upright without falling through"),Height>30&&Height<180&&FVector::DotProduct(Car->GetActorUpVector(),Up)>.85);
   Test->AddInfo(FString::Printf(TEXT("Vehicle traversed %s (%s)"),*Id,Reverse?TEXT("reverse"):TEXT("forward")));
   Car->DriveInput(0,0,true);
   if(!Reverse&&Sample->GetBoolField(TEXT("reverse_allowed"))){Reverse=true;Phase=0;}else{++Index;Reverse=false;Phase=0;}
   PhaseStarted=Now;return false;
  }
  const FVector Difference=FVector::VectorPlaneProject(At(Waypoint)-Car->GetActorLocation(),Up);
  if(Difference.Size()<180){++Waypoint;return false;}
  const FVector Direction=Difference.GetSafeNormal();const double Angle=FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Direction,Car->GetActorRightVector()),FVector::DotProduct(Direction,Car->GetActorForwardVector())));
  Car->DriveInput(Car->SpeedKmh()<16?.32f:0,FMath::Clamp(float(Angle/25),-1.f,1.f),Car->SpeedKmh()>20);return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FConnectionVehicleSmoke,"GTA_MUNDI.ConnectionVehicleSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FConnectionVehicleSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FConnectionVehicleCommand(this));return true;}
#endif
