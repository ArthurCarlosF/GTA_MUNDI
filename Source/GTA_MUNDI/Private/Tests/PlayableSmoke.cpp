#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "PlanetPedestrian.h"
#include "EngineUtils.h"
#include "PlanetGameMode.h"
#include "GeoWorldActor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "ProceduralMeshComponent.h"
#include "UObject/UObjectIterator.h"
#include "GameFramework/CharacterMovementComponent.h"

class FPlayableSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;int Phase=0;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;
 TWeakObjectPtr<APlanetCharacter> Character;TWeakObjectPtr<APlanetGameMode> Mode;FVector Before=FVector::ZeroVector;
 float BeforeBrakeSpeed=0;
 struct FPedestrianSample {
  FVector Start;
  int32 InitialWaypoints;
  double Furthest=0;
 };
 TMap<TWeakObjectPtr<APlanetPedestrian>,FPedestrianSample> Pedestrians;
 void SetDrivingKeys(APlayerController* PC,int Gas,bool Right,bool Brake){
  PC->InputKey(FInputKeyParams(EKeys::W,Gas>0?IE_Pressed:IE_Released,Gas>0?1.:0.));
  PC->InputKey(FInputKeyParams(EKeys::S,Gas<0?IE_Pressed:IE_Released,Gas<0?1.:0.));
  PC->InputKey(FInputKeyParams(EKeys::D,Right?IE_Pressed:IE_Released,Right?1.:0.));
  PC->InputKey(FInputKeyParams(EKeys::SpaceBar,Brake?IE_Pressed:IE_Released,Brake?1.:0.));
 }
