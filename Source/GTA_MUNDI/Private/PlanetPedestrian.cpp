#include "PlanetPedestrian.h"
#include "PlanetWorldState.h"
#include "PlanetVehicle.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "EngineUtils.h"
#include "Engine/World.h"
APlanetPedestrian::APlanetPedestrian(){
 GetCharacterMovement()->MaxWalkSpeed=130;
 GetCharacterMovement()->bRunPhysicsWithNoController=true;
 GetCharacterMovement()->bOrientRotationToMovement=true;
 PrimaryActorTick.TickInterval=.05f;
 GetMesh()->bEnableUpdateRateOptimizations=true;
 GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
 Tags.Add(TEXT("Pedestrian"));
}
void APlanetPedestrian::SetRoute(const TArray<FVector>& Points,int32 Seed){Route=Points;for(auto& Point:Route)Point+=FVector(GetWorld()->OriginLocation);Random.Initialize(Seed);Target=Route.Num()>1?1:0;PreviousLocation=GetActorLocation();}
void APlanetPedestrian::Tick(float dt){
 Super::Tick(dt);if(!HasAuthority()||Route.Num()<2)return;
 auto State=GetWorld()->GetGameState<APlanetWorldState>();if(!State)return;
 FVector Up=-State->GravityAt(GetActorLocation()).GetSafeNormal();
 double Nearest=1000000;for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)if(auto Pawn=It->Get()->GetPawn())Nearest=FMath::Min(Nearest,FVector::Dist2D(GetActorLocation(),Pawn->GetActorLocation()));
 if(Nearest>100000){GetCharacterMovement()->StopMovementImmediately();return;}
 if(Pause>0){Pause-=dt;return;}
 FVector Goal=Route[Target]-FVector(GetWorld()->OriginLocation);FVector Desired=FVector::VectorPlaneProject(Goal-GetActorLocation(),Up);
 if(Desired.Size()<120){++Reached;Target+=Step;if(Target>=Route.Num()){Step=-1;Target=Route.Num()-2;}else if(Target<0){Step=1;Target=1;}Pause=Random.FRandRange(.4f,2.f);Blocked=0;TravelSinceGoal=0;return;}
 Desired.Normalize();
 for(TActorIterator<APlanetVehicle> It(GetWorld());It;++It)if(It->SpeedKmh()>5&&FVector::Dist2D(It->GetActorLocation(),GetActorLocation())<800){
  Desired=FVector::VectorPlaneProject(GetActorLocation()-It->GetActorLocation(),Up).GetSafeNormal();break;
 }
 FHitResult Hit;FCollisionQueryParams Params(SCENE_QUERY_STAT(PedestrianAvoidance),false,this);
 FVector Start=GetActorLocation();
 if(GetWorld()->SweepSingleByChannel(Hit,Start,Start+Desired*140,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeSphere(32),Params)){
  FVector Side=FVector::CrossProduct(Up,Desired).GetSafeNormal();
  if(GetWorld()->SweepSingleByChannel(Hit,Start,Start+Side*140,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeSphere(32),Params))Side=-Side;
  Desired=Side;
 }
 FHitResult Ground;if(!GetWorld()->LineTraceSingleByChannel(Ground,Start+Desired*150,Start+Desired*150-Up*450,ECC_Visibility,Params)){Pause=1;Step=-Step;Target=FMath::Clamp(Target+Step,0,Route.Num()-1);return;}
 AddMovementInput(Desired,1,true);
 TravelSinceGoal+=dt;Blocked=FVector::Dist2D(PreviousLocation,GetActorLocation())<1?Blocked+dt:0;PreviousLocation=GetActorLocation();
 if(Blocked>2||TravelSinceGoal>15){Step=-Step;Target=FMath::Clamp(Target+Step,0,Route.Num()-1);Pause=1;Blocked=0;TravelSinceGoal=0;}
}
