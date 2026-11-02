#include "GeoWorldActor.h"
#include "PlanetGameMode.h"
#include "ProceduralMeshComponent.h"
#include "KismetProceduralMeshLibrary.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Engine/World.h"

namespace {
bool ReadJson(const FString& File,TSharedPtr<FJsonObject>& Out){FString S;return FFileHelper::LoadFileToString(S,*File)&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S),Out)&&Out.IsValid();}
FVector JsonVector(const TArray<TSharedPtr<FJsonValue>>& A){return FVector(A[0]->AsNumber(),A[1]->AsNumber(),A[2]->AsNumber());}
void Section(UProceduralMeshComponent* Mesh,int32 Index,const TSharedPtr<FJsonObject>& Json,UMaterialInterface* Material){
 TArray<FVector> V;TArray<int32> I;TArray<FVector2D> UV;TArray<FColor> C;TArray<FVector> Normals;TArray<FProcMeshTangent> Tangents;
 auto Color=Json->GetArrayField(TEXT("color"));FColor Tint(uint8(Color[0]->AsNumber()),uint8(Color[1]->AsNumber()),uint8(Color[2]->AsNumber()));
 for(const auto& Item:Json->GetArrayField(TEXT("vertices"))){FVector E=JsonVector(Item->AsArray());auto U=Planet::enuToUnreal({E.X,E.Y,E.Z});FVector P=FVector(U.x,U.y,U.z)*100;V.Add(P);UV.Add(FVector2D(P.X/500,P.Y/500));C.Add(Tint);}
 for(const auto& Item:Json->GetArrayField(TEXT("indices")))I.Add(int32(Item->AsNumber()));
 if(V.Num()==0||I.Num()==0)return;
 // Reflecting ENU north into Unreal south reverses triangle winding.
 // Preserve outward normals for lighting and one-sided collision queries.
 for(int32 Triangle=0;Triangle+2<I.Num();Triangle+=3)Swap(I[Triangle+1],I[Triangle+2]);
 // These color-only meshes do not need UV seam welding. The general Kismet
 // helper scans all vertices for every triangle corner, stalling large roads.
 // Accumulate indexed, area-weighted normals in linear time instead.
 Normals.SetNumZeroed(V.Num());Tangents.Reserve(V.Num());
 for(int32 Triangle=0;Triangle+2<I.Num();Triangle+=3){
  int32 A=I[Triangle],B=I[Triangle+1],D=I[Triangle+2];
  FVector Face=FVector::CrossProduct(V[D]-V[A],V[B]-V[A]);
  Normals[A]+=Face;Normals[B]+=Face;Normals[D]+=Face;
 }
 for(FVector& Normal:Normals){
  Normal=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
  FVector Tangent=FVector::VectorPlaneProject(FVector::ForwardVector,Normal).GetSafeNormal();
  if(Tangent.IsNearlyZero())Tangent=FVector::VectorPlaneProject(FVector::RightVector,Normal).GetSafeNormal();
  Tangents.Add(FProcMeshTangent(Tangent,false));
 }
 Mesh->CreateMeshSection(Index,V,I,Normals,UV,C,Tangents,true);if(Material)Mesh->SetMaterial(Index,Material);
}
}
AGeoWorldActor::AGeoWorldActor(){PrimaryActorTick.bCanEverTick=true;}
bool AGeoWorldActor::Initialize(APlanetGameMode* InMode){
 Mode=InMode;TSharedPtr<FJsonObject> Manifest;if(!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated/world.json"),Manifest))return false;
 Material=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Materials/M_World.M_World"));
 for(const auto& Item:Manifest->GetArrayField(TEXT("tiles"))){auto J=Item->AsObject();FTile T;T.Id=J->GetStringField(TEXT("id"));T.File=J->GetStringField(TEXT("file"));T.Anchor=JsonVector(J->GetArrayField(TEXT("anchor")));T.Center=Mode->FromGeo({T.Anchor.X,T.Anchor.Y,T.Anchor.Z});Tiles.Add(T);}
 Landmarks=Manifest->GetArrayField(TEXT("landmarks"));TSharedPtr<FJsonObject> State;
 if(ReadJson(FPaths::ProjectSavedDir()/TEXT("game_state.json"),State))for(const auto& V:State->GetArrayField(TEXT("removed_buildings")))Removed.Add(V->AsString());
 // Spawn tile first so the pawn does not fall through an unloaded surface.
 for(const FTile& T:Tiles)if(FMath::Abs(T.Anchor.X-Mode->StartGeo.lat)<.00251&&FMath::Abs(T.Anchor.Y-Mode->StartGeo.lon)<.00251){LoadTile(T);break;}
 return true;
}
void AGeoWorldActor::LoadTile(const FTile& T){
 if(Loaded.Contains(T.Id))return;TSharedPtr<FJsonObject> Data;if(!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated")/T.File,Data))return;
 auto Actor=GetWorld()->SpawnActor<AActor>();
 auto Root=NewObject<USceneComponent>(Actor);Actor->SetRootComponent(Root);Root->RegisterComponent();
 FVector Position=Mode->FromGeo({T.Anchor.X,T.Anchor.Y,T.Anchor.Z});Planet::Frame TileFrame(Mode->Earth,{T.Anchor.X,T.Anchor.Y,T.Anchor.Z});
 auto Axis=[this](Planet::Vec V){auto L=Planet::enuToUnreal(Mode->LocalFrame->localVector(V));return FVector(L.x,L.y,L.z);};
 FQuat Rotation=FRotationMatrix::MakeFromXZ(Axis(TileFrame.east),Axis(TileFrame.up)).ToQuat();Actor->SetActorLocationAndRotation(Position,Rotation);
 auto Terrain=NewObject<UProceduralMeshComponent>(Actor);Terrain->SetupAttachment(Root);Terrain->bUseAsyncCooking=Loaded.Num()>0;Terrain->RegisterComponent();Terrain->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
 int Index=0;for(const auto& S:Data->GetArrayField(TEXT("sections")))Section(Terrain,Index++,S->AsObject(),Material);
 TArray<TWeakObjectPtr<AActor>> ChildActors;
 for(const auto& Entry:Data->GetArrayField(TEXT("buildings"))){auto J=Entry->AsObject();FString Id=J->GetStringField(TEXT("id"));if(Removed.Contains(Id))continue;
  auto Building=GetWorld()->SpawnActor<AActor>();Building->Tags.Add(FName(*Id));Building->Tags.Add(TEXT("GeoBuilding"));
  auto Mesh=NewObject<UProceduralMeshComponent>(Building);Building->SetRootComponent(Mesh);Mesh->bUseAsyncCooking=true;Mesh->RegisterComponent();Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
  Building->SetActorTransform(Actor->GetActorTransform());Section(Mesh,0,J,Material);ChildActors.Add(Building);
 }
 Loaded.Add(T.Id,Actor);Buildings.Add(T.Id,MoveTemp(ChildActors));
}
void AGeoWorldActor::Tick(float dt){
 Super::Tick(dt);if(!Mode)return;Accumulator+=dt;if(Accumulator<.08f)return;Accumulator=0;
 auto PC=GetWorld()->GetFirstPlayerController();if(!PC||!PC->GetPawn())return;
 FVector P=PC->GetPawn()->GetActorLocation();FVector AbsoluteP=P+FVector(GetWorld()->OriginLocation);
 const FTile* Nearest=nullptr;double Best=TNumericLimits<double>::Max();
 for(const FTile& T:Tiles){double Distance=FVector::Dist2D(AbsoluteP,T.Center);double OriginDistance=T.Center.Size2D();
  if(Distance<StreamRadius*100+45000&&OriginDistance<WorldRadius*100+45000&&!Loaded.Contains(T.Id)&&Distance<Best){Best=Distance;Nearest=&T;}
 }
 if(Nearest)LoadTile(*Nearest);
 TArray<FString> Evict;
 for(auto& Pair:Loaded){if(FVector::Dist2D(P,Pair.Value->GetActorLocation())>(StreamRadius+900)*100)Evict.Add(Pair.Key);}
 for(const FString& Id:Evict){if(auto Group=Buildings.Find(Id))for(auto& B:*Group)if(B.IsValid())B->Destroy();Buildings.Remove(Id);Loaded[Id]->Destroy();Loaded.Remove(Id);}
 if(P.Size2D()>200000){FIntVector Shift(FMath::RoundToInt(P.X),FMath::RoundToInt(P.Y),0);GetWorld()->SetNewWorldOrigin(GetWorld()->OriginLocation+Shift);}
}
void AGeoWorldActor::ExpandWorld(double Meters){WorldRadius=FMath::Clamp(Meters,250.,25000.);}
bool AGeoWorldActor::TeleportToLandmark(const FString& Name){
 for(const auto& V:Landmarks){auto J=V->AsObject();if(J->GetStringField(TEXT("name")).Contains(Name,ESearchCase::IgnoreCase)){
  double H;if(!J->TryGetNumberField(TEXT("height_ellipsoid_m"),H))continue;
  FVector Target=Mode->FromGeo({J->GetNumberField(TEXT("lat")),J->GetNumberField(TEXT("lon")),H});
  for(const FTile& T:Tiles)if(FVector::Dist2D(T.Center,Target+FVector(GetWorld()->OriginLocation))<65000)LoadTile(T);
  if(auto P=GetWorld()->GetFirstPlayerController()->GetPawn()){P->SetActorLocation(Target+FVector(0,0,1500));return true;}
 }}return false;
}
void AGeoWorldActor::RemoveBuilding(AActor* Building){if(!Building||!Building->ActorHasTag(TEXT("GeoBuilding")))return;Removed.Add(Building->Tags[0].ToString());Building->Destroy();SaveState();}
void AGeoWorldActor::SaveState(){
 TSharedRef<FJsonObject> J=MakeShared<FJsonObject>();TArray<TSharedPtr<FJsonValue>> Values;for(const auto& Id:Removed)Values.Add(MakeShared<FJsonValueString>(Id));J->SetArrayField(TEXT("removed_buildings"),Values);
 FString Text;FJsonSerializer::Serialize(J,TJsonWriterFactory<>::Create(&Text));FString Destination=FPaths::ProjectSavedDir()/TEXT("game_state.json"),Temp=Destination+TEXT(".tmp");
 IFileManager::Get().MakeDirectory(*FPaths::ProjectSavedDir(),true);if(FFileHelper::SaveStringToFile(Text,*Temp))IFileManager::Get().Move(*Destination,*Temp,true,true);
}
