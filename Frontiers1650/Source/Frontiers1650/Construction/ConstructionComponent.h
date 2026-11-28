#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ConstructionComponent.generated.h"

class ABuildableStructure;
class UInventoryComponent;

/**
 * Build mode for the player: a preview ghost follows the dominant controller's aim, snaps to a grid,
 * to 15 degree yaw steps, and to attachment points of nearby structures.
 * Trigger on empty ground places a Blueprint outline; trigger while aiming at an outline (or a damaged structure)
 * delivers what is needed from the satchel. Logs can also be carried and dropped onto the outline by hand.
 * Ticks only while build mode is on.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UConstructionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UConstructionComponent();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Construction")
	TArray<TSubclassOf<ABuildableStructure>> BuildableClasses;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Construction")
	float MaxPlaceDistance = 600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Construction")
	float GridSize = 25.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Construction")
	float YawStep = 15.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Construction")
	float SnapRadius = 60.f;

	/** Scene component whose forward vector aims (set by the pawn to the dominant controller). */
	UPROPERTY(Transient, BlueprintReadWrite, Category = "Construction")
	TObjectPtr<USceneComponent> AimSource;

	UFUNCTION(BlueprintCallable, Category = "Construction")
	void SetBuildMode(bool bEnable);

	UFUNCTION(BlueprintPure, Category = "Construction")
	bool IsBuildMode() const { return bBuildMode; }

	UFUNCTION(BlueprintCallable, Category = "Construction")
	void CycleSelection();

	UFUNCTION(BlueprintCallable, Category = "Construction")
	void HandleTrigger(UInventoryComponent* Inventory);

	UFUNCTION(BlueprintPure, Category = "Construction")
	FString Describe(const UInventoryComponent* Inventory) const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	void SpawnPreview();
	void DestroyPreview();
	void UpdatePreview();
	bool TraceAim(FHitResult& OutGround, ABuildableStructure*& OutStructure) const;
	bool IsPlacementClear(const FTransform& Xf) const;

	bool bBuildMode = false;
	int32 SelectedIndex = 0;
	bool bPreviewValid = false;

	UPROPERTY(Transient)
	TObjectPtr<ABuildableStructure> Preview;

	TWeakObjectPtr<ABuildableStructure> AimedStructure;
};
