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
 TSharedPtr<FJsonObject> Observations;
 if(ReadJson(FPaths::ProjectDir()/TEXT("Data/generated/road_observations.json"),Observations)){
  const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
  if(Observations->TryGetArrayField(TEXT("speed_observations"),Entries))for(const auto& Value:*Entries){auto J=Value->AsObject();
   const double Speed=J->GetNumberField(TEXT("maxspeed_kmh"));if(Speed>0&&Speed<=150){
    FSpeedObservation O;O.GeoSpeed=FVector(J->GetNumberField(TEXT("lat")),J->GetNumberField(TEXT("lon")),Speed);
    FString Provider,Date;J->TryGetStringField(TEXT("provider"),Provider);J->TryGetStringField(TEXT("date"),Date);
    O.Reference=Provider==TEXT("KartaView historical speed sign")?TEXT("Foto ")+Date.Left(4)+TEXT(" (pos. est.)"):TEXT("Fiscaliz. proxima");SpeedObservations.Add(MoveTemp(O));
   }
  }
 }
 for(const auto& Item:Manifest->GetArrayField(TEXT("tiles"))){auto J=Item->AsObject();FTile T;T.Id=J->GetStringField(TEXT("id"));T.File=J->GetStringField(TEXT("file"));J->TryGetStringField(TEXT("road_file"),T.RoadFile);J->TryGetStringField(TEXT("connection_file"),T.ConnectionFile);T.Anchor=JsonVector(J->GetArrayField(TEXT("anchor")));T.Center=Mode->FromGeo({T.Anchor.X,T.Anchor.Y,T.Anchor.Z});Tiles.Add(T);}
 Landmarks=Manifest->GetArrayField(TEXT("landmarks"));TSharedPtr<FJsonObject> State;
 if(GetNetMode()!=NM_Client&&ReadJson(FPaths::ProjectSavedDir()/TEXT("game_state.json"),State))for(const auto& V:State->GetArrayField(TEXT("removed_buildings"))){Removed.Add(V->AsString());Mode->RecordRemoval(V->AsString());}
 // Spawn tile first so the pawn does not fall through an unloaded surface.
 for(const FTile& T:Tiles)if(FMath::Abs(T.Anchor.X-Mode->StartGeo.lat)<.00251&&FMath::Abs(T.Anchor.Y-Mode->StartGeo.lon)<.00251){LoadTile(T);break;}
 return true;
}
void AGeoWorldActor::LoadTile(const FTile& T,bool Synchronous){
 if(Loaded.Contains(T.Id))return;TSharedPtr<FJsonObject> Data;if(!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated")/T.File,Data))return;
 TSharedPtr<FJsonObject> ConnectionData;
 if(!T.ConnectionFile.IsEmpty()&&!ReadJson(FPaths::ProjectDir()/TEXT("Data/generated")/T.ConnectionFile,ConnectionData)){
  UE_LOG(LogTemp,Error,TEXT("Missing physical connection tile %s; refusing an inconsistent collision world"),*T.Id);return;
 }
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
 if(HasRoadOverlay){
  const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
  if(RoadData->TryGetArrayField(TEXT("road_info"),Entries)){
   TArray<FRoadInfo> Infos;
   for(const auto& Value:*Entries){auto J=Value->AsObject();FRoadInfo Info;
    Info.Name=J->GetStringField(TEXT("name"));Info.Direction=J->GetStringField(TEXT("direction"));Info.EstimatedDirection=J->GetBoolField(TEXT("direction_estimated"));
    J->TryGetNumberField(TEXT("width_m"),Info.Width);J->TryGetNumberField(TEXT("maxspeed_kmh"),Info.Speed);double Count=0;J->TryGetNumberField(TEXT("lanes"),Count);Info.Lanes=int32(Count);
    for(const auto& Point:J->GetArrayField(TEXT("points"))){const auto& P=Point->AsArray();Info.Points.Emplace(P[0]->AsNumber()*100.,-P[1]->AsNumber()*100.);}
    if(Info.Points.Num()>1)Infos.Add(MoveTemp(Info));
   }
   RoadInfo.Add(T.Id,MoveTemp(Infos));
  }
 }
 {
  // Static tile layers share a material. Build them together so Chaos cooks collision once per tile.
  FGeoMeshData TileMesh;
  for(const auto& Layer:Data->GetArrayField(TEXT("sections"))) {
   auto Json=Layer->AsObject();FString Kind;Json->TryGetStringField(TEXT("kind"),Kind);
   if(HasRoadOverlay&&Kind==TEXT("roads"))continue;
   if(ConnectionData&&Kind==TEXT("terrain")){
    const TSharedPtr<FJsonObject>* Replacement=nullptr;
    if(ConnectionData->TryGetObjectField(TEXT("terrain_replacement"),Replacement)){TileMesh.Append(*Replacement);continue;}
   }
   TileMesh.Append(Json);
  }
  TileMesh.Create(Terrain,Material);
 }
 const TArray<TSharedPtr<FJsonValue>>* RenderedRoads=nullptr;
 if(HasRoadOverlay)RenderedRoads=&RoadData->GetArrayField(TEXT("sections"));
 if(ConnectionData)ConnectionData->TryGetArrayField(TEXT("road_sections"),RenderedRoads);
 if(RenderedRoads)for(const auto& Layer:*RenderedRoads) {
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
 if(ConnectionData)for(const auto& Layer:ConnectionData->GetArrayField(TEXT("sections"))){
  auto Json=Layer->AsObject();const FString Kind=Json->GetStringField(TEXT("kind"));FString Path;
  UMaterialInterface* SurfaceMaterial=Material.Get();
  if(Json->TryGetStringField(TEXT("material"),Path)){
   if(auto Cached=RoadMaterials.Find(Path))SurfaceMaterial=*Cached;
   else if(auto LoadedMaterial=LoadObject<UMaterialInterface>(nullptr,*Path)){RoadMaterials.Add(Path,LoadedMaterial);SurfaceMaterial=LoadedMaterial;}
   else UE_LOG(LogTemp,Error,TEXT("Missing connection material %s"),*Path);
  }
  auto Connection=NewObject<UProceduralMeshComponent>(Actor);Connection->SetupAttachment(Root);
  Connection->SetMobility(EComponentMobility::Static);Connection->bUseAsyncCooking=Loaded.Num()>0&&!Synchronous;
  Connection->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
  Connection->ComponentTags.Add(TEXT("PhysicalConnection"));Connection->ComponentTags.Add(FName(*Kind));Connection->RegisterComponent();
  FGeoMeshData Mesh;Mesh.Append(Json);Mesh.Create(Connection,SurfaceMaterial,true);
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
 for(const FString& Id:Evict){if(auto Group=Buildings.Find(Id))for(auto& B:*Group)if(B.IsValid())B->Destroy();Buildings.Remove(Id);RoadInfo.Remove(Id);Loaded[Id]->Destroy();Loaded.Remove(Id);}
 if(GetNetMode()==NM_Standalone&&P.Size2D()>200000){FIntVector Shift(FMath::RoundToInt(P.X),FMath::RoundToInt(P.Y),0);GetWorld()->SetNewWorldOrigin(GetWorld()->OriginLocation+Shift);}
}
bool AGeoWorldActor::EnsureLoadedAt(FVector Position){double Best=TNumericLimits<double>::Max();const FTile* Nearest=nullptr;for(const FTile& Tile:Tiles){double Distance=FVector::DistSquared2D(Position+FVector(GetWorld()->OriginLocation),Tile.Center);if(Distance<Best){Best=Distance;Nearest=&Tile;}}if(!Nearest||Best>75000.*75000.)return false;LoadTile(*Nearest,true);return Loaded.Contains(Nearest->Id);}
bool AGeoWorldActor::RoadAt(FVector Position,FString& Name,FString& Details) const {
 const FRoadInfo* Best=nullptr;double DistanceSquared=3500.*3500.;
 for(const auto& Pair:RoadInfo){auto Tile=Loaded.Find(Pair.Key);if(!Tile||!(*Tile)||FVector::DistSquared2D((*Tile)->GetActorLocation(),Position)>60000.*60000.)continue;
  const FVector Local=(*Tile)->GetActorTransform().InverseTransformPosition(Position);const FVector2D P(Local.X,Local.Y);
  for(const auto& Info:Pair.Value)for(int32 I=1;I<Info.Points.Num();++I){const FVector2D A=Info.Points[I-1],Delta=Info.Points[I]-A;
   const double Denominator=Delta.SizeSquared();if(Denominator<.001)continue;
   const double Along=FMath::Clamp(FVector2D::DotProduct(P-A,Delta)/Denominator,0.,1.);
   const double D=FVector2D::DistSquared(P,A+Delta*Along);if(D<DistanceSquared){DistanceSquared=D;Best=&Info;}
  }
 }
 if(!Best)return false;
 const FString Street=Best->Name.IsEmpty()?TEXT("Via sem nome"):Best->Name;
 Name=(FMath::Sqrt(DistanceSquared)<=Best->Width*50.+100.?TEXT("Via: "):TEXT("Proxima via: "))+Street.Left(78);
 const FString Direction=Best->Direction==TEXT("both")?TEXT("Mao dupla"):Best->Direction==TEXT("unknown")?TEXT("Sentido nao informado"):TEXT("Mao unica");
 const FString Lanes=Best->Lanes>0?FString::Printf(TEXT("%d faixa%s"),Best->Lanes,Best->Lanes==1?TEXT(""):TEXT("s")):TEXT("Faixas nao informadas");
 const FString Speed=Best->Speed>0?FString::Printf(TEXT("Limite %.0f km/h"),Best->Speed):TEXT("Limite nao informado");
 Details=FString::Printf(TEXT("%s%s | %s | %s"),*Direction,Best->EstimatedDirection?TEXT(" (estimado)"):TEXT(""),*Lanes,*Speed);
 double Closest=2000.*2000.;const FSpeedObservation* Nearby=nullptr;
 for(const auto& Observation:SpeedObservations){const auto& Geo=Observation.GeoSpeed;const FVector Point=Mode->FromGeo({Geo.X,Geo.Y,Mode->StartGeo.alt});const double D=FVector::DistSquared2D(Point,Position);
  if(D<Closest){Closest=D;Nearby=&Observation;}
 }
 if(Nearby)Details+=FString::Printf(TEXT(" | %s: %.0f km/h"),*Nearby->Reference,Nearby->GeoSpeed.Z);
 return true;
}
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
