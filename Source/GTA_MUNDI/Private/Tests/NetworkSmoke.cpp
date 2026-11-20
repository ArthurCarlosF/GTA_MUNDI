#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/FileHelper.h"
#include "Misc/DateTime.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Engine/NetDriver.h"
#include "Engine/NetConnection.h"
#include "EngineUtils.h"
#include "PlanetGameMode.h"
#include "PlanetWorldState.h"
#include "PlanetCharacter.h"
#include "PlanetVehicle.h"
#include "PlanetPedestrian.h"
#include "GeoWorldActor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/CharacterMovementComponent.h"

class FPlanetNetworkCommand:public IAutomationLatentCommand {
 FAutomationTestBase* Test;
 double Started=FPlatformTime::Seconds(),PhaseTime=0,ExitTime=-1;
 int32 Phase=0;
 bool SeenTwo=false,SeenDriver=false,SeenExit=false,SecurityChecked=false;
 TWeakObjectPtr<APlanetCharacter> Driver;
 TWeakObjectPtr<APlanetVehicle> Car;
 FVector InitialCar=FVector::ZeroVector;
 double MaximumCarTravel=0;
 TMap<TWeakObjectPtr<APlanetPedestrian>,FVector> NPCPositions;
 void Key(APlayerController* PC,FKey Name,bool Press){PC->InputKey(FInputKeyParams(Name,Press?IE_Pressed:IE_Released,Press?1.:0.));}
 void CheckAuthentication(APlanetGameMode* Mode){
  FString Directory;FParse::Value(FCommandLine::Get(),TEXT("AuthTicketDir="),Directory);
  if(Directory.IsEmpty()){Test->AddError(TEXT("Network smoke requires an isolated AuthTicketDir"));return;}
  FUniqueNetIdRepl Id;FString Error;
  Mode->PreLogin(TEXT(""),TEXT("127.0.0.1"),Id,Error);Test->TestFalse(TEXT("Missing login ticket rejected"),Error.IsEmpty());
  Mode->PreLogin(TEXT("?Ticket=../invalid"),TEXT("127.0.0.1"),Id,Error);Test->TestFalse(TEXT("Malformed ticket rejected"),Error.IsEmpty());
  FString Token=FString::ChrN(64,TEXT('c')),Proof=FString::ChrN(64,TEXT('b')),Key=FString::ChrN(64,TEXT('a'));FString Path=Directory/(Token+TEXT(".json"));
  FString Options=TEXT("?EncryptionToken=")+Token+TEXT("?Ticket=")+Proof;
  FString Data=FString::Printf(TEXT("{\"name\":\"qa_ticket_check\",\"expires_at\":%lld,\"key\":\"%s\",\"proof\":\"%s\"}"),FDateTime::UtcNow().ToUnixTimestamp()-1,*Key,*Proof);
  FFileHelper::SaveStringToFile(Data,*Path,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
  Mode->PreLogin(Options,TEXT("127.0.0.1"),Id,Error);Test->TestFalse(TEXT("Expired login ticket rejected"),Error.IsEmpty());
  Data=FString::Printf(TEXT("{\"name\":\"qa_ticket_check\",\"expires_at\":%lld,\"key\":\"%s\",\"proof\":\"%s\"}"),FDateTime::UtcNow().ToUnixTimestamp()+120,*Key,*Proof);
  FFileHelper::SaveStringToFile(Data,*Path,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
  Error.Empty();Mode->PreLogin(TEXT("?EncryptionToken=")+Token+TEXT("?Ticket=")+Key,TEXT("127.0.0.1"),Id,Error);Test->TestFalse(TEXT("Ticket identifier alone cannot authorize login"),Error.IsEmpty());
  Error.Empty();Mode->PreLogin(Options,TEXT("127.0.0.1"),Id,Error);Test->TestTrue(TEXT("Fresh login ticket accepted"),Error.IsEmpty());
  Error.Empty();Mode->PreLogin(Options,TEXT("127.0.0.1"),Id,Error);Test->TestFalse(TEXT("Consumed login ticket cannot be replayed"),Error.IsEmpty());
 }
public:
 explicit FPlanetNetworkCommand(FAutomationTestBase* InTest):Test(InTest){}
 virtual bool Update() override {
  if(FPlatformTime::Seconds()-Started>600){Test->AddError(TEXT("Network smoke timed out waiting for two authenticated clients, NPC movement and vehicle replication"));return true;}
  UWorld* World=nullptr;for(const auto& Context:GEngine->GetWorldContexts())if(auto Candidate=Context.World())if(Candidate->GetNetMode()!=NM_Standalone&&Candidate->GetGameState<APlanetWorldState>()){World=Candidate;break;}
  if(!World)return false;auto State=World->GetGameState<APlanetWorldState>();if(!State||!State->GeoWorld)return false;
  double Now=World->GetTimeSeconds();bool Server=World->GetNetMode()==NM_DedicatedServer||World->GetNetMode()==NM_ListenServer;
  if(Server&&!SecurityChecked){CheckAuthentication(World->GetAuthGameMode<APlanetGameMode>());SecurityChecked=true;}
  SeenTwo|=State->PlayerArray.Num()>=2;
  if(!Car.IsValid())for(TActorIterator<APlanetVehicle> It(World);It;++It){Car=*It;InitialCar=It->GetActorLocation();break;}
  if(!Car.IsValid())return false;
  for(TActorIterator<APlanetPedestrian> It(World);It;++It)if(!NPCPositions.Contains(*It))NPCPositions.Add(*It,It->GetActorLocation());
  MaximumCarTravel=FMath::Max(MaximumCarTravel,FVector::Dist2D(InitialCar,Car->GetActorLocation()));
  if(Car->GetDriver()){SeenDriver=true;Driver=Car->GetDriver();}
  if(SeenDriver&&!Car->GetDriver()){SeenExit=true;if(ExitTime<0)ExitTime=Now;}
  auto PC=World->GetFirstPlayerController();FString Name=PC&&PC->PlayerState?PC->PlayerState->GetPlayerName():TEXT("");
  bool Active=!Server&&Name==TEXT("qa_alpha");
  if(Active){
   if(Phase==0){
    auto Character=Cast<APlanetCharacter>(PC->GetPawn());if(!SeenTwo||NPCPositions.IsEmpty()||!Character||!Character->GetCharacterMovement()->IsMovingOnGround())return false;
    Test->TestTrue(TEXT("Client loaded geographic ground"),State->GeoWorld->LoadedCount()>0);
    Test->TestTrue(TEXT("Geographic ground does not use a local-only movable network base"),Character->GetMovementBase()&&!MovementBaseUtility::UseRelativeLocation(Character->GetMovementBase()));
    auto Net=World->GetNetDriver();Test->TestTrue(TEXT("Gameplay connection uses AES-GCM encryption"),Net&&Net->ServerConnection&&Net->ServerConnection->IsEncryptionEnabled());
    Key(PC,EKeys::W,true);Phase=1;PhaseTime=Now;
   }else if(Phase==1){
    auto Pawn=PC->GetPawn();if(!Pawn)return false;FRotator Look=(Car->GetActorLocation()-Pawn->GetActorLocation()).Rotation();Look.Pitch=-12;PC->SetControlRotation(Look);
    if(FVector::Dist2D(Pawn->GetActorLocation(),Car->GetActorLocation())<380){Key(PC,EKeys::W,false);Key(PC,EKeys::E,true);Phase=2;PhaseTime=Now;}
    else if(Now-PhaseTime>15){Test->AddError(TEXT("Client could not walk to the shared car"));return true;}
   }else if(Phase==2){
    Key(PC,EKeys::E,false);if(PC->GetPawn()==Car.Get()){Test->TestTrue(TEXT("Server granted client vehicle possession"),Car->GetDriver()!=nullptr);Key(PC,EKeys::W,true);Phase=3;PhaseTime=Now;}
    else if(Now-PhaseTime>5){Test->AddError(TEXT("Vehicle possession did not replicate to owning client"));return true;}
   }else if(Phase==3&&Now-PhaseTime>2){
    Test->AddInfo(FString::Printf(TEXT("Driver saw the car travel %.2f m"),MaximumCarTravel/100.));
    Test->TestTrue(TEXT("Client drive input moves server-owned physics"),MaximumCarTravel>100);Key(PC,EKeys::W,false);Key(PC,EKeys::SpaceBar,true);Phase=4;PhaseTime=Now;
   }else if(Phase==4&&Now-PhaseTime>2){Key(PC,EKeys::SpaceBar,false);Key(PC,EKeys::E,true);Phase=5;PhaseTime=Now;
   }else if(Phase==5){
    Key(PC,EKeys::E,false);if(Cast<APlanetCharacter>(PC->GetPawn())){Test->TestTrue(TEXT("Exit returns client to visible colliding avatar"),!PC->GetPawn()->IsHidden()&&PC->GetPawn()->GetActorEnableCollision());Phase=6;PhaseTime=Now;}
    else if(Now-PhaseTime>5){Test->AddError(TEXT("Vehicle exit did not restore client avatar"));return true;}
   }else if(Phase==6&&Now-PhaseTime>4)return true;
  }else if(SeenTwo&&SeenExit&&Now-ExitTime>(Server?7:1)){
   int32 MovingNPCs=0;for(const auto& Entry:NPCPositions)if(Entry.Key.IsValid()&&FVector::Dist2D(Entry.Value,Entry.Key->GetActorLocation())>30)++MovingNPCs;
   Test->TestTrue(TEXT("Two authenticated players shared the world"),SeenTwo);
   Test->TestTrue(TEXT("Shared NPCs exist"),NPCPositions.Num()>0);Test->TestTrue(TEXT("NPC movement visible on this peer"),MovingNPCs>0);
   Test->AddInfo(FString::Printf(TEXT("This peer saw the car travel %.2f m"),MaximumCarTravel/100.));
   Test->TestTrue(TEXT("Vehicle movement replicated to observer"),MaximumCarTravel>100);
   Test->TestTrue(TEXT("Driver entry and exit visible on observer"),SeenDriver&&SeenExit);
   if(Driver.IsValid())Test->TestTrue(TEXT("Observer sees avatar restored after exit"),!Driver->IsHidden()&&Driver->GetActorEnableCollision());
   return true;
  }
  return false;
 }
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlanetNetworkSmoke,"GTA_MUNDI.NetworkSmoke",EAutomationTestFlags::ClientContext|EAutomationTestFlags::ServerContext|EAutomationTestFlags::EngineFilter)
bool FPlanetNetworkSmoke::RunTest(const FString& Parameters){ADD_LATENT_AUTOMATION_COMMAND(FPlanetNetworkCommand(this));return true;}
#endif
