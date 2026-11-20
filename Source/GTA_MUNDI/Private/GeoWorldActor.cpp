#include "GeoWorldActor.h"
#include "PlanetWorldState.h"
#include "ProceduralMeshComponent.h"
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
struct FGeoMeshData {
 TArray<FVector> Vertices;
 TArray<int32> Indices;
 TArray<FVector2D> UV;
 TArray<FColor> Colors;

 void Append(const TSharedPtr<FJsonObject>& Json) {
  const auto& Positions=Json->GetArrayField(TEXT("vertices"));
  const auto& Triangles=Json->GetArrayField(TEXT("indices"));
  if(Positions.IsEmpty()||Triangles.IsEmpty())return;

  const int32 Offset=Vertices.Num();
  const FVector RGB=JsonVector(Json->GetArrayField(TEXT("color")));
  const FColor Tint(uint8(RGB.X),uint8(RGB.Y),uint8(RGB.Z));
  const TArray<TSharedPtr<FJsonValue>>* VertexColors=nullptr;
  Json->TryGetArrayField(TEXT("vertex_colors"),VertexColors);
  const bool HasVertexColors=VertexColors&&VertexColors->Num()==Positions.Num();
  for(int32 Index=0;Index<Positions.Num();++Index) {
   const FVector ENU=JsonVector(Positions[Index]->AsArray());
   const auto ESU=Planet::enuToUnreal({ENU.X,ENU.Y,ENU.Z});
   const FVector Point=FVector(ESU.x,ESU.y,ESU.z)*100;
   Vertices.Add(Point);
   UV.Emplace(Point.X/500,Point.Y/500);
   FColor Color=Tint;
   if(HasVertexColors) {
    const auto& Channels=(*VertexColors)[Index]->AsArray();
    if(Channels.Num()==3)Color=FColor(uint8(Channels[0]->AsNumber()),uint8(Channels[1]->AsNumber()),uint8(Channels[2]->AsNumber()));
   }
   Colors.Add(Color);
  }
  // Reflecting ENU north into Unreal south reverses winding.
  for(int32 Triangle=0;Triangle+2<Triangles.Num();Triangle+=3) {
   Indices.Add(Offset+int32(Triangles[Triangle]->AsNumber()));
   Indices.Add(Offset+int32(Triangles[Triangle+2]->AsNumber()));
   Indices.Add(Offset+int32(Triangles[Triangle+1]->AsNumber()));
  }
 }

