#pragma once

#include "CoreMinimal.h"
#include "PlanetCharacter.h"
#include "PlanetProtagonist.generated.h"

class UBlendSpace1D;

/** The playable human's appearance, independent of movement and NPC visuals. */
UCLASS()
class GTA_MUNDI_API APlanetProtagonist : public APlanetCharacter {
 GENERATED_BODY()
public:
 APlanetProtagonist();
 virtual void BeginPlay() override;
 virtual void Tick(float DeltaSeconds) override;
 /** Finish editor-side blendspace triangulation after scripted asset creation. */
 UFUNCTION(BlueprintCallable, Category="Editor Assets")
 static bool RebuildEditorLocomotion(UBlendSpace1D* BlendSpace);
private:
 UPROPERTY() TObjectPtr<UBlendSpace1D> Locomotion;
};
