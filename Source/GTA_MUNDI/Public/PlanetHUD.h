#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "PlanetHUD.generated.h"
class USatelliteMinimap;
UCLASS()
class GTA_MUNDI_API APlanetHUD : public AHUD {
 GENERATED_BODY()
public:
 virtual void DrawHUD() override;
 int32 MinimapLoadedTiles() const;
 FVector2D MinimapCenter() const {return LastMinimapCenter;}
 FVector2D MinimapDirection() const {return LastMinimapDirection;}
 int32 MinimapVisibleTiles() const {return VisibleMinimapTiles;}
private:
 void DrawMinimap();
 float MinimapSize() const;
 UPROPERTY(Transient) TObjectPtr<USatelliteMinimap> Satellite;
 FVector2D LastMinimapCenter=FVector2D::ZeroVector;
 FVector2D LastMinimapDirection=FVector2D(0,-1);
 int32 VisibleMinimapTiles=0;
};
