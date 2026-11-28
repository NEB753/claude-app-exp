#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "UObject/SoftObjectPath.h"
#include "FrontiersSaveGame.generated.h"

USTRUCT()
struct FComponentSaveRecord
{
	GENERATED_BODY()
	UPROPERTY() FName ComponentName;
	UPROPERTY() TArray<uint8> Data;
};

USTRUCT()
struct FActorSaveRecord
{
	GENERATED_BODY()
	/** Level-placed actors are found again by name. */
	UPROPERTY() FName ActorName;
	/** Dynamic actors are respawned by class. */
	UPROPERTY() FSoftClassPath ActorClass;
	UPROPERTY() FTransform Transform;
	UPROPERTY() TArray<uint8> ActorData;
	UPROPERTY() TArray<FComponentSaveRecord> Components;
	/** Name of the player's holster this actor sat in, if any. */
	UPROPERTY() FName HolsterName;
};

UCLASS()
class FRONTIERS1650_API UFrontiersSaveGame : public USaveGame
{
	GENERATED_BODY()
public:
	static constexpr int32 CurrentVersion = 1;

	UPROPERTY() int32 Version = CurrentVersion;
	UPROPERTY() FString MapName;
	UPROPERTY() FDateTime SavedAt;
	UPROPERTY() FActorSaveRecord Player;
	UPROPERTY() TArray<FActorSaveRecord> PlacedActors;
	UPROPERTY() TArray<FActorSaveRecord> DynamicActors;
	UPROPERTY() TArray<FName> DestroyedPlacedActors;
};
