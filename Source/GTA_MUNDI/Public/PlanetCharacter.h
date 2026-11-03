#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "PlanetCharacter.generated.h"
class UStaticMeshComponent;
UCLASS()
class GTA_MUNDI_API APlanetCharacter : public ACharacter {
 GENERATED_BODY()
public:
 APlanetCharacter();
 virtual void Tick(float DeltaSeconds) override;
 virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
private:
 UFUNCTION(Server,Reliable) void ServerInteract();
 UFUNCTION(Server,Reliable) void ServerRemove();
 UFUNCTION(Server,Reliable) void ServerRecover();
 UFUNCTION(Server,Reliable) void ServerSprint(bool Running);
 void Forward(float Value); void Right(float Value); void Turn(float Value); void Look(float Value); void Run(); void Walk();
 void Interact(); void Remove(); void Recover();
 UPROPERTY() TObjectPtr<UStaticMeshComponent> LeftArm;
 UPROPERTY() TObjectPtr<UStaticMeshComponent> RightArm;
 UPROPERTY() TObjectPtr<UStaticMeshComponent> LeftLeg;
 UPROPERTY() TObjectPtr<UStaticMeshComponent> RightLeg;
 float Gait=0;
};
