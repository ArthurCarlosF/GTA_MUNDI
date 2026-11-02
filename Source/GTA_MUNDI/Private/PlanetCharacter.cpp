#include "PlanetCharacter.h"
#include "PlanetGameMode.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"
APlanetCharacter::APlanetCharacter(){
 PrimaryActorTick.bCanEverTick=true; bUseControllerRotationYaw=false;
 auto Arm=CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm")); Arm->SetupAttachment(RootComponent); Arm->TargetArmLength=500; Arm->bUsePawnControlRotation=true;
 auto Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));Camera->SetupAttachment(Arm);
 auto Visual=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderBody")); Visual->SetupAttachment(RootComponent);
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Shape(TEXT("/Engine/BasicShapes/Cube.Cube"));
 Visual->SetStaticMesh(Shape.Object);Visual->SetRelativeScale3D(FVector(.45,.45,1.6));Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 GetCharacterMovement()->bOrientRotationToMovement=true;GetCharacterMovement()->MaxWalkSpeed=450;GetCharacterMovement()->JumpZVelocity=450;
}
void APlanetCharacter::Tick(float dt){Super::Tick(dt);
 auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();if(!Mode)return;
 FVector G=Mode->GravityAt(GetActorLocation());GetCharacterMovement()->SetGravityDirection(G.GetSafeNormal());
 GetCharacterMovement()->GravityScale=G.Size()/980.;
 FVector Up=-G.GetSafeNormal();SetActorRotation(FRotationMatrix::MakeFromXZ(FVector::VectorPlaneProject(GetActorForwardVector(),Up).GetSafeNormal(),Up).ToQuat());
}
void APlanetCharacter::Forward(float v){if(Controller)AddMovementInput(FVector::VectorPlaneProject(Controller->GetControlRotation().Vector(),GetActorUpVector()).GetSafeNormal(),v);}
void APlanetCharacter::Right(float v){if(Controller){auto F=FVector::VectorPlaneProject(Controller->GetControlRotation().Vector(),GetActorUpVector()).GetSafeNormal();AddMovementInput(FVector::CrossProduct(GetActorUpVector(),F),v);}}
void APlanetCharacter::Turn(float v){AddControllerYawInput(v);}void APlanetCharacter::Look(float v){AddControllerPitchInput(v);}
void APlanetCharacter::Run(){GetCharacterMovement()->MaxWalkSpeed=850;}void APlanetCharacter::Walk(){GetCharacterMovement()->MaxWalkSpeed=450;}
void APlanetCharacter::SetupPlayerInputComponent(UInputComponent* I){Super::SetupPlayerInputComponent(I);
 I->BindAxis("Forward",this,&APlanetCharacter::Forward);I->BindAxis("Right",this,&APlanetCharacter::Right);I->BindAxis("Turn",this,&APlanetCharacter::Turn);I->BindAxis("LookUp",this,&APlanetCharacter::Look);
 I->BindAction("Jump",IE_Pressed,this,&ACharacter::Jump);I->BindAction("Jump",IE_Released,this,&ACharacter::StopJumping);
 I->BindAction("Sprint",IE_Pressed,this,&APlanetCharacter::Run);I->BindAction("Sprint",IE_Released,this,&APlanetCharacter::Walk);
}
