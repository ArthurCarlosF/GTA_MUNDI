#include "PlanetHUD.h"
#include "PlanetWorldState.h"
#include "GameFramework/PlayerState.h"
#include "PlanetVehicle.h"
#include "GeoWorldActor.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"
#include "SatelliteMinimap.h"
#include "PlanetCore/Minimap.h"
#include "Engine/Texture2D.h"
void APlanetHUD::DrawHUD(){Super::DrawHUD();if(!Canvas)return;
 DrawRect(FLinearColor(0.015,.025,.035,.85),20,20,650,165);
 DrawText(TEXT("GTA MUNDI  /  INDUSTRIAL - BARREIRO"),FColor(220,230,240),36,30,nullptr,1.4);
 DrawText(TEXT("WASD mover  |  mouse camera  |  Shift correr  |  Espaco pular/frear"),FColor::White,36,61);
 DrawText(TEXT("E entrar/sair do carro  |  F remover construcao (salvo)  |  R recuperar"),FColor::White,36,82);
 auto Mode=GetWorld()->GetGameState<APlanetWorldState>();auto Pawn=PlayerOwner?PlayerOwner->GetPawn():nullptr;
 if(Mode&&Pawn){auto G=Mode->ToGeo(Pawn->GetActorLocation());
  DrawText(FString::Printf(TEXT("%.6f, %.6f  |  %.1f m  |  %d/%d regioes"),G.lat,G.lon,G.alt,Mode->GeoWorld?Mode->GeoWorld->LoadedCount():0,Mode->GeoWorld?Mode->GeoWorld->TotalCount():0),FColor(139,214,185),36,110);
  FString RoadName,RoadDetails;
  if(Mode->GeoWorld&&Mode->GeoWorld->RoadAt(Pawn->GetActorLocation(),RoadName,RoadDetails)){
   DrawText(RoadName,FColor(235,239,243),36,132,nullptr,.95f);DrawText(RoadDetails,FColor(185,210,221),36,155,nullptr,.88f);
  }else DrawText(TEXT("Sem via identificada por perto"),FColor(185,210,221),36,142,nullptr,.9f);
  if(auto V=Cast<APlanetVehicle>(Pawn))DrawText(FString::Printf(TEXT("%.0f km/h"),V->SpeedKmh()),FColor::White,Canvas->SizeX-180,Canvas->SizeY-MinimapSize()-110,nullptr,2);
 }
 if(Mode){DrawText(FString::Printf(TEXT("Jogadores: %d / 8"),Mode->PlayerArray.Num()),FColor::White,Canvas->SizeX-230,24);int32 Row=0;for(auto Player:Mode->PlayerArray)if(Player){DrawText(Player->GetPlayerName(),FColor(200,220,230),Canvas->SizeX-230,46+18*Row++);}}
 DrawText(TEXT("Map data: (c) OpenStreetMap contributors | ODbL | openstreetmap.org/copyright"),FColor(200,208,213),24,Canvas->SizeY-52);
 DrawText(TEXT("Ruas: Pref. Contagem/PBH | Referencias: (c) Grab/KartaView, CC BY-SA 4.0"),FColor(200,208,213),24,Canvas->SizeY-72,nullptr,.8f);
 DrawText(TEXT("Copernicus DEM: (c) DLR e.V. 2010-2014 / (c) Airbus Defence and Space GmbH 2014-2018"),FColor(200,208,213),24,Canvas->SizeY-32);
 DrawMinimap();
}

float APlanetHUD::MinimapSize() const {return Canvas?FMath::Clamp(FMath::Min(Canvas->SizeX*.26f,Canvas->SizeY*.36f),160.f,320.f):260.f;}
int32 APlanetHUD::MinimapLoadedTiles() const {return Satellite?Satellite->CachedCount():0;}

