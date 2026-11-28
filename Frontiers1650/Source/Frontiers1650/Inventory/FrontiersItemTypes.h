#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "FrontiersItemTypes.generated.h"

class AActor;
class UStaticMesh;

UENUM(BlueprintType)
enum class EFrontiersItemCategory : uint8
{
	Resource,
	Food,
	Ammunition,
	Tool,
	Weapon,
	Misc
};

/** Static description of an item type. Built-ins live in UFrontiersItemRegistry; designers add more with UFrontiersItemDefinition assets. */
USTRUCT(BlueprintType)
struct FRONTIERS1650_API FFrontiersItemInfo
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	EFrontiersItemCategory Category = EFrontiersItemCategory::Misc;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item", meta = (ClampMin = "0"))
	float UnitWeightKg = 0.1f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item", meta = (ClampMin = "1"))
	int32 MaxStack = 10;

	/** Hunger restored when eaten (0..100 scale). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item|Food")
	float Nutrition = 0.f;

	/** Thirst restored when consumed. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item|Food")
	float Hydration = 0.f;

	/** Health change when eaten (negative for raw meat). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item|Food")
	float HealthEffect = 0.f;

	/** If set, holding this over a fire for CookSeconds turns it into CookedItemId. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item|Food")
	FName CookedItemId;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item|Food")
	float CookSeconds = 20.f;

	/** Fuel seconds added when dropped into a fire. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	float FuelSeconds = 0.f;

	/** Actor class spawned when this item is taken out of an inventory. Null = AFrontiersItemActor. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	TSoftClassPtr<AActor> PickupClass;

	/** Placeholder or final mesh for the generic item actor. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	TSoftObjectPtr<UStaticMesh> Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	FVector MeshScale = FVector(0.1f);

	bool IsFood() const { return Nutrition > 0.f || Hydration > 0.f; }
};

UCLASS(BlueprintType)
class FRONTIERS1650_API UFrontiersItemDefinition : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Item")
	FFrontiersItemInfo Info;
};

USTRUCT(BlueprintType)
struct FRONTIERS1650_API FInventoryStack
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Inventory")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Inventory")
	int32 Count = 0;
};

USTRUCT(BlueprintType)
struct FRONTIERS1650_API FResourceCost
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Cost")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Cost")
	int32 Count = 1;
};

namespace FrontiersItems
{
	static const FName Log(TEXT("log"));
	static const FName Berries(TEXT("berries"));
	static const FName Groundnut(TEXT("groundnut"));
	static const FName FishRaw(TEXT("fish_raw"));
	static const FName FishCooked(TEXT("fish_cooked"));
	static const FName VenisonRaw(TEXT("venison_raw"));
	static const FName VenisonCooked(TEXT("venison_cooked"));
	static const FName PowderCharge(TEXT("powder_charge"));
	static const FName MusketBall(TEXT("musket_ball"));
	static const FName MatchCord(TEXT("match_cord"));
}
