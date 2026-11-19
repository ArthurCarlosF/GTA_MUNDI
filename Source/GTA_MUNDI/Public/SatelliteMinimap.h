#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "Interfaces/IHttpRequest.h"
#include "SatelliteMinimap.generated.h"
class UTexture2D;

/** A small in-memory viewport cache of public municipal aerial map services. */
UCLASS()
class GTA_MUNDI_API USatelliteMinimap : public UObject {
 GENERATED_BODY()
public:
 // Source 0: PBH 2015 WMS; source 1: Contagem 2023 WMTS.
 UTexture2D* Tile(int32 Source,int32 X,int32 Y);
 virtual void BeginDestroy() override;
 int32 CachedCount() const {return Images.Num();}
 int32 PendingCount() const {return Requests.Num();}
 int32 SuccessCount() const {return Successes;}
 static FString TileURL(int32 Source,int32 X,int32 Y);
 static bool HasCoverage(int32 Source,int32 X,int32 Y);
private:
 struct FEntry {double Used=0,RetryAfter=0;};
 UPROPERTY(Transient) TMap<FString,TObjectPtr<UTexture2D>> Images;
 TMap<FString,FEntry> Entries;
 TMap<FString,TSharedPtr<IHttpRequest,ESPMode::ThreadSafe>> Requests;
 void Request(const FString& Key,int32 Source,int32 X,int32 Y);
 void Trim();
 int32 Successes=0;
};
