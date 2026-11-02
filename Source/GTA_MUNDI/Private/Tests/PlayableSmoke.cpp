#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "PlanetGameMode.h"
#include "GeoWorldActor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"

class FPlayableSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;int Phase=0;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;
 TWeakObjectPtr<APlanetCharacter> Character;TWeakObjectPtr<APlanetGameMode> Mode;FVector Before=FVector::ZeroVector;
public:
 explicit FPlayableSmokeCommand(FAutomationTestBase* InTest):Test(InTest){}
 virtual bool Update() override {
  double Now=FPlatformTime::Seconds();if(Now-Started>60){Test->AddError(TEXT("Playable smoke timed out; world or physics unavailable"));return true;}
  if(!Mode.IsValid())for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode.IsValid())return false;auto W=Mode->GetWorld();auto PC=W->GetFirstPlayerController();if(!PC)return false;
  if(!Character.IsValid())Character=Cast<APlanetCharacter>(PC->GetPawn());if(!Character.IsValid())return false;
  auto C=Character.Get();auto Car=Mode->Vehicle.Get();if(!Car)return false;
  switch(Phase){
  case 0:
   if(Now-Started<8||!C->GetCharacterMovement()->IsMovingOnGround())return false;
   Test->TestTrue(TEXT("Geographic tiles loaded"),Mode->GeoWorld&&Mode->GeoWorld->LoadedCount()>0);
   Test->TestTrue(TEXT("Character aligned against radial gravity"),FVector::DotProduct(C->GetActorUpVector(),-Mode->GravityAt(C->GetActorLocation()).GetSafeNormal())>.99);
   Before=C->GetActorLocation();Phase=1;PhaseStarted=Now;break;
  case 1:
   C->AddMovementInput(C->GetActorForwardVector(),1);
   if(Now-PhaseStarted>1){Test->TestTrue(TEXT("Character walks with collisions"),FVector::Dist(Before,C->GetActorLocation())>50);C->Jump();Before=C->GetActorLocation();Phase=2;PhaseStarted=Now;}break;
  case 2:
   if(Now-PhaseStarted>.18){Test->TestTrue(TEXT("Jump leaves ground"),!C->GetCharacterMovement()->IsMovingOnGround());C->StopJumping();Phase=3;PhaseStarted=Now;}break;
  case 3:
   if(Now-PhaseStarted<2)return false;
   C->SetActorLocation(Car->GetActorLocation()+Car->GetActorRightVector()*260+FVector(0,0,100));
   Test->TestTrue(TEXT("Enter vehicle"),Car->Enter(C));Test->TestTrue(TEXT("Controller possesses vehicle"),PC->GetPawn()==Car);
   Before=Car->GetActorLocation();Car->DriveInput(1,0,false);Phase=4;PhaseStarted=Now;break;
  case 4:
   if(Now-PhaseStarted<1.5)return false;
   Test->TestTrue(TEXT("Vehicle accelerates on mapped road"),FVector::Dist(Before,Car->GetActorLocation())>50&&Car->SpeedKmh()>1);
   Car->DriveInput(0,0,true);Phase=5;PhaseStarted=Now;break;
  case 5:
   if(Now-PhaseStarted<2)return false;
   Car->Exit();Test->TestTrue(TEXT("Exit vehicle restores character possession"),PC->GetPawn()==C);
   Test->TestFalse(TEXT("Character visible after exit"),C->IsHidden());Test->TestTrue(TEXT("Character collision restored"),C->GetActorEnableCollision());
   return true;
  }return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlanetPlayableSmoke,"GTA_MUNDI.PlayableSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FPlanetPlayableSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FPlayableSmokeCommand(this));return true;}
#endif