void APlanetHUD::DrawMinimap() {
 auto State=GetWorld()->GetGameState<APlanetWorldState>();auto Pawn=PlayerOwner?PlayerOwner->GetPawn():nullptr;
 if(!State||!Pawn)return;
 if(!Satellite)Satellite=NewObject<USatelliteMinimap>(this);
 const auto Geo=State->ToGeo(Pawn->GetActorLocation());
 const auto Center=Planet::Minimap::project(Geo.lat,Geo.lon);
 LastMinimapCenter=FVector2D(Center.x,Center.y);
 const float Size=MinimapSize(),X=Canvas->SizeX-Size-24,Y=Canvas->SizeY-Size-55;
 // Fixed north, 500 ground metres across. Mercator scale is corrected for latitude.
 const double TileSize=Planet::Minimap::metersPerPixel(Geo.lat)*256.*Size/500.;
 const double Left=Center.x-Size/(2.*TileSize),Top=Center.y-Size/(2.*TileSize);
 DrawRect(FLinearColor(.012,.02,.027,.96),X-5,Y-29,Size+10,Size+60);
 DrawText(TEXT("VISTA AEREA"),FColor(225,234,240),X+5,Y-23,nullptr,.95f);
 DrawRect(FLinearColor(.045,.065,.075,1),X,Y,Size,Size);
 VisibleMinimapTiles=0;
 for(int32 Row=int32(FMath::FloorToDouble(Top));Row<=int32(FMath::FloorToDouble(Top+Size/TileSize));++Row)
  for(int32 Col=int32(FMath::FloorToDouble(Left));Col<=int32(FMath::FloorToDouble(Left+Size/TileSize));++Col) {
   // Prioritize the newer photo, with PBH below transparent municipal edges.
   UTexture2D* Images[2];Images[1]=Satellite->Tile(1,Col,Row);Images[0]=Satellite->Tile(0,Col,Row);
   const double TileX=(Col-Left)*TileSize,TileY=(Row-Top)*TileSize;
   const double A=FMath::Max(0.,TileX),B=FMath::Max(0.,TileY),C=FMath::Min(double(Size),TileX+TileSize),D=FMath::Min(double(Size),TileY+TileSize);
   for(auto Image:Images)if(Image) {
    DrawTexture(Image,X+A,Y+B,C-A,D-B,(A-TileX)/TileSize,(B-TileY)/TileSize,(C-A)/TileSize,(D-B)/TileSize);
    ++VisibleMinimapTiles;
   }
  }
 if(VisibleMinimapTiles==0)DrawText(Satellite->PendingCount()?TEXT("Carregando imagem aerea..."):TEXT("Imagem aerea indisponivel"),FColor(210,222,230),X+9,Y+Size*.62f,nullptr,.8f);
 const auto Ahead=State->ToGeo(Pawn->GetActorLocation()+Pawn->GetActorForwardVector()*100.);
 const auto Heading=Planet::Minimap::project(Ahead.lat,Ahead.lon);
 FVector2D Direction(Heading.x-Center.x,Heading.y-Center.y);Direction.Normalize();LastMinimapDirection=Direction;
 const FVector2D Middle(X+Size*.5,Y+Size*.5),Side(-Direction.Y,Direction.X);
 auto Arrow=[this,Middle,Direction,Side](double Length,const FLinearColor& Color) {
  FCanvasUVTri Tri;Tri.V0_Pos=Middle+Direction*Length;Tri.V1_Pos=Middle-Direction*Length*.65+Side*Length*.65;Tri.V2_Pos=Middle-Direction*Length*.65-Side*Length*.65;
  Tri.V0_Color=Tri.V1_Color=Tri.V2_Color=Color;Canvas->K2_DrawTriangle(nullptr,{Tri});
 };
 Arrow(12,FLinearColor(.01,.025,.04,1));Arrow(9,FLinearColor(.15,.88,1,1));
 DrawRect(FLinearColor(.02,.035,.05,.8),X+Size-27,Y+6,21,25);
 DrawText(TEXT("N"),FColor::White,X+Size-23,Y+8,nullptr,1.15f);
 const float ScaleWidth=Size/5.;
 DrawRect(FLinearColor::Black,X+10,Y+Size-17,ScaleWidth+2,5);
 DrawRect(FLinearColor::White,X+11,Y+Size-16,ScaleWidth,3);
 DrawText(TEXT("100 m"),FColor::White,X+11,Y+Size-34,nullptr,.8f);
 DrawText(TEXT("Fotos: Pref. Contagem 2023 / PBH 2015"),FColor(200,215,223),X+3,Y+Size+7,nullptr,.67f);
 DrawText(TEXT("Norte fixo  |  Sua posicao e direcao"),FColor(144,215,224),X+3,Y+Size+21,nullptr,.72f);
}
