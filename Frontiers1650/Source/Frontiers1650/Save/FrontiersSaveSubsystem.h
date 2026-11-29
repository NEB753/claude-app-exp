#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Save/FrontiersSaveGame.h"
#include "FrontiersSaveSubsystem.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FFrontiersSaveEvent, const FString&, Slot, bool, bSuccess);

/**
 * Saves and loads the current level's state:
 *  - the player (transform, comfort settings, survival, inventory),
 *  - every IFrontiersSaveable actor placed in the level (matched by name),
 *  - every IFrontiersSaveable actor spawned at runtime (tagged F1650.Dynamic; respawned by class),
 *  - placed actors that were used up (destroyed again on load).
 * Only UPROPERTY(SaveGame) fields are written, via the standard SaveGame archive flag.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersSaveSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	static const FString QuickSlot;
	static const FString AutoSlot;

	static UFrontiersSaveSubsystem* Get(const UObject* WorldContext);

	UFUNCTION(BlueprintCallable, Category = "Frontiers|Save")
	bool SaveToSlot(const FString& Slot);

	UFUNCTION(BlueprintCallable, Category = "Frontiers|Save")
	bool LoadFromSlot(const FString& Slot);

	UFUNCTION(BlueprintPure, Category = "Frontiers|Save")
	bool HasSave(const FString& Slot) const;

	/** The newer of the quick and auto saves, or an empty string if there is neither. */
	UFUNCTION(BlueprintCallable, Category = "Frontiers|Save")
	FString GetMostRecentSlot() const;

	UPROPERTY(BlueprintAssignable, Category = "Frontiers|Save")
	FFrontiersSaveEvent OnSaved;

	UPROPERTY(BlueprintAssignable, Category = "Frontiers|Save")
	FFrontiersSaveEvent OnLoaded;

	/** Level-placed saveable actors call this when destroyed in play. */
	void NotifyPlacedActorDestroyed(AActor* Actor);

	bool IsLoading() const { return bLoading; }

	/** Serialises SaveGame-flagged properties. Public for tests and tools. */
	static void WriteObject(UObject* Obj, TArray<uint8>& OutBytes);
	static void ReadObject(UObject* Obj, const TArray<uint8>& Bytes);

private:
	void CaptureActor(AActor* Actor, FActorSaveRecord& Rec, bool bDynamic) const;
	void RestoreActor(AActor* Actor, const FActorSaveRecord& Rec, bool bApplyTransform) const;

	TSet<FName> DestroyedPlaced;
	bool bLoading = false;
};
