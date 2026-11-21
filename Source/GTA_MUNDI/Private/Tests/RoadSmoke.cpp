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
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "UObject/UObjectIterator.h"

// Real rendered category samples; positions are derived from the compiled road triangles.
class FRoadSmokeCommand : public IAutomationLatentCommand {
 FAutomationTestBase* Test;double Started=FPlatformTime::Seconds(),PhaseStarted=Started;
 int32 Index=0,Phase=0;TArray<TSharedPtr<FJsonValue>> Samples;bool Initialized=false;
 TWeakObjectPtr<ACameraActor> Camera;
public:
 explicit FRoadSmokeCommand(FAutomationTestBase* InTest):Test(InTest){}
 bool Update() override {
  const double Now=FPlatformTime::Seconds();
  if(Now-Started>240){Test->AddError(TEXT("Road render validation timed out"));return true;}
  APlanetGameMode* Mode=nullptr;for(const auto& Context:GEngine->GetWorldContexts())if(auto W=Context.World())if(auto M=W->GetAuthGameMode<APlanetGameMode>())Mode=M;
  if(!Mode||!Mode->GeoWorld)return false;auto World=Mode->GetWorld();auto State=World->GetGameState<APlanetWorldState>();auto PC=World->GetFirstPlayerController();
  auto C=PC?Cast<APlanetCharacter>(PC->GetPawn()):nullptr;if(!C||!State)return false;
  if(!Initialized){
   FString Text;TSharedPtr<FJsonObject> Data;
   if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Data/generated/road_qa.json")))||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data)){Test->AddError(TEXT("Missing road QA sample manifest"));return true;}
   Samples=Data->GetArrayField(TEXT("samples"));Initialized=true;
   if(Samples.IsEmpty()){Test->AddError(TEXT("Empty road sample manifest"));return true;}
   C->GetCharacterMovement()->DisableMovement();PC->SetIgnoreLookInput(true);
   Camera=World->SpawnActor<ACameraActor>();Camera->GetCameraComponent()->SetFieldOfView(65);PC->SetViewTarget(Camera.Get());
  }
  if(Index>=Samples.Num())return Now-PhaseStarted>2;
  const auto Sample=Samples[Index]->AsObject();const FString Kind=Sample->GetStringField(TEXT("kind"));
  const auto Values=Sample->GetArrayField(TEXT("geo"));const Planet::Geo Geo{Values[0]->AsNumber(),Values[1]->AsNumber(),Values[2]->AsNumber()};
  if(Phase==0){
   const FVector Target=State->FromGeo(Geo);
   if(!Test->TestTrue(TEXT("Sample road tile loaded synchronously"),Mode->GeoWorld->EnsureLoadedAt(Target)))return true;
   C->SetActorLocation(Target+FVector(0,0,500));C->GetCharacterMovement()->StopMovementImmediately();
   Phase=1;PhaseStarted=Now;return false;
  }
  if(Now-PhaseStarted<4)return false;
  const FVector Target=State->FromGeo(Geo);const FVector Up=-Mode->GravityAt(Target).GetSafeNormal();
  if(Phase==1){
   int32 Matching=0;for(TObjectIterator<UProceduralMeshComponent> It;It;++It){
    if(It->GetWorld()!=World||!It->ComponentHasTag(TEXT("RoadSurface"))||!It->ComponentHasTag(FName(*Kind)))continue;
    auto Section=It->GetProcMeshSection(0);if(!Section||Section->ProcVertexBuffer.IsEmpty())continue;
    const auto Vertex=Section->ProcVertexBuffer[0];const FVector Normal=It->GetComponentTransform().TransformVectorNoScale(Vertex.Normal);
    FString MaterialName=Kind==TEXT("sidewalk")?TEXT("Concrete"):Kind==TEXT("paint_white")?TEXT("Paint_White"):Kind==TEXT("paint_yellow")?TEXT("Paint_Yellow"):Kind.Left(1).ToUpper()+Kind.Mid(1);
    Test->TestTrue(TEXT("Road material renders its own pavement category"),It->GetMaterial(0)&&It->GetMaterial(0)->GetName()==TEXT("M_Road_")+MaterialName);
    Test->TestTrue(TEXT("Road shading faces sky"),FVector::DotProduct(Normal,Up)>.5);
    Test->TestTrue(TEXT("Road overlay shares terrain collision"),It->GetCollisionEnabled()==ECollisionEnabled::NoCollision);++Matching;
   }
   Test->TestTrue(*FString::Printf(TEXT("Visible %s road components loaded"),*Kind),Matching>0);
   FHitResult Hit;FCollisionQueryParams Params(SCENE_QUERY_STAT(RoadSample),false);Params.AddIgnoredActor(C);
   const bool HasFloor=World->LineTraceSingleByChannel(Hit,Target+Up*200,Target-Up*200,ECC_Visibility,Params);
   Test->TestTrue(TEXT("Pavement sample has supporting collision within 2 m"),HasFloor);
   if(HasFloor)Test->TestTrue(TEXT("Pavement agrees with terrain collision within 10 cm"),FVector::Dist(Hit.ImpactPoint,Target)<10);
   const FVector Eye=Target+Up*2200+FVector(0,-800,0);Camera->SetActorLocationAndRotation(Eye,FRotationMatrix::MakeFromXZ(Target-Eye,Up).Rotator());
   Test->AddInfo(FString::Printf(TEXT("Road sample %d: %s at %.8f %.8f"),Index+1,*Kind,Geo.lat,Geo.lon));
   Phase=2;PhaseStarted=Now;return false;
  }
  PC->ConsoleCommand(TEXT("HighResShot 1280x720"));++Index;Phase=0;PhaseStarted=Now;return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRoadSmoke,"GTA_MUNDI.RoadSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::EngineFilter)
bool FRoadSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FRoadSmokeCommand(this));return true;}
#endif
