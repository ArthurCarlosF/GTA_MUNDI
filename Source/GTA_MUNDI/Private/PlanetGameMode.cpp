#include "PlanetGameMode.h"
#include "PlanetCharacter.h"
#include "ProceduralMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
APlanetGameMode::APlanetGameMode(){DefaultPawnClass=APlanetCharacter::StaticClass();Frame=MakeUnique<Planet::Frame>(Earth,Planet::Geo{0,0,0});}
FVector APlanetGameMode::GravityAt(FVector P)const{
 auto G=Frame->localVector(Earth.gravity(Frame->absolute({P.X/100,P.Y/100,P.Z/100})));
 return FVector(G.x,G.y,G.z)*100;
}
void APlanetGameMode::StartPlay(){
 FString Text;TSharedPtr<FJsonObject> Config;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("start_location.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Config)&&Config.IsValid()){
  Config->TryGetNumberField(TEXT("radius_m"),Radius);bool Configured=false;Config->TryGetBoolField(TEXT("configured"),Configured);
  if(Configured){Latitude=Config->GetNumberField(TEXT("latitude"));Longitude=Config->GetNumberField(TEXT("longitude"));Altitude=Config->GetNumberField(TEXT("altitude_ellipsoid_m"));}
 }
 Radius=FMath::Clamp(Radius,50.,1000.);Frame=MakeUnique<Planet::Frame>(Earth,Planet::Geo{Latitude,Longitude,Altitude});
 auto Terrain=GetWorld()->SpawnActor<AActor>();auto Mesh=NewObject<UProceduralMeshComponent>(Terrain);Terrain->SetRootComponent(Mesh);Mesh->RegisterComponent();
 TArray<FVector> Vertices;TArray<int32> Indices;const int N=64;
 // Every vertex lies on the WGS84 ellipsoid at configured ellipsoidal height.
 for(int Y=0;Y<=N;++Y)for(int X=0;X<=N;++X){double E=-Radius+2*Radius*X/N,North=-Radius+2*Radius*Y/N;
  double Lat=Latitude+North/Earth.a*180/Planet::Pi;
  double Lon=Longitude+E/(Earth.a*FMath::Max(.01,std::cos(Latitude*Planet::Pi/180)))*180/Planet::Pi;
  auto V=Frame->local(Earth.ecef({Lat,Lon,Altitude}));Vertices.Add(FVector(V.x,V.y,V.z)*100);
 }
 for(int Y=0;Y<N;++Y)for(int X=0;X<N;++X){int A=Y*(N+1)+X,B=A+1,C=A+N+1,D=C+1;Indices.Append({A,C,B,B,C,D});}
 Mesh->CreateMeshSection(0,Vertices,Indices,TArray<FVector>(),TArray<FVector2D>(),TArray<FColor>(),TArray<FProcMeshTangent>(),true);
 Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
 auto Light=GetWorld()->SpawnActor<ADirectionalLight>();Light->SetActorRotation(FRotator(-50,-30,0));GetWorld()->SpawnActor<ASkyLight>();
 // Optional real OSM geometry, generated offline; no synthetic street is mislabeled as real.
 TSharedPtr<FJsonObject> Map;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Data/region.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Map)&&Map.IsValid()){
  auto Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
  for(const auto& Item:Map->GetArrayField(TEXT("segments"))){auto O=Item->AsObject();auto A=O->GetArrayField(TEXT("a")),B=O->GetArrayField(TEXT("b"));
   auto ToLocal=[this](const TArray<TSharedPtr<FJsonValue>>& V){auto P=Frame->local(Earth.ecef({V[0]->AsNumber(),V[1]->AsNumber(),Altitude}));return FVector(P.x,P.y,P.z)*100;};
   FVector P=ToLocal(A),Q=ToLocal(B),D=Q-P;auto Road=GetWorld()->SpawnActor<AStaticMeshActor>((P+Q)*.5+FVector(0,0,5),D.Rotation());
   Road->GetStaticMeshComponent()->SetStaticMesh(Cube);Road->SetActorScale3D(FVector(D.Size()/100,O->GetNumberField(TEXT("width_m")),.1));
  }
  for(const auto& Item:Map->GetArrayField(TEXT("buildings"))){auto O=Item->AsObject();auto V=Frame->local(Earth.ecef({O->GetNumberField(TEXT("lat")),O->GetNumberField(TEXT("lon")),Altitude}));double H=O->GetNumberField(TEXT("height_m"));
   auto Building=GetWorld()->SpawnActor<AStaticMeshActor>(FVector(V.x,V.y,V.z+H*.5)*100,FRotator::ZeroRotator);Building->GetStaticMeshComponent()->SetStaticMesh(Cube);
   Building->SetActorScale3D(FVector(O->GetNumberField(TEXT("east_m")),O->GetNumberField(TEXT("north_m")),H));
  }
 }
 Super::StartPlay();if(auto P=GetWorld()->GetFirstPlayerController()){if(auto Pawn=P->GetPawn())Pawn->SetActorLocation(FVector(0,0,250));}
}
