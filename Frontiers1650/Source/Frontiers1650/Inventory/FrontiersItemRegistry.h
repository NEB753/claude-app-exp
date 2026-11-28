#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Inventory/FrontiersItemTypes.h"
#include "FrontiersItemRegistry.generated.h"

/**
 * Lookup for item types by id. Registers C++ built-ins so the slice runs with no authored assets,
 * then overlays every UFrontiersItemDefinition found by the asset registry (same id = override).
 */
UCLASS()
class FRONTIERS1650_API UFrontiersItemRegistry : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	static UFrontiersItemRegistry* Get(const UObject* WorldContext);

	UFUNCTION(BlueprintCallable, Category = "Frontiers|Items")
	void RegisterItem(const FFrontiersItemInfo& Info);

	UFUNCTION(BlueprintPure, Category = "Frontiers|Items")
	bool FindItem(FName ItemId, FFrontiersItemInfo& OutInfo) const;

	const FFrontiersItemInfo* Find(FName ItemId) const { return Items.Find(ItemId); }

	/** Built-in definitions, usable without a game instance (editor construction scripts). */
	static const FFrontiersItemInfo* FindBuiltIn(FName ItemId);

	/** Registry lookup when a game instance exists, otherwise built-ins. */
	static const FFrontiersItemInfo* FindAny(const UObject* WorldContext, FName ItemId);

	/** Spawns the physical actor for an item (tagged Dynamic so saves recreate it). */
	UFUNCTION(BlueprintCallable, Category = "Frontiers|Items")
	AActor* SpawnItemActor(FName ItemId, int32 Count, const FTransform& Transform);

private:
	static void BuildBuiltIns(TMap<FName, FFrontiersItemInfo>& Out);
	void RegisterAssets();

	UPROPERTY()
	TMap<FName, FFrontiersItemInfo> Items;
};
