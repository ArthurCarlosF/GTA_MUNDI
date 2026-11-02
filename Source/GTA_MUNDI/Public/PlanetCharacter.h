#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "PlanetCharacter.generated.h"
UCLASS()
class GTA_MUNDI_API APlanetCharacter : public ACharacter {
 GENERATED_BODY()
public:
 APlanetCharacter();
 virtual void Tick(float DeltaSeconds) override;
 virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
private:
 void Forward(float Value); void Right(float Value); void Turn(float Value); void Look(float Value); void Run(); void Walk();
};
