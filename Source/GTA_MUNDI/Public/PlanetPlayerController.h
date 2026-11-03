#pragma once
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "PlanetPlayerController.generated.h"
UCLASS()
class GTA_MUNDI_API APlanetPlayerController : public APlayerController {
 GENERATED_BODY()
public:
 UFUNCTION(Exec) void ExpandWorld(float RadiusMeters=10000);
 UFUNCTION(Exec) void Visit(FString Landmark);
 UFUNCTION(Exec) void SaveWorld();
 UFUNCTION(Server,Reliable) void ServerVisit(const FString& Landmark);
private:
 double LastVisit=-100;
};
