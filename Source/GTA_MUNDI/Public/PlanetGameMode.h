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
 virtual void PreLogin(const FString& Options,const FString& Address,const FUniqueNetIdRepl& UniqueId,FString& ErrorMessage) override;
 virtual APlayerController* Login(UPlayer* NewPlayer,ENetRole InRemoteRole,const FString& Portal,const FString& Options,const FUniqueNetIdRepl& UniqueId,FString& ErrorMessage) override;
 virtual FString InitNewPlayer(APlayerController* NewPlayerController,const FUniqueNetIdRepl& UniqueId,const FString& Options,const FString& Portal=TEXT("")) override;
 virtual void RestartPlayer(AController* NewPlayer) override;
 virtual void Logout(AController* Exiting) override;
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
 TMap<FString,FString> PendingLogins;
 TMap<FString,double> PendingUntil;
 float SpawnYaw=0;
 void SpawnPedestrians();
};
