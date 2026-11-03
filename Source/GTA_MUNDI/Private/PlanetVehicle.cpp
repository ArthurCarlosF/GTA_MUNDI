#include "PlanetVehicle.h"
#include "PlanetCharacter.h"
#include "PlanetGameMode.h"
#include "PlanetWorldState.h"
#include "Net/UnrealNetwork.h"
#include "PlanetCore/VehicleForces.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InputComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/CameraComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Engine/World.h"
APlanetVehicle::APlanetVehicle(){
 PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PrePhysics;
 bReplicates=true;SetReplicateMovement(true);SetNetUpdateFrequency(30);SetMinNetUpdateFrequency(10);
 bUseControllerRotationPitch=false;bUseControllerRotationYaw=false;bUseControllerRotationRoll=false;
 Braking=true;
 Chassis=CreateDefaultSubobject<UBoxComponent>(TEXT("Chassis"));SetRootComponent(Chassis);Chassis->SetBoxExtent(FVector(205,92,38));Chassis->SetCollisionProfileName(TEXT("PhysicsActor"));
 Chassis->SetSimulatePhysics(true);Chassis->SetEnableGravity(false);Chassis->SetLinearDamping(.06);Chassis->SetAngularDamping(1.5);
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
 auto Body=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));Body->SetupAttachment(Chassis);Body->SetStaticMesh(Cube.Object);Body->SetRelativeScale3D(FVector(4.1,1.84,.76));Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 auto Cabin=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cabin"));Cabin->SetupAttachment(Chassis);Cabin->SetStaticMesh(Cube.Object);Cabin->SetRelativeLocation(FVector(-25,0,62));Cabin->SetRelativeScale3D(FVector(1.9,1.65,.75));Cabin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 for(int32 I=0;I<4;++I){auto W=CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel%d"),I));W->SetupAttachment(Chassis);W->SetStaticMesh(Cylinder.Object);W->SetRelativeLocation(FVector(I<2?140:-140,I%2?100:-100,-35));W->SetRelativeRotation(FRotator(0,0,90));W->SetRelativeScale3D(FVector(.64,.64,.22));W->SetCollisionEnabled(ECollisionEnabled::NoCollision);Wheels.Add(W);}
 auto Arm=CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));Arm->SetupAttachment(Chassis);Arm->SetRelativeLocation(FVector(0,0,120));Arm->TargetArmLength=850;Arm->bUsePawnControlRotation=true;
 auto Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));Camera->SetupAttachment(Arm);
}
void APlanetVehicle::BeginPlay(){Super::BeginPlay();Chassis->SetSimulatePhysics(HasAuthority());if(HasAuthority()){Chassis->SetMassOverrideInKg(NAME_None,1200,true);Chassis->SetCenterOfMass(FVector(0,0,-20));}}
void APlanetVehicle::PawnClientRestart(){
 Super::PawnClientRestart();
 // The parked vehicle starts with the brake on. Reset the owning client's input on every entry.
 Throttle=0;
 Steering=0;
 Braking=false;
 InputSendElapsed=0;
}
void APlanetVehicle::OnRep_ReplicatedMovement(){
 if(HasAuthority()||!IsReplicatingMovement())return;
 // Only the server integrates the chassis. Both the driver and observers use its pose.
 if(Chassis->IsSimulatingPhysics())Chassis->SetSimulatePhysics(false);
 const FRepMovement& Movement=GetReplicatedMovement();
 const FVector Location=FRepMovement::RebaseOntoLocalOrigin(Movement.Location,this);
 SetActorLocationAndRotation(Location,Movement.Rotation,false,nullptr,ETeleportType::TeleportPhysics);
}
void APlanetVehicle::Tick(float dt){
 Super::Tick(dt);auto Mode=GetWorld()->GetGameState<APlanetWorldState>();if(!Mode||dt<=0)return;
 if(!HasAuthority()){if(IsLocallyControlled()){InputSendElapsed+=dt;if(InputSendElapsed>=.05f){ServerDrive(Throttle,Steering,Braking);InputSendElapsed=0;}}return;}
 auto PC=GetWorld()->GetFirstPlayerController();auto PlayerPawn=PC?PC->GetPawn():nullptr;
 // Parked bodies sleep before their ground tile unloads; wake only after ground returns.
 double ClosestPlayer=TNumericLimits<double>::Max();for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)if(auto Pawn=It->Get()->GetPawn())ClosestPlayer=FMath::Min(ClosestPlayer,FVector::Dist2D(GetActorLocation(),Pawn->GetActorLocation()));
 if(!Driver&&ClosestPlayer>160000){
  if(Chassis->IsSimulatingPhysics()){Chassis->SetPhysicsLinearVelocity(FVector::ZeroVector);Chassis->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);Chassis->SetSimulatePhysics(false);}return;
 }
 if(!Chassis->IsSimulatingPhysics()){
  FVector Up=-Mode->GravityAt(GetActorLocation()).GetSafeNormal();FHitResult Ground;FCollisionQueryParams WakeParams(SCENE_QUERY_STAT(VehicleWake),false,this);if(PlayerPawn)WakeParams.AddIgnoredActor(PlayerPawn);
  if(!GetWorld()->LineTraceSingleByChannel(Ground,GetActorLocation()+Up*100,GetActorLocation()-Up*400,ECC_Visibility,WakeParams))return;
  Chassis->SetSimulatePhysics(true);
 }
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
float APlanetVehicle::SpeedKmh()const{
 const FVector Velocity=HasAuthority()?Chassis->GetPhysicsLinearVelocity():GetReplicatedMovement().LinearVelocity;
 return Velocity.Size()*.036f;
}
void APlanetVehicle::Gas(float v){Throttle=v;}void APlanetVehicle::Steer(float v){Steering=v;}void APlanetVehicle::BrakeOn(){Braking=true;}void APlanetVehicle::BrakeOff(){Braking=false;}
void APlanetVehicle::Turn(float v){AddControllerYawInput(v);}void APlanetVehicle::Look(float v){AddControllerPitchInput(v);}
void APlanetVehicle::Recover(){if(!HasAuthority()){ServerRecover();return;}auto Mode=GetWorld()->GetGameState<APlanetWorldState>();if(!Mode)return;FVector Up=-Mode->GravityAt(GetActorLocation()).GetSafeNormal();
 SetActorRotation(FRotationMatrix::MakeFromXZ(FVector::VectorPlaneProject(GetActorForwardVector(),Up).GetSafeNormal(),Up).ToQuat(),ETeleportType::TeleportPhysics);SetActorLocation(GetActorLocation()+Up*250,false,nullptr,ETeleportType::TeleportPhysics);Chassis->SetPhysicsLinearVelocity(FVector::ZeroVector);Chassis->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
}
bool APlanetVehicle::Enter(APlanetCharacter* C){if(!HasAuthority()||!C||Driver||FVector::Dist(C->GetActorLocation(),GetActorLocation())>500)return false;
 auto PC=Cast<APlayerController>(C->GetController());if(!PC)return false;Driver=C;Throttle=Steering=0;Braking=false;C->GetCharacterMovement()->DisableMovement();C->SetActorHiddenInGame(true);C->SetActorEnableCollision(false);PC->Possess(this);OnRep_Driver(nullptr);ForceNetUpdate();return true;
}
void APlanetVehicle::Exit(){if(!HasAuthority()){ServerExit();return;}if(!Driver)return;auto PC=Cast<APlayerController>(GetController());if(!PC)return;
 auto Mode=GetWorld()->GetGameState<APlanetWorldState>();if(!Mode)return;
 FVector Up=-Mode->GravityAt(GetActorLocation()).GetSafeNormal();FVector Forward=FVector::VectorPlaneProject(GetActorForwardVector(),Up).GetSafeNormal();
 if(Forward.IsNearlyZero())Forward=FVector::VectorPlaneProject(Driver->GetActorForwardVector(),Up).GetSafeNormal();
 FVector Right=FVector::CrossProduct(Up,Forward).GetSafeNormal();FQuat Q=FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat();
 FCollisionQueryParams Params(SCENE_QUERY_STAT(VehicleExit),false,this);Params.AddIgnoredActor(Driver);
 float HalfHeight=Driver->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),Radius=Driver->GetCapsuleComponent()->GetScaledCapsuleRadius();
 FCollisionShape Shape=FCollisionShape::MakeCapsule(Radius,HalfHeight);
 TArray<FVector> Directions={Right,-Right,-Forward,Forward,(Right-Forward).GetSafeNormal(),(-Right-Forward).GetSafeNormal(),(Right+Forward).GetSafeNormal(),(-Right+Forward).GetSafeNormal()};
 for(float Distance:{300.f,400.f,500.f})for(FVector Direction:Directions){FVector Candidate=GetActorLocation()+Direction*Distance;FHitResult Floor;
  if(!GetWorld()->LineTraceSingleByChannel(Floor,Candidate+Up*400,Candidate-Up*800,ECC_Visibility,Params))continue;
  if(FVector::DotProduct(Floor.ImpactNormal,Up)<Driver->GetCharacterMovement()->GetWalkableFloorZ())continue;
  FVector P=Floor.ImpactPoint+Up*(HalfHeight+12);
  if(GetWorld()->OverlapBlockingTestByChannel(P,Q,ECC_Pawn,Shape,Params))continue;
  FHitResult Obstruction;if(GetWorld()->SweepSingleByChannel(Obstruction,GetActorLocation()+Up*(HalfHeight+80),P,Q,ECC_Pawn,Shape,Params))continue;
  auto C=Driver;Driver=nullptr;C->SetActorLocationAndRotation(P,Q);C->SetActorHiddenInGame(false);C->SetActorEnableCollision(true);C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);PC->Possess(C);Throttle=Steering=0;Braking=true;OnRep_Driver(C);ForceNetUpdate();return;
 }
}
void APlanetVehicle::ServerDrive_Implementation(float GasValue,float SteerValue,bool Brake){if(Driver&&FMath::IsFinite(GasValue)&&FMath::IsFinite(SteerValue))DriveInput(GasValue,SteerValue,Brake);}
void APlanetVehicle::ServerExit_Implementation(){Exit();}
void APlanetVehicle::ReleaseForDisconnect(){if(!HasAuthority())return;auto Previous=Driver;Driver=nullptr;Throttle=Steering=0;Braking=true;OnRep_Driver(Previous);if(Previous)Previous->Destroy();ForceNetUpdate();}
void APlanetVehicle::ServerRecover_Implementation(){Recover();}
void APlanetVehicle::OnRep_Driver(APlanetCharacter* PreviousDriver){
 if(PreviousDriver&&PreviousDriver!=Driver){PreviousDriver->SetActorHiddenInGame(false);PreviousDriver->SetActorEnableCollision(true);PreviousDriver->GetCharacterMovement()->SetMovementMode(MOVE_Walking);}
 if(Driver){Driver->SetActorHiddenInGame(true);Driver->SetActorEnableCollision(false);Driver->GetCharacterMovement()->DisableMovement();}
}
void APlanetVehicle::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps)const{Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(APlanetVehicle,Driver);}
void APlanetVehicle::SetupPlayerInputComponent(UInputComponent* I){Super::SetupPlayerInputComponent(I);I->BindAxis("Forward",this,&APlanetVehicle::Gas);I->BindAxis("Right",this,&APlanetVehicle::Steer);I->BindAxis("Turn",this,&APlanetVehicle::Turn);I->BindAxis("LookUp",this,&APlanetVehicle::Look);
 I->BindAction("Jump",IE_Pressed,this,&APlanetVehicle::BrakeOn);I->BindAction("Jump",IE_Released,this,&APlanetVehicle::BrakeOff);I->BindAction("Interact",IE_Pressed,this,&APlanetVehicle::Exit);I->BindAction("Recover",IE_Pressed,this,&APlanetVehicle::Recover);
}
