#pragma once
#include "CoreMinimal.h"
namespace PlanetLogin {
 struct FTicket {FString Name,Proof;TArray<uint8> Key;};
 bool DecodeKey(const FString& Hex,TArray<uint8>& Bytes);
 bool ReadTicket(const FString& Token,FTicket& Ticket,FString& Path);
 bool MatchesProof(const FString& Actual,const FString& Expected);
}
