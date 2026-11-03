#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "PlanetVehicle.generated.h"
class UBoxComponent;
class UStaticMeshComponent;
class APlanetCharacter;
UCLASS()
class GTA_MUNDI_API APlanetVehicle : public APawn {
 GENERATED_BODY()
public:
 APlanetVehicle();virtual void Tick(float DeltaSeconds) override;
 virtual void BeginPlay() override;
 virtual void PawnClientRestart() override;
 virtual void OnRep_ReplicatedMovement() override;
 virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
 virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
 bool Enter(APlanetCharacter* Character);void Exit();float SpeedKmh() const;
 void ReleaseForDisconnect();
 APlanetCharacter* GetDriver() const{return Driver;}
 void DriveInput(float GasValue,float SteerValue,bool Brake){Throttle=FMath::Clamp(GasValue,-1.f,1.f);Steering=FMath::Clamp(SteerValue,-1.f,1.f);Braking=Brake;}
private:
 UPROPERTY() TObjectPtr<UBoxComponent> Chassis;
 UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
 UPROPERTY(ReplicatedUsing=OnRep_Driver) TObjectPtr<APlanetCharacter> Driver;
 UFUNCTION() void OnRep_Driver(APlanetCharacter* PreviousDriver);
 UFUNCTION(Server,Unreliable) void ServerDrive(float GasValue,float SteerValue,bool Brake);
 UFUNCTION(Server,Reliable) void ServerExit();
 UFUNCTION(Server,Reliable) void ServerRecover();
 float InputSendElapsed=0;
 float Throttle=0,Steering=0;bool Braking=true;
 void Gas(float Value);void Steer(float Value);void BrakeOn();void BrakeOff();void Turn(float Value);void Look(float Value);void Recover();
};
