#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "PlanetCore/Geodesy.h"
#include "PlanetWorldState.generated.h"
class AGeoWorldActor;
UCLASS()
class GTA_MUNDI_API APlanetWorldState : public AGameStateBase {
 GENERATED_BODY()
public:
 APlanetWorldState();
 virtual void BeginPlay() override;
 virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
 void InitializeWorld();
 FVector FromGeo(Planet::Geo Geo) const;
 Planet::Geo ToGeo(FVector LocalCm) const;
 FVector GravityAt(FVector LocalCm) const;
 Planet::Geo StartGeo{0,0,0};
 Planet::Body Earth;
 TUniquePtr<Planet::Frame> LocalFrame;
 UPROPERTY() TObjectPtr<AGeoWorldActor> GeoWorld;
 UPROPERTY(ReplicatedUsing=OnRep_Removed) TArray<FString> RemovedBuildingIds;
 void RecordRemoval(const FString& Id);
 UFUNCTION() void OnRep_Removed();
private:
 bool Initialized=false;
};
