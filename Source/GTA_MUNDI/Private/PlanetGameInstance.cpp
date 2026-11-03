#include "PlanetGameInstance.h"
#include "PlanetLogin.h"
#include "Engine/NetDriver.h"
#include "Engine/NetworkDelegates.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
void UPlanetGameInstance::Init(){
 Super::Init();FString Path,Text,Hex,Token;TSharedPtr<FJsonObject> Data;
 if(!FParse::Value(FCommandLine::Get(),TEXT("SessionKeyFile="),Path))return;
 Path=FPaths::ConvertRelativePathToFull(Path);FPaths::NormalizeFilename(Path);
 FString Directory=FPaths::ConvertRelativePathToFull(FString(FPlatformProcess::UserTempDir())/TEXT("GTA_MUNDI_Sessions"));FPaths::NormalizeDirectoryName(Directory);
 if(!FPaths::IsSamePath(FPaths::GetPath(Path),Directory)||!FPaths::GetCleanFilename(Path).StartsWith(TEXT("gta_mundi_session_")))return;
 if(!FFileHelper::LoadFileToString(Text,*Path)||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data)||!Data.IsValid())return;
 if(!Data->TryGetStringField(TEXT("token"),Token)||FPaths::GetCleanFilename(Path)!=TEXT("gta_mundi_session_")+Token+TEXT(".json"))return;
 if(Data->TryGetStringField(TEXT("key"),Hex)&&PlanetLogin::DecodeKey(Hex,ClientKey)){
  if(!IFileManager::Get().Delete(*Path,false,true,true))ClientKey.Reset();
 }
}
void UPlanetGameInstance::StartGameInstance(){
 if(FParse::Param(FCommandLine::Get(),TEXT("HeadlessHost"))){
  // The Windows game can host with ?listen. Remove the viewport's local player before the map opens.
  for(int32 Index=GetNumLocalPlayers()-1;Index>=0;--Index){
   if(!RemoveLocalPlayer(GetLocalPlayerByIndex(Index))){
    UE_LOG(LogTemp,Error,TEXT("Headless host could not remove its local player"));
    FPlatformMisc::RequestExit(false);
    return;
   }
  }
 }
 Super::StartGameInstance();
}
void UPlanetGameInstance::ReceivedNetworkEncryptionToken(const FString& Token,const FOnEncryptionKeyResponse& Delegate){
 PlanetLogin::FTicket Ticket;FString Path;
 if(!PlanetLogin::ReadTicket(Token,Ticket,Path)){Delegate.ExecuteIfBound(FEncryptionKeyResponse(EEncryptionResponse::Failure,TEXT("Acesso expirado ou invalido.")));return;}
 FEncryptionKeyResponse Response(EEncryptionResponse::Success,TEXT(""));Response.EncryptionData.Key=MoveTemp(Ticket.Key);Delegate.ExecuteIfBound(Response);
}
void UPlanetGameInstance::ReceivedNetworkEncryptionAck(const FOnEncryptionKeyResponse& Delegate){
 if(ClientKey.Num()!=32){Delegate.ExecuteIfBound(FEncryptionKeyResponse(EEncryptionResponse::Failure,TEXT("Entre pelo launcher de contas.")));return;}
 FEncryptionKeyResponse Response(EEncryptionResponse::Success,TEXT(""));Response.EncryptionData.Key=MoveTemp(ClientKey);Delegate.ExecuteIfBound(Response);
}
