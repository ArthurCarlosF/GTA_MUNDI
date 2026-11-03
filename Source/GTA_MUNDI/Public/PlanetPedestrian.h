#pragma once
#include "CoreMinimal.h"
#include "PlanetCharacter.h"
#include "PlanetPedestrian.generated.h"
UCLASS()
class GTA_MUNDI_API APlanetPedestrian : public APlanetCharacter {
 GENERATED_BODY()
public:
 APlanetPedestrian();
 virtual void Tick(float DeltaSeconds) override;
 void SetRoute(const TArray<FVector>& Points,int32 Seed);
 int32 WaypointsReached() const{return Reached;}
private:
 TArray<FVector> Route;
 int32 Target=0,Step=1,Reached=0;
 float Pause=0,Blocked=0,TravelSinceGoal=0;
 FVector PreviousLocation=FVector::ZeroVector;
 FRandomStream Random;
};
