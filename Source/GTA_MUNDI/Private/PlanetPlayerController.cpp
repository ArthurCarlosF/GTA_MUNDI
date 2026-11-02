#include "PlanetPlayerController.h"
#include "PlanetGameMode.h"
#include "GeoWorldActor.h"
#include "Engine/World.h"
void APlanetPlayerController::ExpandWorld(float R){if(auto M=GetWorld()->GetAuthGameMode<APlanetGameMode>())if(M->GeoWorld)M->GeoWorld->ExpandWorld(R);}
void APlanetPlayerController::Visit(FString Name){if(auto M=GetWorld()->GetAuthGameMode<APlanetGameMode>())if(M->GeoWorld)M->GeoWorld->TeleportToLandmark(Name);}
void APlanetPlayerController::SaveWorld(){if(auto M=GetWorld()->GetAuthGameMode<APlanetGameMode>())if(M->GeoWorld)M->GeoWorld->SaveState();}
