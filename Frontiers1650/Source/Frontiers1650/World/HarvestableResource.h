#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "HarvestableResource.generated.h"

class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;

UENUM(BlueprintType)
enum class EHarvestMethod : uint8
{
	/** Needs an axe-tagged tool swung at it (trees, deadfall). */
	Chop,
	/** Reach in with an empty hand and grip (berry bushes, groundnut patches). */
	Pick
};

/**
 * Tree, deadfall, berry bush. Yields items, depletes, and optionally regrows.
 * Stateless at runtime except for one timer while regrowing.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AHarvestableResource : public AActor, public IFrontiersGrabSource, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AHarvestableResource();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Harvest")
	TObjectPtr<UStaticMeshComponent> Base;
	/** Hidden when depleted (canopy, berries). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Harvest")
	TObjectPtr<UStaticMeshComponent> Yieldable;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	EHarvestMethod Method = EHarvestMethod::Chop;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	FName YieldItem = TEXT("log");

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	int32 YieldPerHarvest = 1;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	int32 MaxHarvests = 4;

	/** Chop only: damage needed per harvest. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	float DamagePerHarvest = 60.f;

	/** 0 = never regrows. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest")
	float RegrowSeconds = 900.f;

	// ---------- Art (set in Blueprint children; empty = engine-shape placeholders) ----------

	/** The living plant: a full tree for Chop, the bush for Pick. Uses the mesh's own collision (UCX trunk hull). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	TObjectPtr<UStaticMesh> StandingMesh;

	/** Chop only: what stays after felling. Empty = a short cylinder sized by StumpRadius, using StumpMaterial. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	TObjectPtr<UStaticMesh> StumpMesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	TObjectPtr<UMaterialInterface> StumpMaterial;

	/** Chop only: stump radius (cm) when no StumpMesh is set. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	float StumpRadius = 28.f;

	/** Uniform scale applied to StandingMesh. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	float MeshScale = 1.f;

	/** Chop only: seconds the tree takes to topple before it disappears (0 = vanish at once). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Harvest|Art")
	float FellSeconds = 2.2f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Harvest")
	int32 HarvestsLeft = 4;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Harvest")
	float RegrowSecondsLeft = 0.f;

	UFUNCTION(BlueprintPure, Category = "Harvest")
	bool IsDepleted() const { return HarvestsLeft <= 0; }

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	// IFrontiersGrabSource
	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) override;

	// IFrontiersSaveable
	virtual void PreSaveSnapshot() override;
	virtual void PostRestoreFromSave() override;

protected:
	virtual void BeginPlay() override;
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	AActor* SpawnYield(const FTransform& Xf);
	void Deplete();
	void Regrow();
	void RefreshVisuals();
	void ApplyArt();
	bool HasArt() const { return StandingMesh != nullptr; }
	void StartFell();
	void StepFell();

	float ChopAccumulated = 0.f;
	FTimerHandle RegrowTimer;
	FTimerHandle FellTimer;
	float FellElapsed = 0.f;
	FVector FellAxis = FVector::RightVector;
};

/** Low bush you pick berries from by hand. (Lowbush blueberry / huckleberry / raspberry; see HISTORICAL_REFERENCES.md.) */
UCLASS()
class FRONTIERS1650_API ABerryBush : public AHarvestableResource
{
	GENERATED_BODY()
public:
	ABerryBush();
};
