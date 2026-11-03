#include "PlanetPlayerController.h"
#include "PlanetWorldState.h"
#include "GeoWorldActor.h"
#include "Engine/World.h"
void APlanetPlayerController::ExpandWorld(float R){if(auto M=GetWorld()->GetGameState<APlanetWorldState>())if(M->GeoWorld&&FMath::IsFinite(R))M->GeoWorld->ExpandWorld(R);}
void APlanetPlayerController::Visit(FString Name){if(!HasAuthority()){ServerVisit(Name);return;}if(Name.Len()>128||GetWorld()->TimeSeconds-LastVisit<2)return;LastVisit=GetWorld()->TimeSeconds;if(auto M=GetWorld()->GetGameState<APlanetWorldState>())if(M->GeoWorld)M->GeoWorld->TeleportToLandmark(Name,GetPawn());}
void APlanetPlayerController::ServerVisit_Implementation(const FString& Name){Visit(Name);}
void APlanetPlayerController::SaveWorld(){if(auto M=GetWorld()->GetGameState<APlanetWorldState>())if(M->GeoWorld)M->GeoWorld->SaveState();}
