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
#include "GeoWorldActor.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"

class FConnectionSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;
 TArray<TSharedPtr<FJsonValue>> Samples;int32 Index=0,Phase=0,Waypoint=0;bool Initialized=false,Reverse=false;
 TWeakObjectPtr<ACameraActor> Camera;
public:
 explicit FConnectionSmokeCommand(FAutomationTestBase* T):Test(T){}
 bool Update() override {
  const double Now=FPlatformTime::Seconds();
  if(Now-Started>1200){Test->AddError(TEXT("Physical connection validation timed out"));return true;}
  APlanetGameMode* Mode=nullptr;for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode||!Mode->GeoWorld)return false;auto World=Mode->GetWorld();auto State=World->GetGameState<APlanetWorldState>();
  auto PC=World->GetFirstPlayerController();auto C=PC?Cast<APlanetCharacter>(PC->GetPawn()):nullptr;if(!C||!State)return false;
  auto ToPosition=[State](const TSharedPtr<FJsonValue>& V){const auto& P=V->AsArray();return State->FromGeo({P[0]->AsNumber(),P[1]->AsNumber(),P[2]->AsNumber()});};
  if(!Initialized){
   FString Text;TSharedPtr<FJsonObject> Data;
   if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Data/generated/connection_qa.json")))||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data)){
    Test->AddError(TEXT("Missing physical connection QA manifest"));return true;
   }
   Samples=Data->GetArrayField(TEXT("samples"));Initialized=true;
   if(Samples.IsEmpty()){Test->AddError(TEXT("No physical connection test samples"));return true;}
   Camera=World->SpawnActor<ACameraActor>();Camera->GetCameraComponent()->SetFieldOfView(65);PC->SetViewTarget(Camera.Get());PC->SetIgnoreLookInput(true);
  }
  if(Index>=Samples.Num())return Now-PhaseStarted>2;
  const auto Sample=Samples[Index]->AsObject();const FString Id=Sample->GetStringField(TEXT("id")),Kind=Sample->GetStringField(TEXT("kind"));
  const auto& Route=Sample->GetArrayField(TEXT("route"));if(Route.IsEmpty()){Test->AddError(TEXT("Empty connection route"));return true;}
  const FVector Center=ToPosition(Sample->GetField<EJson::Array>(TEXT("geo")));
  const FVector Up=-State->GravityAt(Center).GetSafeNormal();FCollisionQueryParams Params(SCENE_QUERY_STAT(ConnectionValidation),false,C);
  if(Phase==0){
   for(const auto& P:Route)if(!Mode->GeoWorld->EnsureLoadedAt(ToPosition(P))){Test->AddError(TEXT("Connection route tile unavailable"));return true;}
   C->GetCharacterMovement()->DisableMovement();C->SetActorLocation(Center+Up*500);Phase=1;PhaseStarted=Now;return false;
  }
  if(Phase==1){
   if(Now-PhaseStarted<3)return false;
   for(const auto& P:Route){
    const FVector Floor=ToPosition(P);FHitResult Hit;
    const bool Found=World->LineTraceSingleByChannel(Hit,Floor+Up*40,Floor-Up*50,ECC_Visibility,Params);
    Test->TestTrue(*FString::Printf(TEXT("%s physical floor exists"),*Id),Found);
    if(Found)Test->TestTrue(TEXT("Compiled route height agrees with collision within 12 cm"),FVector::Dist(Floor,Hit.ImpactPoint)<12);
    const float Half=C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),Radius=C->GetCapsuleComponent()->GetScaledCapsuleRadius();
    // The lower capsule overlaps legitimate next risers on short treads.
    // CharacterMovement resolves that band using MaxStepHeight. Check full
    // upper-body/head clearance here, then require real walking below.
    const float Step=C->GetCharacterMovement()->MaxStepHeight;
    const bool Blocked=World->OverlapBlockingTestByChannel(Floor+Up*(Half+Step*.5f+6),FQuat::FindBetweenNormals(FVector::UpVector,Up),ECC_Pawn,FCollisionShape::MakeCapsule(Radius,Half-Step*.5f),Params);
    Test->TestFalse(*FString::Printf(TEXT("%s upper capsule and head have passage clearance"),*Id),Blocked);
   }
   if(Kind==TEXT("tunnel")){
    FHitResult Ceiling;const double Clearance=Sample->GetNumberField(TEXT("clearance_m"));
    const bool Roof=World->LineTraceSingleByChannel(Ceiling,Center+Up*180,Center+Up*(Clearance*100+100),ECC_Visibility,Params);
    Test->TestTrue(TEXT("Tunnel has a real roof above its empty passage"),Roof);
    if(Roof)Test->TestTrue(TEXT("Tunnel headroom is not filled by the original terrain"),FVector::DotProduct(Ceiling.ImpactPoint-Center,Up)>220);
   }
   const FVector Start=ToPosition(Route[0]);C->SetActorLocation(Start+Up*(C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+4));
   C->GetCharacterMovement()->StopMovementImmediately();C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
   Waypoint=1;Reverse=false;Phase=2;PhaseStarted=Now;return false;
  }
  if(Phase==2){
   if(Now-PhaseStarted>FMath::Max(60.,Sample->GetNumberField(TEXT("length_m"))*.8+20)){Test->AddError(FString::Printf(TEXT("Could not walk the mapped %s route %s (%s) at waypoint %d"),*Kind,*Id,Reverse?TEXT("reverse"):TEXT("forward"),Waypoint));Phase=3;PhaseStarted=Now;return false;}
   if(Waypoint>=0&&Waypoint<Route.Num()){
    const FVector Target=ToPosition(Route[Waypoint]);const FVector Difference=FVector::VectorPlaneProject(Target-C->GetActorLocation(),Up);
    const double FootHeight=FVector::DotProduct(C->GetActorLocation()-Target,Up)-C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    if(Difference.Size()<28&&FMath::Abs(FootHeight)<55){Waypoint+=Reverse?-1:1;return false;}
    C->AddMovementInput(Difference.GetSafeNormal(),1,true);return false;
   }
   const FVector End=ToPosition(Reverse?Route[0]:Route.Last());
   Test->TestTrue(TEXT("Character traversed connection without falling through"),FVector::DotProduct(C->GetActorLocation()-End,Up)>20&&FVector::DotProduct(C->GetActorLocation()-End,Up)<160);
   if(!Reverse&&Sample->GetBoolField(TEXT("reverse_allowed"))){Reverse=true;Waypoint=Route.Num()-2;PhaseStarted=Now;return false;}
   C->GetCharacterMovement()->DisableMovement();Phase=3;PhaseStarted=Now;return false;
  }
  const FVector Eye=Center+Up*1500+FVector(0,-1600,0);Camera->SetActorLocationAndRotation(Eye,FRotationMatrix::MakeFromXZ(Center-Eye,Up).Rotator());
  if(Now-PhaseStarted<1)return false;
  PC->ConsoleCommand(TEXT("HighResShot 1280x720"));Test->AddInfo(FString::Printf(TEXT("Physical connection sample %s %s"),*Kind,*Id));
  ++Index;Phase=0;PhaseStarted=Now;return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FConnectionSmoke,"GTA_MUNDI.ConnectionSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FConnectionSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FConnectionSmokeCommand(this));return true;}
#endif
