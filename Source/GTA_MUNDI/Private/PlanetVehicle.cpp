#include "PlanetVehicle.h"
#include "PlanetCharacter.h"
#include "PlanetGameMode.h"
#include "PlanetCore/VehicleForces.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/CameraComponent.h"
#include "UObject/ConstructorHelpers.h"
APlanetVehicle::APlanetVehicle(){
 PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PrePhysics;
 Chassis=CreateDefaultSubobject<UBoxComponent>(TEXT("Chassis"));SetRootComponent(Chassis);Chassis->SetBoxExtent(FVector(205,92,38));Chassis->SetCollisionProfileName(TEXT("PhysicsActor"));
 Chassis->SetSimulatePhysics(true);Chassis->SetEnableGravity(false);Chassis->SetMassOverrideInKg(NAME_None,1200,true);Chassis->SetLinearDamping(.06);Chassis->SetAngularDamping(1.5);
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
 auto Body=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));Body->SetupAttachment(Chassis);Body->SetStaticMesh(Cube.Object);Body->SetRelativeScale3D(FVector(4.1,1.84,.76));Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 auto Cabin=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cabin"));Cabin->SetupAttachment(Chassis);Cabin->SetStaticMesh(Cube.Object);Cabin->SetRelativeLocation(FVector(-25,0,62));Cabin->SetRelativeScale3D(FVector(1.9,1.65,.75));Cabin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 for(int32 I=0;I<4;++I){auto W=CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel%d"),I));W->SetupAttachment(Chassis);W->SetStaticMesh(Cylinder.Object);W->SetRelativeLocation(FVector(I<2?140:-140,I%2?100:-100,-35));W->SetRelativeRotation(FRotator(0,0,90));W->SetRelativeScale3D(FVector(.64,.64,.22));W->SetCollisionEnabled(ECollisionEnabled::NoCollision);Wheels.Add(W);}
 auto Arm=CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));Arm->SetupAttachment(Chassis);Arm->SetRelativeLocation(FVector(0,0,120));Arm->TargetArmLength=850;Arm->bUsePawnControlRotation=true;
 auto Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));Camera->SetupAttachment(Arm);
}
void APlanetVehicle::Tick(float dt){
 Super::Tick(dt);auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();if(!Mode||dt<=0)return;
 FVector Gravity=Mode->GravityAt(GetActorLocation()),Up=-Gravity.GetSafeNormal();Chassis->AddForce(Gravity*Chassis->GetMass());
 // Four suspension rays and tire forces on Unreal Chaos rigid bodies. No global gravity assumption.
 FCollisionQueryParams Params(SCENE_QUERY_STAT(VehicleSuspension),false,this);if(Driver)Params.AddIgnoredActor(Driver);
 for(int32 I=0;I<4;++I){FVector LocalMount(I<2?140:-140,I%2?85:-85,-10);FVector Mount=GetActorTransform().TransformPosition(LocalMount);
  FVector Down=-GetActorUpVector();FHitResult Hit;constexpr float Radius=32,Rest=55;
  bool Ground=GetWorld()->LineTraceSingleByChannel(Hit,Mount,Mount+Down*(Rest+Radius),ECC_Visibility,Params);
  if(!Ground)continue;FVector Normal=Hit.ImpactNormal;
  FVector Velocity=Chassis->GetPhysicsLinearVelocityAtPoint(Mount);float Compression=Rest+Radius-Hit.Distance;
  float Spring=float(Planet::suspension(Compression,FVector::DotProduct(Velocity,Normal)));
  Chassis->AddForceAtLocation(Normal*Spring,Mount);
  float Angle=I<2?Steering*FMath::Lerp(30.f,8.f,FMath::Clamp(SpeedKmh()/120.f,0.f,1.f)):0;
  FVector Forward=GetActorForwardVector().RotateAngleAxis(Angle,GetActorUpVector());Forward=FVector::VectorPlaneProject(Forward,Normal).GetSafeNormal();
  FVector Right=FVector::CrossProduct(Normal,Forward).GetSafeNormal();float Long=FVector::DotProduct(Velocity,Forward),Side=FVector::DotProduct(Velocity,Right);
  auto Force=Planet::tire(Long,Side,Throttle,Braking,Spring,dt,Chassis->GetMass());Chassis->AddForceAtLocation(Forward*Force.forward+Right*Force.right,Hit.ImpactPoint);
  FVector WheelPosition=Hit.ImpactPoint+Normal*Radius;Wheels[I]->SetWorldLocation(WheelPosition);Wheels[I]->SetRelativeRotation(FRotator(0,Angle,90));
 }
 if(Driver)Driver->SetActorLocation(GetActorLocation());
 if(GetActorLocation().Z<-1000000)Recover();
}
float APlanetVehicle::SpeedKmh()const{return Chassis->GetPhysicsLinearVelocity().Size()*.036f;}
void APlanetVehicle::Gas(float v){Throttle=v;}void APlanetVehicle::Steer(float v){Steering=v;}void APlanetVehicle::BrakeOn(){Braking=true;}void APlanetVehicle::BrakeOff(){Braking=false;}
void APlanetVehicle::Turn(float v){AddControllerYawInput(v);}void APlanetVehicle::Look(float v){AddControllerPitchInput(v);}
void APlanetVehicle::Recover(){auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();if(!Mode)return;FVector Up=-Mode->GravityAt(GetActorLocation()).GetSafeNormal();
 SetActorRotation(FRotationMatrix::MakeFromXZ(FVector::VectorPlaneProject(GetActorForwardVector(),Up).GetSafeNormal(),Up).ToQuat(),ETeleportType::TeleportPhysics);SetActorLocation(GetActorLocation()+Up*250,false,nullptr,ETeleportType::TeleportPhysics);Chassis->SetPhysicsLinearVelocity(FVector::ZeroVector);Chassis->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
}
bool APlanetVehicle::Enter(APlanetCharacter* C){if(!C||Driver||FVector::Dist(C->GetActorLocation(),GetActorLocation())>500)return false;
 auto PC=Cast<APlayerController>(C->GetController());if(!PC)return false;Driver=C;Braking=false;C->GetCharacterMovement()->DisableMovement();C->SetActorHiddenInGame(true);C->SetActorEnableCollision(false);PC->Possess(this);return true;
}
void APlanetVehicle::Exit(){if(!Driver)return;auto PC=Cast<APlayerController>(GetController());if(!PC)return;
 FVector Up=GetActorUpVector();FCollisionQueryParams Params(SCENE_QUERY_STAT(VehicleExit),false,this);Params.AddIgnoredActor(Driver);
 for(float Side:{1.f,-1.f}){FVector Candidate=GetActorLocation()+GetActorRightVector()*Side*220;FHitResult Floor;
  if(!GetWorld()->LineTraceSingleByChannel(Floor,Candidate+Up*300,Candidate-Up*400,ECC_Visibility,Params))continue;
  FVector P=Floor.ImpactPoint+Up*100;FQuat Q=FRotationMatrix::MakeFromXZ(GetActorForwardVector(),Up).ToQuat();
  if(GetWorld()->OverlapBlockingTestByChannel(P,Q,ECC_Pawn,FCollisionShape::MakeCapsule(42,96),Params))continue;
  auto C=Driver;Driver=nullptr;C->SetActorLocationAndRotation(P,Q);C->SetActorHiddenInGame(false);C->SetActorEnableCollision(true);C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);PC->Possess(C);Throttle=Steering=0;Braking=true;return;
 }
}
void APlanetVehicle::SetupPlayerInputComponent(UInputComponent* I){Super::SetupPlayerInputComponent(I);I->BindAxis("Forward",this,&APlanetVehicle::Gas);I->BindAxis("Right",this,&APlanetVehicle::Steer);I->BindAxis("Turn",this,&APlanetVehicle::Turn);I->BindAxis("LookUp",this,&APlanetVehicle::Look);
 I->BindAction("Jump",IE_Pressed,this,&APlanetVehicle::BrakeOn);I->BindAction("Jump",IE_Released,this,&APlanetVehicle::BrakeOff);I->BindAction("Interact",IE_Pressed,this,&APlanetVehicle::Exit);I->BindAction("Recover",IE_Pressed,this,&APlanetVehicle::Recover);
}
