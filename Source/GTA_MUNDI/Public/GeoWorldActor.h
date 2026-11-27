#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GeoWorldActor.generated.h"
class APlanetWorldState;
class FJsonValue;
class UMaterialInterface;
UCLASS()
class GTA_MUNDI_API AGeoWorldActor : public AActor {
 GENERATED_BODY()
public:
 AGeoWorldActor();
 virtual void Tick(float DeltaSeconds) override;
 bool Initialize(APlanetWorldState* InMode);
 void ExpandWorld(double Meters);
 int32 LoadedCount() const {return Loaded.Num();}
 int32 TotalCount() const {return Tiles.Num();}
 bool TeleportToLandmark(const FString& Name,APawn* TargetPawn=nullptr);
 void RemoveBuilding(AActor* Building);
 void SaveState();
 void ApplyRemoved(const TArray<FString>& Ids);
 bool EnsureLoadedAt(FVector Position);
 bool RoadAt(FVector Position,FString& Name,FString& Details) const;
private:
 struct FTile {FString Id,File,RoadFile,ConnectionFile;FVector Center;FVector Anchor;};
 TArray<FTile> Tiles;
 TArray<TSharedPtr<FJsonValue>> Landmarks;
 TSet<FString> Removed;
 TMap<FString,TArray<TWeakObjectPtr<AActor>>> Buildings;
 struct FRoadInfo {FString Name,Direction;double Width=0,Speed=0;int32 Lanes=0;bool EstimatedDirection=false;TArray<FVector2D> Points;};
 TMap<FString,TArray<FRoadInfo>> RoadInfo;
 struct FSpeedObservation {FVector GeoSpeed;FString Reference;};
 TArray<FSpeedObservation> SpeedObservations;
 UPROPERTY() TObjectPtr<APlanetWorldState> Mode;
 UPROPERTY() TMap<FString,TObjectPtr<AActor>> Loaded;
 UPROPERTY() TObjectPtr<UMaterialInterface> Material;
 UPROPERTY() TMap<FString,TObjectPtr<UMaterialInterface>> RoadMaterials;
 double StreamRadius=1100,WorldRadius=10000;
 float Accumulator=0;
 void LoadTile(const FTile& Tile,bool Synchronous=false);
};
