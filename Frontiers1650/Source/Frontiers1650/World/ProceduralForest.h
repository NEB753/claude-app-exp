#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralForest.generated.h"

class UHierarchicalInstancedStaticMeshComponent;

/**
 * Editor-time forest scatter for the vertical slice: mixed northeastern woodland around an open clearing.
 * Instances are generated in the construction script and saved with the level, so the game pays nothing to build them.
 * Hierarchical instancing gives per-cluster culling and LOD; cull distances keep Quest draw calls bounded.
 * Placeholder meshes are engine shapes; assign real tree meshes (with LODs and simple collision) per HISM.
 */
UCLASS()
class FRONTIERS1650_API AProceduralForest : public AActor
{
	GENERATED_BODY()

public:
	AProceduralForest();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Trunks;
	/** Pines and hemlock: cones. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> ConiferCrowns;
	/** Oak, chestnut, maple: rounded crowns. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> BroadleafCrowns;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Undergrowth;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	int32 Seed = 1650;

	/** Side length of the square region (cm). 25000 = 250 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	float AreaSize = 25000.f;

	/** No trees within this radius of the actor origin (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	float ClearingRadius = 3800.f;

	/** Trees thin out over this distance past the clearing edge. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	float EdgeFalloff = 1500.f;

	/** Average spacing between trees (cm). Mature eastern woodland: roughly 4-8 m between canopy trees. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	float TreeSpacing = 520.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest", meta = (ClampMin = "0", ClampMax = "1"))
	float ConiferFraction = 0.4f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	int32 UndergrowthPerTree = 1;

	/** Circles (XY centre in world space, Z = radius) kept free: cabin, camp, range, stream. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	TArray<FVector> Exclusions;

	/** Optional line kept free (e.g. a stream or a footpath) from A to B with half-width W. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	FVector CorridorStart = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	FVector CorridorEnd = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	float CorridorHalfWidth = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest|Culling")
	float TreeCullStart = 11000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest|Culling")
	float TreeCullEnd = 14000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest|Culling")
	float UndergrowthCullStart = 2500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest|Culling")
	float UndergrowthCullEnd = 3500.f;

	/** Trace down to place instances on the ground; off = flat at actor Z. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	bool bProjectToGround = true;

	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Forest")
	void Regenerate();

	UFUNCTION(BlueprintPure, Category = "Forest")
	int32 GetTreeCount() const;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	bool IsExcluded(const FVector2D& P) const;
	float GroundZ(const FVector2D& P) const;
};
