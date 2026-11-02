#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "PlanetCore/Geodesy.h"
#include "PlanetGameMode.generated.h"
UCLASS()
class GTA_MUNDI_API APlanetGameMode : public AGameModeBase {
 GENERATED_BODY()
public:
 APlanetGameMode(); virtual void StartPlay() override;
 FVector GravityAt(FVector LocalCm) const;
private:
 Planet::Body Earth;
 TUniquePtr<Planet::Frame> Frame;
 double Latitude=0,Longitude=0,Altitude=0,Radius=250;
};
