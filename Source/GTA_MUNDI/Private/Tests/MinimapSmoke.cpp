#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "PlanetGameMode.h"
#include "PlanetWorldState.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "PlanetHUD.h"
#include "PlanetCore/Minimap.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"

class FMinimapSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;int32 Phase=0;
 TWeakObjectPtr<APlanetCharacter> Character;FVector Before;FVector2D InitialMap;
 bool CenterMatches(APlanetHUD* HUD,APlanetWorldState* State,APawn* Pawn,double Tolerance=1e-6) {
  const auto Geo=State->ToGeo(Pawn->GetActorLocation());const auto Expected=Planet::Minimap::project(Geo.lat,Geo.lon);
  return FVector2D::Distance(HUD->MinimapCenter(),FVector2D(Expected.x,Expected.y))<Tolerance;
 }
public:
 explicit FMinimapSmokeCommand(FAutomationTestBase* InTest):Test(InTest){}
 bool Update() override {
  const double Now=FPlatformTime::Seconds();
  if(Now-Started>180){Test->AddError(TEXT("Aerial minimap timed out: render window and municipal HTTPS services are required"));return true;}
  APlanetGameMode* Mode=nullptr;for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode)return false;auto World=Mode->GetWorld();auto PC=World->GetFirstPlayerController();auto State=World->GetGameState<APlanetWorldState>();
  auto HUD=PC?PC->GetHUD<APlanetHUD>():nullptr;if(!HUD||!State||!PC->GetPawn())return false;
  if(!Character.IsValid())Character=Cast<APlanetCharacter>(PC->GetPawn());if(!Character.IsValid())return false;
  auto C=Character.Get();auto Car=Mode->Vehicle.Get();if(!Car)return false;
  PC->SetIgnoreLookInput(true);
  switch(Phase) {
  case 0:
   if(Now-Started<12||HUD->MinimapVisibleTiles()<3||!C->GetCharacterMovement()->IsMovingOnGround())return false;
   Test->TestTrue(TEXT("Real municipal aerial textures reached the rendered HUD"),HUD->MinimapLoadedTiles()>=3);
   Test->TestTrue(TEXT("Player marker is centered on geodetic position"),CenterMatches(HUD,State,C,.001));
   Test->TestTrue(TEXT("Direction marker is normalized"),FMath::Abs(HUD->MinimapDirection().Size()-1.)<1e-6);
   PC->ConsoleCommand(TEXT("HighResShot 1280x720"));Phase=1;PhaseStarted=Now;break;
  case 1:
   if(Now-PhaseStarted<1)return false;Before=C->GetActorLocation();InitialMap=HUD->MinimapCenter();Phase=2;PhaseStarted=Now;break;
  case 2:
   C->AddMovementInput(C->GetActorForwardVector(),1);
   if(Now-PhaseStarted<1.5)return false;C->GetCharacterMovement()->StopMovementImmediately();Phase=3;PhaseStarted=Now;break;
  case 3:
   if(Now-PhaseStarted<.5)return false;
   Test->TestTrue(TEXT("Player actually walked during minimap test"),FVector::Dist2D(Before,C->GetActorLocation())>50);
   Test->TestTrue(TEXT("Aerial viewport scrolls when player moves"),FVector2D::Distance(InitialMap,HUD->MinimapCenter())>.001);
   Test->TestTrue(TEXT("Moving HUD center matches WGS84 after settling"),CenterMatches(HUD,State,C,.001));
   C->SetActorLocation(Car->GetActorLocation()+Car->GetActorRightVector()*260+FVector(0,0,100));
   if(!Test->TestTrue(TEXT("Enter vehicle for minimap tracking"),Car->Enter(C)))return true;
   Phase=4;PhaseStarted=Now;break;
  case 4:
   if(Now-PhaseStarted<1)return false;
   Test->TestTrue(TEXT("Minimap follows possessed car instead of hidden character"),PC->GetPawn()==Car&&CenterMatches(HUD,State,Car,.004));
   PC->ConsoleCommand(TEXT("HighResShot 1280x720"));Phase=5;PhaseStarted=Now;break;
  case 5:
   if(Now-PhaseStarted<1)return false;Car->Exit();
   if(PC->GetPawn()!=C){Test->AddError(TEXT("Could not restore player before map relocation test"));return true;}
   // Start above the target relief while its collision tiles stream in.
   C->SetActorLocation(State->FromGeo({-20.016,-44.026,1400.})+FVector(0,0,300));C->GetCharacterMovement()->StopMovementImmediately();
   Phase=6;PhaseStarted=Now;break;
  case 6: {
   const auto Geo=State->ToGeo(C->GetActorLocation());
   if(Now-PhaseStarted<10||FMath::Abs(Geo.lat+20.016)>.0001||HUD->MinimapVisibleTiles()<1||!C->GetCharacterMovement()->IsMovingOnGround())return false;
   Test->TestTrue(TEXT("Minimap stays aligned after distant tile changes and origin rebasing"),CenterMatches(HUD,State,C,.005));
   Test->TestTrue(TEXT("Different neighborhood fetched a different aerial viewport"),FVector2D::Distance(InitialMap,HUD->MinimapCenter())>10);
   Test->TestTrue(TEXT("Aerial memory cache remains bounded"),HUD->MinimapLoadedTiles()<=64);
   Test->AddInfo(FString::Printf(TEXT("Aerial cache %d textures, %d visible layers, final %.8f %.8f"),HUD->MinimapLoadedTiles(),HUD->MinimapVisibleTiles(),Geo.lat,Geo.lon));
   PC->ConsoleCommand(TEXT("HighResShot 1280x720"));Phase=7;PhaseStarted=Now;break; }
  case 7:if(Now-PhaseStarted>2)return true;break;
  }
  return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMinimapSmoke,"GTA_MUNDI.MinimapSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FMinimapSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FMinimapSmokeCommand(this));return true;}
#endif