 void Create(UProceduralMeshComponent* Mesh,UMaterialInterface* Material,bool Collision=true) const {
  if(Indices.IsEmpty())return;
  TArray<FVector> Normals;
  Normals.Init(FVector::ZeroVector,Vertices.Num());
  // Indexed, area-weighted normals avoid the general tangent helper's vertex search.
  for(int32 Triangle=0;Triangle+2<Indices.Num();Triangle+=3) {
   const int32 A=Indices[Triangle],B=Indices[Triangle+1],C=Indices[Triangle+2];
   const FVector Face=FVector::CrossProduct(Vertices[C]-Vertices[A],Vertices[B]-Vertices[A]);
   Normals[A]+=Face;
   Normals[B]+=Face;
   Normals[C]+=Face;
  }
  TArray<FProcMeshTangent> Tangents;
  Tangents.Reserve(Vertices.Num());
  for(FVector& Normal:Normals) {
   Normal=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
   FVector Tangent=FVector::VectorPlaneProject(FVector::ForwardVector,Normal).GetSafeNormal();
   if(Tangent.IsNearlyZero())Tangent=FVector::VectorPlaneProject(FVector::RightVector,Normal).GetSafeNormal();
   Tangents.Emplace(Tangent,false);
  }
  Mesh->CreateMeshSection(0,Vertices,Indices,Normals,UV,Colors,Tangents,Collision);
  if(Material)Mesh->SetMaterial(0,Material);
 }
};
}
AGeoWorldActor::AGeoWorldActor(){PrimaryActorTick.bCanEverTick=true;}
bool AGeoWorldActor::Initialize(APlanetWorldState* InMode){
 Mode=InMode;TSharedPtr<FJsonObject> Manifest;if(!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated/world.json"),Manifest))return false;
 Material=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Materials/M_World.M_World"));
 for(const auto& Item:Manifest->GetArrayField(TEXT("tiles"))){auto J=Item->AsObject();FTile T;T.Id=J->GetStringField(TEXT("id"));T.File=J->GetStringField(TEXT("file"));J->TryGetStringField(TEXT("road_file"),T.RoadFile);T.Anchor=JsonVector(J->GetArrayField(TEXT("anchor")));T.Center=Mode->FromGeo({T.Anchor.X,T.Anchor.Y,T.Anchor.Z});Tiles.Add(T);}
 Landmarks=Manifest->GetArrayField(TEXT("landmarks"));TSharedPtr<FJsonObject> State;
 if(GetNetMode()!=NM_Client&&ReadJson(FPaths::ProjectSavedDir()/TEXT("game_state.json"),State))for(const auto& V:State->GetArrayField(TEXT("removed_buildings"))){Removed.Add(V->AsString());Mode->RecordRemoval(V->AsString());}
 // Spawn tile first so the pawn does not fall through an unloaded surface.
 for(const FTile& T:Tiles)if(FMath::Abs(T.Anchor.X-Mode->StartGeo.lat)<.00251&&FMath::Abs(T.Anchor.Y-Mode->StartGeo.lon)<.00251){LoadTile(T);break;}
 return true;
}
void AGeoWorldActor::LoadTile(const FTile& T,bool Synchronous){
 if(Loaded.Contains(T.Id))return;TSharedPtr<FJsonObject> Data;if(!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated")/T.File,Data))return;
 auto Actor=GetWorld()->SpawnActor<AActor>();
 auto Root=NewObject<USceneComponent>(Actor);Actor->SetRootComponent(Root);Root->RegisterComponent();
 FVector Position=Mode->FromGeo({T.Anchor.X,T.Anchor.Y,T.Anchor.Z});Planet::Frame TileFrame(Mode->Earth,{T.Anchor.X,T.Anchor.Y,T.Anchor.Z});
 auto Axis=[this](Planet::Vec V){auto L=Planet::enuToUnreal(Mode->LocalFrame->localVector(V));return FVector(L.x,L.y,L.z);};
 FQuat Rotation=FRotationMatrix::MakeFromXZ(Axis(TileFrame.east),Axis(TileFrame.up)).ToQuat();Actor->SetActorLocationAndRotation(Position,Rotation);
 // Geographic ground never moves relative to its tile. Treating it as a movable
 // base makes client movement depend on a local-only component reference.
 Root->SetMobility(EComponentMobility::Static);
 auto Terrain=NewObject<UProceduralMeshComponent>(Actor);Terrain->SetupAttachment(Root);Terrain->SetMobility(EComponentMobility::Static);Terrain->bUseAsyncCooking=Loaded.Num()>0&&!Synchronous;Terrain->RegisterComponent();Terrain->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
 TSharedPtr<FJsonObject> RoadData;
 const bool HasRoadOverlay=!T.RoadFile.IsEmpty()&&ReadJson(FPaths::ProjectDir()/TEXT("Data/generated")/T.RoadFile,RoadData);
 if(!T.RoadFile.IsEmpty()&&!HasRoadOverlay)UE_LOG(LogTemp,Warning,TEXT("Road overlay unavailable for %s; preserving baseline roads"),*T.Id);
 {
  // Static tile layers share a material. Build them together so Chaos cooks collision once per tile.
  FGeoMeshData TileMesh;
  for(const auto& Layer:Data->GetArrayField(TEXT("sections"))) {
   auto Json=Layer->AsObject();FString Kind;Json->TryGetStringField(TEXT("kind"),Kind);
   if(HasRoadOverlay&&Kind==TEXT("roads"))continue;
   TileMesh.Append(Json);
  }
  TileMesh.Create(Terrain,Material);
 }
 if(HasRoadOverlay)for(const auto& Layer:RoadData->GetArrayField(TEXT("sections"))) {
  auto Json=Layer->AsObject();const FString Kind=Json->GetStringField(TEXT("kind")),Path=Json->GetStringField(TEXT("material"));
  UMaterialInterface* RoadMaterial=nullptr;
  if(auto Cached=RoadMaterials.Find(Path))RoadMaterial=*Cached;
  else {
   RoadMaterial=LoadObject<UMaterialInterface>(nullptr,*Path);
   if(RoadMaterial)RoadMaterials.Add(Path,RoadMaterial);
   else UE_LOG(LogTemp,Error,TEXT("Missing road material %s; prepare and cook road assets"),*Path);
  }
  auto Road=NewObject<UProceduralMeshComponent>(Actor);Road->SetupAttachment(Root);Road->SetMobility(EComponentMobility::Static);Road->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  Road->SetCastShadow(false);Road->ComponentTags.Add(TEXT("RoadSurface"));Road->ComponentTags.Add(FName(*Kind));Road->RegisterComponent();
  FGeoMeshData Mesh;Mesh.Append(Json);Mesh.Create(Road,RoadMaterial?RoadMaterial:Material.Get(),false);
 }
 TArray<TWeakObjectPtr<AActor>> ChildActors;
 for(const auto& Entry:Data->GetArrayField(TEXT("buildings"))){auto J=Entry->AsObject();FString Id=J->GetStringField(TEXT("id"));if(Removed.Contains(Id))continue;
  auto Building=GetWorld()->SpawnActor<AActor>();Building->Tags.Add(FName(*Id));Building->Tags.Add(TEXT("GeoBuilding"));
  auto Mesh=NewObject<UProceduralMeshComponent>(Building);Building->SetRootComponent(Mesh);Mesh->SetMobility(EComponentMobility::Static);Mesh->bUseAsyncCooking=true;
  Building->SetActorTransform(Actor->GetActorTransform());
  Mesh->RegisterComponent();Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
  FGeoMeshData BuildingMesh;
  BuildingMesh.Append(J);
  BuildingMesh.Create(Mesh,Material);
  ChildActors.Add(Building);
 }
 Loaded.Add(T.Id,Actor);Buildings.Add(T.Id,MoveTemp(ChildActors));
}
void AGeoWorldActor::Tick(float dt){
 Super::Tick(dt);if(!Mode)return;Accumulator+=dt;if(Accumulator<.08f)return;Accumulator=0;
 TArray<FVector> Viewpoints;
 for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It){auto PC=It->Get();if(PC&&PC->GetPawn()&&(GetNetMode()!=NM_Client||PC->IsLocalController()))Viewpoints.Add(PC->GetPawn()->GetActorLocation());}
 if(Viewpoints.IsEmpty())Viewpoints.Add(FVector::ZeroVector);
 FVector P=Viewpoints[0];
 auto DistanceToPlayers=[&Viewpoints](FVector Point){double Minimum=TNumericLimits<double>::Max();for(const FVector& View:Viewpoints)Minimum=FMath::Min(Minimum,FVector::Dist2D(View,Point));return Minimum;};
 const FTile* Nearest=nullptr;double Best=TNumericLimits<double>::Max();
 for(const FTile& T:Tiles){double Distance=DistanceToPlayers(T.Center-FVector(GetWorld()->OriginLocation));double OriginDistance=T.Center.Size2D();
  if(Distance<StreamRadius*100+45000&&OriginDistance<WorldRadius*100+45000&&!Loaded.Contains(T.Id)&&Distance<Best){Best=Distance;Nearest=&T;}
 }
 if(Nearest)LoadTile(*Nearest);
 TArray<FString> Evict;
 for(auto& Pair:Loaded){if(DistanceToPlayers(Pair.Value->GetActorLocation())>(StreamRadius+900)*100)Evict.Add(Pair.Key);}
 for(const FString& Id:Evict){if(auto Group=Buildings.Find(Id))for(auto& B:*Group)if(B.IsValid())B->Destroy();Buildings.Remove(Id);Loaded[Id]->Destroy();Loaded.Remove(Id);}
 if(GetNetMode()==NM_Standalone&&P.Size2D()>200000){FIntVector Shift(FMath::RoundToInt(P.X),FMath::RoundToInt(P.Y),0);GetWorld()->SetNewWorldOrigin(GetWorld()->OriginLocation+Shift);}
}
bool AGeoWorldActor::EnsureLoadedAt(FVector Position){double Best=TNumericLimits<double>::Max();const FTile* Nearest=nullptr;for(const FTile& Tile:Tiles){double Distance=FVector::DistSquared2D(Position+FVector(GetWorld()->OriginLocation),Tile.Center);if(Distance<Best){Best=Distance;Nearest=&Tile;}}if(!Nearest||Best>75000.*75000.)return false;LoadTile(*Nearest,true);return Loaded.Contains(Nearest->Id);}
void AGeoWorldActor::ExpandWorld(double Meters){WorldRadius=FMath::Clamp(Meters,250.,25000.);}
bool AGeoWorldActor::TeleportToLandmark(const FString& Name,APawn* TargetPawn){
 for(const auto& V:Landmarks){auto J=V->AsObject();if(J->GetStringField(TEXT("name")).Contains(Name,ESearchCase::IgnoreCase)){
  double H;if(!J->TryGetNumberField(TEXT("height_ellipsoid_m"),H))continue;
  FVector Target=Mode->FromGeo({J->GetNumberField(TEXT("lat")),J->GetNumberField(TEXT("lon")),H});
  for(const FTile& T:Tiles)if(FVector::Dist2D(T.Center,Target+FVector(GetWorld()->OriginLocation))<65000)LoadTile(T);
  auto PC=GetWorld()->GetFirstPlayerController();auto P=TargetPawn?TargetPawn:(PC?PC->GetPawn():nullptr);if(P){P->SetActorLocation(Target+FVector(0,0,1500));return true;}
 }}return false;
}
void AGeoWorldActor::RemoveBuilding(AActor* Building){if(GetNetMode()==NM_Client||!Building||!Building->ActorHasTag(TEXT("GeoBuilding")))return;FString Id=Building->Tags[0].ToString();Removed.Add(Id);Mode->RecordRemoval(Id);Building->Destroy();SaveState();}
void AGeoWorldActor::ApplyRemoved(const TArray<FString>& Ids){for(const FString& Id:Ids)Removed.Add(Id);for(auto& Group:Buildings)for(auto& Building:Group.Value)if(Building.IsValid()&&Removed.Contains(Building->Tags[0].ToString()))Building->Destroy();}
void AGeoWorldActor::SaveState(){
 if(GetNetMode()==NM_Client)return;
 TSharedRef<FJsonObject> J=MakeShared<FJsonObject>();TArray<TSharedPtr<FJsonValue>> Values;for(const auto& Id:Removed)Values.Add(MakeShared<FJsonValueString>(Id));J->SetArrayField(TEXT("removed_buildings"),Values);
 FString Text;FJsonSerializer::Serialize(J,TJsonWriterFactory<>::Create(&Text));FString Destination=FPaths::ProjectSavedDir()/TEXT("game_state.json"),Temp=Destination+TEXT(".tmp");
 IFileManager::Get().MakeDirectory(*FPaths::ProjectSavedDir(),true);if(FFileHelper::SaveStringToFile(Text,*Temp))IFileManager::Get().Move(*Destination,*Temp,true,true);
}
