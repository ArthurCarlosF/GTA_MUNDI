#pragma once
#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "PlanetGameInstance.generated.h"
UCLASS()
class GTA_MUNDI_API UPlanetGameInstance : public UGameInstance {
 GENERATED_BODY()
public:
 virtual void Init() override;
 virtual void StartGameInstance() override;
 virtual void ReceivedNetworkEncryptionToken(const FString& Token,const FOnEncryptionKeyResponse& Delegate) override;
 virtual void ReceivedNetworkEncryptionAck(const FOnEncryptionKeyResponse& Delegate) override;
private:
 TArray<uint8> ClientKey;
};
