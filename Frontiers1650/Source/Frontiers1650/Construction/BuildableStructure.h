#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Inventory/FrontiersItemTypes.h"
#include "Save/FrontiersSaveable.h"
#include "BuildableStructure.generated.h"

class UBoxComponent;
class UInventoryComponent;
class ABuildableStructure;

UENUM(BlueprintType)
enum class EStructureState : uint8
{
	/** Placed outline; collects resources. */
	Blueprint,
	Built
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FStructureStageChanged, ABuildableStructure*, Structure, int32, Stage);

/**
 * Base for anything the player builds: fences, palisades, lean-tos, cabins, docks.
 * Lifecycle: placed as a Blueprint outline -> resources delivered (physically, or from the satchel) -> Built.
 * Built structures take damage through predefined damage stages (0 intact .. NumDamageStages-1 ruined);
 * each stage change spawns a few pooled debris chunks. No continuous physics.
 */
UCLASS(Abstract, Blueprintable)
class FRONTIERS1650_API ABuildableStructure : public AActor, public IFrontiersGrabSource, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	ABuildableStructure();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Structure")
	TObjectPtr<UBoxComponent> Footprint;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	TArray<FResourceCost> Cost;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	float MaxHealth = 300.f;

	/** Health restored per log (or first cost item) delivered to a damaged structure. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	float RepairPerItem = 80.f;

	/** Fractions of MaxHealth at which the next damage stage starts, highest first. Size = stages - 1. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	TArray<float> StageThresholds = { 0.66f, 0.33f };

	/** Only these damage causers hurt it (by actor tag). Empty = anything. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	TArray<FName> DamageCauserTags;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Structure")
	TObjectPtr<UStaticMesh> DebrisMesh;

	// ---------- State (saved) ----------
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Structure")
	EStructureState BuildState = EStructureState::Blueprint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Structure")
	TArray<FResourceCost> Delivered;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Structure")
	float Health = 0.f;

	/** True while this is the construction preview ghost (never saved, no collision). */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "Structure")
	bool bIsPreview = false;

	UPROPERTY(BlueprintAssignable, Category = "Structure")
	FStructureStageChanged OnStageChanged;

	UFUNCTION(BlueprintPure, Category = "Structure")
	int32 GetDamageStage() const;

	UFUNCTION(BlueprintPure, Category = "Structure")
	float GetBuildProgress() const;

	UFUNCTION(BlueprintPure, Category = "Structure")
	int32 GetRemaining(FName ItemId) const;

	/** Deliver items. Returns how many were used. Handles both building and repair. */
	UFUNCTION(BlueprintCallable, Category = "Structure")
	int32 DeliverItem(FName ItemId, int32 Count);

	/** Pull whatever is still needed from an inventory. Returns items used. */
	UFUNCTION(BlueprintCallable, Category = "Structure")
	int32 DeliverFromInventory(UInventoryComponent* Inventory);

	UFUNCTION(BlueprintCallable, Category = "Structure")
	void SetPreview(bool bPreview, bool bValid);

	UFUNCTION(BlueprintPure, Category = "Structure")
	FString Describe() const;

	/** World-space attachment points (scene components tagged "Snap"). */
	void GetSnapPoints(TArray<FTransform>& Out) const;

	// AActor
	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	// IFrontiersGrabSource
	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) override { return nullptr; }
	virtual bool AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand) override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

protected:
	virtual void BeginPlay() override;

	/** Subclasses update visuals for build progress / damage stage / preview. */
	virtual void RefreshVisuals();

	/** Preview only: every mesh drawn with the see-through build ghost, tinted by whether it can be placed. */
	void ApplyGhost(bool bValid);

	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInstanceDynamic> GhostMID;

	UFUNCTION(BlueprintImplementableEvent, Category = "Structure")
	void ReceiveRefreshVisuals(int32 DamageStage, float BuildProgress);

	/** Called when health reaches zero. Default: spawn debris, salvage one item, revert to an empty Blueprint. */
	virtual void OnDestroyedByDamage(AActor* DamageCauser);

	void SpawnDebrisBurst(int32 Count, const FVector& Direction);
	void CompleteBuild();

	int32 LastStage = 0;
	bool bPreviewValid = true;
};
