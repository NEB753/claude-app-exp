#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Save/FrontiersSaveable.h"
#include "StorageChest.generated.h"

class UStaticMeshComponent;
class UInventoryComponent;
class UInventorySlotZone;

/** Six-board chest. Reach in to take the latest item; drop items in to store them. Contents are saved. */
UCLASS(Blueprintable)
class FRONTIERS1650_API AStorageChest : public AActor, public IFrontiersSaveable
{
	GENERATED_BODY()
public:
	AStorageChest();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Chest")
	TObjectPtr<UStaticMeshComponent> Box;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Chest")
	TObjectPtr<UInventoryComponent> Inventory;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Chest")
	TObjectPtr<UInventorySlotZone> Opening;
};
