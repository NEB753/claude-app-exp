#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersItemActor.generated.h"

class UStaticMeshComponent;
class UGrabbableComponent;

/**
 * A physical item in the world: log, berries, lead ball, powder charge.
 * Simulates physics only when loose; sleeps quickly; is kinematic while held.
 * Food can be eaten by bringing it to the mouth. Raw food cooks when held over a fire.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersItemActor : public AActor, public IFrontiersInteractable, public IFrontiersConsumable, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersItemActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Item")
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Item")
	TObjectPtr<UGrabbableComponent> Grip;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Item")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Item", meta = (ClampMin = "1"))
	int32 Count = 1;

	/** When true the mesh and scale come from the item registry (placeholder pipeline). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Item")
	bool bUseRegistryMesh = true;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Item")
	float CookProgress = 0.f;

	/** Called by fires each heat tick. Returns true if the item changed (raw -> cooked). */
	bool AddCookHeat(float Seconds);

	UFUNCTION(BlueprintCallable, Category = "Item")
	void SetItem(FName NewItemId, int32 NewCount);

	// IFrontiersConsumable
	virtual bool Consume(USurvivalComponent* Survival) override;
	virtual bool CanConsume() const override;

	// IFrontiersInteractable
	virtual FString GetInteractionHint_Implementation() const override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override { ApplyRegistryVisual(); }

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	void ApplyRegistryVisual();
};
