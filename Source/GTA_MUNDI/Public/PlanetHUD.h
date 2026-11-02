#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "PlanetHUD.generated.h"
UCLASS()
class GTA_MUNDI_API APlanetHUD : public AHUD {
 GENERATED_BODY()
public:virtual void DrawHUD() override;
};
