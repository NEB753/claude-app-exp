#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Inventory/FrontiersItemTypes.h"
#include "InventoryComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FInventoryChanged);

/** Abstract item storage: player satchel, chest, bandolier. Physical access goes through UInventorySlotZone. */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UInventoryComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UInventoryComponent();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Inventory")
	TArray<FInventoryStack> Stacks;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inventory", meta = (ClampMin = "0"))
	float MaxWeightKg = 30.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inventory", meta = (ClampMin = "1"))
	int32 MaxStacks = 16;

	UPROPERTY(BlueprintAssignable, Category = "Inventory")
	FInventoryChanged OnInventoryChanged;

	/** Adds up to Count; returns how many fit. */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	int32 AddItem(FName ItemId, int32 Count = 1);

	/** Removes up to Count; returns how many were removed. */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	int32 RemoveItem(FName ItemId, int32 Count = 1);

	UFUNCTION(BlueprintPure, Category = "Inventory")
	int32 GetCount(FName ItemId) const;

	UFUNCTION(BlueprintPure, Category = "Inventory")
	float GetTotalWeight() const;

	/** Most recently added item that passes the filter (empty filter = any). */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	FName PeekLatest(const TArray<FName>& Filter) const;

	UFUNCTION(BlueprintPure, Category = "Inventory")
	bool HasAll(const TArray<FResourceCost>& Costs) const;

	UFUNCTION(BlueprintCallable, Category = "Inventory")
	bool ConsumeAll(const TArray<FResourceCost>& Costs);

	UFUNCTION(BlueprintPure, Category = "Inventory")
	FString Describe() const;

	/** Replace contents (save/load). */
	void SetStacks(const TArray<FInventoryStack>& NewStacks);

private:
	float WeightOf(FName ItemId) const;
};
