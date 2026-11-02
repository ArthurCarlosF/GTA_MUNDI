#include "PlanetHUD.h"
#include "PlanetGameMode.h"
#include "PlanetVehicle.h"
#include "GeoWorldActor.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"
void APlanetHUD::DrawHUD(){Super::DrawHUD();if(!Canvas)return;
 DrawRect(FLinearColor(0.015,.025,.035,.85),20,20,650,125);
 DrawText(TEXT("GTA MUNDI  /  INDUSTRIAL - BARREIRO"),FColor(220,230,240),36,30,nullptr,1.4);
 DrawText(TEXT("WASD mover  |  mouse camera  |  Shift correr  |  Espaco pular/frear"),FColor::White,36,61);
 DrawText(TEXT("E entrar/sair do carro  |  F remover construcao (salvo)  |  R recuperar"),FColor::White,36,82);
 auto Mode=GetWorld()->GetAuthGameMode<APlanetGameMode>();auto Pawn=PlayerOwner?PlayerOwner->GetPawn():nullptr;
 if(Mode&&Pawn){auto G=Mode->ToGeo(Pawn->GetActorLocation());
  DrawText(FString::Printf(TEXT("%.6f, %.6f  |  %.1f m  |  %d/%d regioes"),G.lat,G.lon,G.alt,Mode->GeoWorld?Mode->GeoWorld->LoadedCount():0,Mode->GeoWorld?Mode->GeoWorld->TotalCount():0),FColor(139,214,185),36,110);
  if(auto V=Cast<APlanetVehicle>(Pawn))DrawText(FString::Printf(TEXT("%.0f km/h"),V->SpeedKmh()),FColor::White,Canvas->SizeX-180,Canvas->SizeY-90,nullptr,2);
 }
 DrawText(TEXT("Dados: OpenStreetMap contributors / ODbL | Copernicus DEM (DLR / Airbus)"),FColor(200,208,213),24,Canvas->SizeY-36);
}