public:
 explicit FPlayableSmokeCommand(FAutomationTestBase* InTest):Test(InTest){}
 virtual bool Update() override {
  double Now=FPlatformTime::Seconds();if(Now-Started>60){Test->AddError(TEXT("Playable smoke timed out; world or physics unavailable"));return true;}
  if(!Mode.IsValid())for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode.IsValid())return false;auto W=Mode->GetWorld();auto PC=W->GetFirstPlayerController();if(!PC)return false;
  if(!Character.IsValid())Character=Cast<APlanetCharacter>(PC->GetPawn());if(!Character.IsValid())return false;
  auto C=Character.Get();auto Car=Mode->Vehicle.Get();if(!Car)return false;
  for(auto& Pair:Pedestrians) {
   if(const APlanetPedestrian* NPC=Pair.Key.Get()) {
    const double Distance=FVector::Dist2D(Pair.Value.Start,NPC->GetActorLocation());
    Pair.Value.Furthest=FMath::Max(Pair.Value.Furthest,Distance);
   }
  }
  switch(Phase){
  case 0: {
   if(Now-Started<8||!C->GetCharacterMovement()->IsMovingOnGround())return false;
   Test->TestTrue(TEXT("Geographic tiles loaded"),Mode->GeoWorld&&Mode->GeoWorld->LoadedCount()>0);
   int32 TerrainChecks=0;
   for(TObjectIterator<UProceduralMeshComponent> It;It;++It){
    if(It->GetWorld()!=W||!It->GetOwner()||It->GetOwner()->GetRootComponent()==*It)continue;
    auto Section=It->GetProcMeshSection(0);if(!Section||Section->ProcVertexBuffer.IsEmpty())continue;
    const auto& Vertex=Section->ProcVertexBuffer[0];FVector Position=It->GetComponentTransform().TransformPosition(Vertex.Position);
    FVector Normal=It->GetComponentTransform().TransformVectorNoScale(Vertex.Normal);
    Test->TestTrue(TEXT("Terrain shading normals face planetary sky"),FVector::DotProduct(Normal,-Mode->GravityAt(Position).GetSafeNormal())>.5);++TerrainChecks;
   }
   Test->TestTrue(TEXT("Terrain normals inspected in live procedural meshes"),TerrainChecks>0);
   FString RoadName,RoadDetails;Test->TestTrue(TEXT("Mapped street information available at the player"),Mode->GeoWorld&&Mode->GeoWorld->RoadAt(C->GetActorLocation(),RoadName,RoadDetails)&&!RoadName.IsEmpty()&&!RoadDetails.IsEmpty());
   for(TActorIterator<APlanetPedestrian> It(W);It;++It)Pedestrians.Add(*It,FPedestrianSample{It->GetActorLocation(),It->WaypointsReached()});
   Test->TestTrue(TEXT("Mapped-route pedestrians spawned"),Pedestrians.Num()>0);
   Test->TestTrue(TEXT("Character aligned against radial gravity"),FVector::DotProduct(C->GetActorUpVector(),-Mode->GravityAt(C->GetActorLocation()).GetSafeNormal())>.99);
   Before=C->GetActorLocation();Phase=1;PhaseStarted=Now;break; }
  case 1:
   C->AddMovementInput(C->GetActorForwardVector(),1);
   if(Now-PhaseStarted>1){Test->TestTrue(TEXT("Character walks with collisions"),FVector::Dist(Before,C->GetActorLocation())>50);C->Jump();Before=C->GetActorLocation();Phase=2;PhaseStarted=Now;}break;
  case 2:
   if(Now-PhaseStarted>.18){Test->TestTrue(TEXT("Jump leaves ground"),!C->GetCharacterMovement()->IsMovingOnGround());C->StopJumping();Phase=3;PhaseStarted=Now;}break;
  case 3:
   if(Now-PhaseStarted<2)return false;
   C->SetActorLocation(Car->GetActorLocation()+Car->GetActorRightVector()*260+FVector(0,0,100));
   Test->TestTrue(TEXT("Enter vehicle"),Car->Enter(C));Test->TestTrue(TEXT("Controller possesses vehicle"),PC->GetPawn()==Car);
   Before=Car->GetActorLocation();SetDrivingKeys(PC,1,false,false);Phase=4;PhaseStarted=Now;break;
  case 4:
   if(Now-PhaseStarted<1.5)return false;
   Test->TestTrue(TEXT("Vehicle accelerates on mapped road"),FVector::Dist(Before,Car->GetActorLocation())>50&&Car->SpeedKmh()>1);
   BeforeBrakeSpeed=Car->SpeedKmh();SetDrivingKeys(PC,0,false,true);Phase=5;PhaseStarted=Now;break;
  case 5:
   if(Now-PhaseStarted<2)return false;
   Test->TestTrue(TEXT("Vehicle brakes"),Car->SpeedKmh()<BeforeBrakeSpeed);
   SetDrivingKeys(PC,-1,false,false);Phase=6;PhaseStarted=Now;break;
  case 6:
   if(Now-PhaseStarted<1.5)return false;
   Test->TestTrue(TEXT("Reverse produces backwards velocity"),FVector::DotProduct(Car->GetVelocity(),Car->GetActorForwardVector())<-20);
   SetDrivingKeys(PC,0,false,true);Phase=7;PhaseStarted=Now;break;
  case 7:
   if(Now-PhaseStarted<1.5)return false;
   Before=Car->GetActorForwardVector();SetDrivingKeys(PC,1,true,false);Phase=8;PhaseStarted=Now;break;
  case 8:
   if(Now-PhaseStarted<4)return false;
   Test->AddInfo(FString::Printf(TEXT("Steering measured %.2f degrees at %.2f km/h"),FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Before,Car->GetActorForwardVector()),-1.,1.))),Car->SpeedKmh()));
   Test->TestTrue(TEXT("Steering changes vehicle direction"),FVector::DotProduct(Before,Car->GetActorForwardVector())<.999);
   Test->TestTrue(TEXT("Vehicle remains upright while steering"),FVector::DotProduct(Car->GetActorUpVector(),-Mode->GravityAt(Car->GetActorLocation()).GetSafeNormal())>.75);
   SetDrivingKeys(PC,0,false,true);Phase=9;PhaseStarted=Now;break;
  case 9:
   if(Now-PhaseStarted<2)return false;
   SetDrivingKeys(PC,0,false,false);Car->Exit();Test->TestTrue(TEXT("Exit vehicle restores character possession"),PC->GetPawn()==C);
   Test->TestFalse(TEXT("Character visible after exit"),C->IsHidden());Test->TestTrue(TEXT("Character collision restored"),C->GetActorEnableCollision());
   {
    int32 Moving=0;
    for(const auto& Pair:Pedestrians) {
     if(const APlanetPedestrian* NPC=Pair.Key.Get()) {
      const int32 Progress=NPC->WaypointsReached()-Pair.Value.InitialWaypoints;
      Test->AddInfo(FString::Printf(TEXT("%s walked up to %.2f m from the first sample and reached %d waypoints"),
       *NPC->GetName(),Pair.Value.Furthest/100.,Progress));
      if(Progress>0&&Pair.Value.Furthest>30)++Moving;
     }
    }
    Test->TestTrue(TEXT("NPCs walk and reach mapped waypoints"),Moving>0);
   }
   return true;
  }return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlanetPlayableSmoke,"GTA_MUNDI.PlayableSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FPlanetPlayableSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FPlayableSmokeCommand(this));return true;}
#endif
