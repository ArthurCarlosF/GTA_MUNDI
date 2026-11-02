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
 virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
 bool Enter(APlanetCharacter* Character);void Exit();float SpeedKmh() const;
 void DriveInput(float GasValue,float SteerValue,bool Brake){Throttle=FMath::Clamp(GasValue,-1.f,1.f);Steering=FMath::Clamp(SteerValue,-1.f,1.f);Braking=Brake;}
private:
 UPROPERTY() TObjectPtr<UBoxComponent> Chassis;
 UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
 UPROPERTY() TObjectPtr<APlanetCharacter> Driver;
 float Throttle=0,Steering=0;bool Braking=true;
 void Gas(float Value);void Steer(float Value);void BrakeOn();void BrakeOff();void Turn(float Value);void Look(float Value);void Recover();
};
