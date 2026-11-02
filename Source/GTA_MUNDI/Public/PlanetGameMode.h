#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "PlanetCore/Geodesy.h"
#include "PlanetGameMode.generated.h"
class AGeoWorldActor;
class APlanetVehicle;
UCLASS()
class GTA_MUNDI_API APlanetGameMode : public AGameModeBase {
 GENERATED_BODY()
public:
 APlanetGameMode(); virtual void StartPlay() override;
 virtual void Tick(float DeltaSeconds) override;
 FVector GravityAt(FVector LocalCm) const;
 FVector FromGeo(Planet::Geo Geo) const;
 Planet::Geo ToGeo(FVector LocalCm) const;
 Planet::Geo StartGeo{0,0,0};
 Planet::Body Earth;
 TUniquePtr<Planet::Frame> LocalFrame;
 UPROPERTY() TObjectPtr<AGeoWorldActor> GeoWorld;
 UPROPERTY() TObjectPtr<APlanetVehicle> Vehicle;
private:
 double PerformanceStart=0,PreviousFrame=0;
 float PerformanceWarmup=8;
 TArray<double> FrameSeconds;
};
