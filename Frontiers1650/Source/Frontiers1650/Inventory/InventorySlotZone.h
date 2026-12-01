#pragma once

#include "CoreMinimal.h"
#include "Components/SphereComponent.h"
#include "Interaction/FrontiersInteractable.h"
#include "InventorySlotZone.generated.h"

class UInventoryComponent;

/**
 * The physical opening of an inventory: the satchel at the hip, the bandolier on the chest, the inside of a chest.
 * Reach in with an empty hand and grip to pull out the latest allowed item; let go of an item inside to store it.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UInventorySlotZone : public USphereComponent, public IFrontiersGrabSource
{
	GENERATED_BODY()

public:
	UInventorySlotZone();

	/** Inventory this zone opens. Null = first UInventoryComponent on the owner. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Inventory")
	TObjectPtr<UInventoryComponent> Inventory;

	/** Items allowed through this opening. Empty = any. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Inventory")
	TArray<FName> AllowedItems;

	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) override;
	virtual bool AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand) override;

protected:
	virtual void BeginPlay() override;
};
