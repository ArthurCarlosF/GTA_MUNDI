#include "PlanetProtagonist.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/BlendSpace1D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

APlanetProtagonist::APlanetProtagonist() {
 static ConstructorHelpers::FObjectFinder<USkeletalMesh> Human(TEXT("/Game/Protagonist/SK_Protagonist.SK_Protagonist"));
 static ConstructorHelpers::FObjectFinder<UBlendSpace1D> Motion(TEXT("/Game/Protagonist/Animations/BS_Protagonist.BS_Protagonist"));
 if(Human.Succeeded()) {
  GetMesh()->SetSkeletalMesh(Human.Object);
  GetMesh()->SetRelativeLocation(FVector(0,0,-90));
  GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
  GetMesh()->SetAnimationMode(EAnimationMode::AnimationSingleNode);
  GetMesh()->SetAnimInstanceClass(nullptr);
 }
 if(Motion.Succeeded())Locomotion=Motion.Object;
}

void APlanetProtagonist::BeginPlay() {
 Super::BeginPlay();
 if(Locomotion) {
  GetMesh()->PlayAnimation(Locomotion,true);
  UE_LOG(LogTemp,Display,TEXT("Human protagonist active: %s; materials=%d; locomotion=%s"),
   *GetMesh()->GetSkeletalMeshAsset()->GetPathName(),GetMesh()->GetNumMaterials(),*Locomotion->GetPathName());
 }
 for(int32 Index=0;Index<GetMesh()->GetNumMaterials();++Index)
  UE_LOG(LogTemp,Display,TEXT("Protagonist material %d: %s"),Index,*GetPathNameSafe(GetMesh()->GetMaterial(Index)));
}

bool APlanetProtagonist::RebuildEditorLocomotion(UBlendSpace1D* BlendSpace) {
#if WITH_EDITOR
 if(!BlendSpace)return false;
 BlendSpace->Modify();
 BlendSpace->ResampleData();
 BlendSpace->PostEditChange();
 BlendSpace->MarkPackageDirty();
 return BlendSpace->GetNumberOfBlendSamples()==3;
#else
 return false;
#endif
}

void APlanetProtagonist::Tick(float DeltaSeconds) {
 Super::Tick(DeltaSeconds);
 if(Locomotion)if(auto Instance=GetMesh()->GetSingleNodeInstance())
  Instance->SetBlendSpacePosition(FVector(FVector::VectorPlaneProject(GetVelocity(),GetActorUpVector()).Size(),0,0));
}
