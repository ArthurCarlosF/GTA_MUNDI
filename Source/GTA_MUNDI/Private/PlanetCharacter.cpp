#include "PlanetCharacter.h"
#include "PlanetGameMode.h"
#include "PlanetVehicle.h"
#include "GeoWorldActor.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InputComponent.h"
#include "Engine/StaticMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimInstance.h"
#include "UObject/ConstructorHelpers.h"
APlanetCharacter::APlanetCharacter(){
 PrimaryActorTick.bCanEverTick=true; bUseControllerRotationYaw=false;
 auto Arm=CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm")); Arm->SetupAttachment(RootComponent);Arm->SetRelativeLocation(FVector(0,0,65));Arm->TargetArmLength=500; Arm->bUsePawnControlRotation=true;
 auto Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));Camera->SetupAttachment(Arm);
 auto Visual=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderBody")); Visual->SetupAttachment(RootComponent);
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Shape(TEXT("/Engine/BasicShapes/Cube.Cube"));
 Visual->SetStaticMesh(Shape.Object);Visual->SetRelativeLocation(FVector(0,0,20));Visual->SetRelativeScale3D(FVector(.3,.46,.65));Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
 auto Head=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Head"));Head->SetupAttachment(RootComponent);Head->SetStaticMesh(Sphere.Object);Head->SetRelativeLocation(FVector(0,0,70));Head->SetRelativeScale3D(FVector(.3));Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 LeftArm=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LeftArm"));RightArm=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RightArm"));LeftLeg=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LeftLeg"));RightLeg=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RightLeg"));
 for(auto Limb:{LeftArm,RightArm,LeftLeg,RightLeg}){Limb->SetupAttachment(RootComponent);Limb->SetStaticMesh(Shape.Object);Limb->SetCollisionEnabled(ECollisionEnabled::NoCollision);}
 LeftArm->SetRelativeLocation(FVector(0,-32,12));RightArm->SetRelativeLocation(FVector(0,32,12));LeftArm->SetRelativeScale3D(FVector(.14,.14,.62));RightArm->SetRelativeScale3D(FVector(.14,.14,.62));
 LeftLeg->SetRelativeLocation(FVector(0,-13,-56));RightLeg->SetRelativeLocation(FVector(0,13,-56));LeftLeg->SetRelativeScale3D(FVector(.18,.18,.67));RightLeg->SetRelativeScale3D(FVector(.18,.18,.67));
 static ConstructorHelpers::FObjectFinder<USkeletalMesh> Manny(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
 static ConstructorHelpers::FClassFinder<UAnimInstance> Animation(TEXT("/Game/Characters/Mannequins/Animations/ABP_Manny"));
 if(Manny.Succeeded()){
  GetMesh()->SetSkeletalMesh(Manny.Object);GetMesh()->SetRelativeLocation(FVector(0,0,-90));GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
  if(Animation.Succeeded())GetMesh()->SetAnimInstanceClass(Animation.Class);
  Visual->SetHiddenInGame(true);Head->SetHiddenInGame(true);for(auto Limb:{LeftArm,RightArm,LeftLeg,RightLeg})Limb->SetHiddenInGame(true);
 }
 GetCharacterMovement()->bOrientRotationToMovement=true;GetCharacterMovement()->MaxWalkSpeed=450;GetCharacterMovement()->JumpZVelocity=450;
}
void APlanetCharacter::Tick(float dt){Super::Tick(dt);
 auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();if(!Mode)return;
 FVector G=Mode->GravityAt(GetActorLocation());GetCharacterMovement()->SetGravityDirection(G.GetSafeNormal());
 GetCharacterMovement()->GravityScale=G.Size()/980.;
 FVector Up=-G.GetSafeNormal();SetActorRotation(FRotationMatrix::MakeFromXZ(FVector::VectorPlaneProject(GetActorForwardVector(),Up).GetSafeNormal(),Up).ToQuat());
 const float Speed=GetVelocity().Size();Gait+=dt*Speed*.025f;float Swing=Speed>10?FMath::Sin(Gait)*25:0;
 LeftArm->SetRelativeRotation(FRotator(Swing,0,0));RightArm->SetRelativeRotation(FRotator(-Swing,0,0));LeftLeg->SetRelativeRotation(FRotator(-Swing,0,0));RightLeg->SetRelativeRotation(FRotator(Swing,0,0));
 if(GetActorLocation().Z<-1000000)Recover();
}
void APlanetCharacter::Forward(float v){if(Controller)AddMovementInput(FVector::VectorPlaneProject(Controller->GetControlRotation().Vector(),GetActorUpVector()).GetSafeNormal(),v);}
void APlanetCharacter::Right(float v){if(Controller){auto F=FVector::VectorPlaneProject(Controller->GetControlRotation().Vector(),GetActorUpVector()).GetSafeNormal();AddMovementInput(FVector::CrossProduct(GetActorUpVector(),F),v);}}
void APlanetCharacter::Turn(float v){AddControllerYawInput(v);}void APlanetCharacter::Look(float v){AddControllerPitchInput(v);}
void APlanetCharacter::Run(){GetCharacterMovement()->MaxWalkSpeed=850;}void APlanetCharacter::Walk(){GetCharacterMovement()->MaxWalkSpeed=450;}
void APlanetCharacter::SetupPlayerInputComponent(UInputComponent* I){Super::SetupPlayerInputComponent(I);
 I->BindAxis("Forward",this,&APlanetCharacter::Forward);I->BindAxis("Right",this,&APlanetCharacter::Right);I->BindAxis("Turn",this,&APlanetCharacter::Turn);I->BindAxis("LookUp",this,&APlanetCharacter::Look);
 I->BindAction("Jump",IE_Pressed,this,&ACharacter::Jump);I->BindAction("Jump",IE_Released,this,&ACharacter::StopJumping);
 I->BindAction("Sprint",IE_Pressed,this,&APlanetCharacter::Run);I->BindAction("Sprint",IE_Released,this,&APlanetCharacter::Walk);
 I->BindAction("Interact",IE_Pressed,this,&APlanetCharacter::Interact);I->BindAction("Remove",IE_Pressed,this,&APlanetCharacter::Remove);I->BindAction("Recover",IE_Pressed,this,&APlanetCharacter::Recover);
}
void APlanetCharacter::Interact(){if(auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>())if(Mode->Vehicle)Mode->Vehicle->Enter(this);}
void APlanetCharacter::Recover(){if(auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>()){GetCharacterMovement()->StopMovementImmediately();SetActorLocation(Mode->FromGeo(Mode->StartGeo)+FVector(0,0,250));}}
void APlanetCharacter::Remove(){auto PC=Cast<APlayerController>(Controller);auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();if(!PC||!Mode||!Mode->GeoWorld)return;FVector Start;FRotator View;PC->GetPlayerViewPoint(Start,View);FHitResult Hit;FCollisionQueryParams Params(SCENE_QUERY_STAT(RemoveBuilding),false,this);
 if(GetWorld()->LineTraceSingleByChannel(Hit,Start,Start+View.Vector()*1000,ECC_Visibility,Params))Mode->GeoWorld->RemoveBuilding(Hit.GetActor());
}
