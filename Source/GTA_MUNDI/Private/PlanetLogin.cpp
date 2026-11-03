#include "PlanetLogin.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
namespace PlanetLogin {
 bool DecodeKey(const FString& Hex,TArray<uint8>& Bytes){
  if(Hex.Len()!=64)return false;
  auto Digit=[](TCHAR C){if(C>='0'&&C<='9')return int32(C-'0');if(C>='a'&&C<='f')return int32(C-'a'+10);return -1;};
  Bytes.SetNumUninitialized(32);
  for(int32 I=0;I<32;++I){int32 A=Digit(Hex[2*I]),B=Digit(Hex[2*I+1]);if(A<0||B<0){Bytes.Reset();return false;}Bytes[I]=uint8(A*16+B);}return true;
 }
 bool MatchesProof(const FString& Actual,const FString& Expected){if(Actual.Len()!=64||Expected.Len()!=64)return false;uint32 Mismatch=0;for(int32 I=0;I<64;++I)Mismatch|=uint32(Actual[I]^Expected[I]);return Mismatch==0;}
 bool ReadTicket(const FString& Token,FTicket& Ticket,FString& Path){
  TArray<uint8> TokenBytes;if(!DecodeKey(Token,TokenBytes))return false;
  FString Directory=FPaths::ProjectSavedDir()/TEXT("Network/Tickets");FParse::Value(FCommandLine::Get(),TEXT("AuthTicketDir="),Directory);
  Path=Directory/(Token+TEXT(".json"));FString Text,Key;TSharedPtr<FJsonObject> Data;
  if(!FFileHelper::LoadFileToString(Text,*Path)||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data)||!Data.IsValid())return false;
  double Expiry=0,Now=double(FDateTime::UtcNow().ToUnixTimestamp());
  if(!Data->TryGetNumberField(TEXT("expires_at"),Expiry)||Expiry<Now||Expiry>Now+610)return false;
  if(!Data->TryGetStringField(TEXT("name"),Ticket.Name)||Ticket.Name.Len()<3||Ticket.Name.Len()>24)return false;
  for(TCHAR C:Ticket.Name)if(!((C>='a'&&C<='z')||(C>='0'&&C<='9')||C=='_'))return false;
  TArray<uint8> ProofBytes;
  return Data->TryGetStringField(TEXT("key"),Key)&&DecodeKey(Key,Ticket.Key)&&Data->TryGetStringField(TEXT("proof"),Ticket.Proof)&&DecodeKey(Ticket.Proof,ProofBytes);
 }
}
