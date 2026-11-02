#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GeoWorldActor.generated.h"
class APlanetGameMode;
class FJsonValue;
class UMaterialInterface;
UCLASS()
class GTA_MUNDI_API AGeoWorldActor : public AActor {
 GENERATED_BODY()
public:
 AGeoWorldActor();
 virtual void Tick(float DeltaSeconds) override;
 bool Initialize(APlanetGameMode* InMode);
 void ExpandWorld(double Meters);
 int32 LoadedCount() const {return Loaded.Num();}
 int32 TotalCount() const {return Tiles.Num();}
 bool TeleportToLandmark(const FString& Name);
 void RemoveBuilding(AActor* Building);
 void SaveState();
private:
 struct FTile {FString Id,File;FVector Center;FVector Anchor;};
 TArray<FTile> Tiles;
 TArray<TSharedPtr<FJsonValue>> Landmarks;
 TSet<FString> Removed;
 TMap<FString,TArray<TWeakObjectPtr<AActor>>> Buildings;
 UPROPERTY() TObjectPtr<APlanetGameMode> Mode;
 UPROPERTY() TMap<FString,TObjectPtr<AActor>> Loaded;
 UPROPERTY() TObjectPtr<UMaterialInterface> Material;
 double StreamRadius=1100,WorldRadius=10000;
 float Accumulator=0;
 void LoadTile(const FTile& Tile);
};
