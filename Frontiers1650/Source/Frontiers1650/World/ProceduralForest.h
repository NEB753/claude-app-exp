#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Math/RandomStream.h"
#include "ProceduralForest.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMesh;

/** One tree or shrub type the forest can scatter. Meshes carry their own LODs, materials and (trunk-only) simple collision. */
USTRUCT(BlueprintType)
struct FForestSpecies
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	TObjectPtr<UStaticMesh> Mesh;

	/** Relative frequency among species of the same layer. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest", meta = (ClampMin = "0"))
	float Weight = 1.f;

	/** Uniform scale range applied to the mesh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	FVector2D ScaleRange = FVector2D(0.85f, 1.15f);

	/** Understory shrubs are scattered around canopy trees, have no collision and a short cull distance. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	bool bUnderstory = false;
};

/**
 * Editor-time forest scatter for the vertical slice: mixed northeastern woodland around an open clearing.
 * Instances are generated in the construction script and saved with the level, so the game pays nothing to build them.
 * Hierarchical instancing gives per-cluster culling and LOD; cull distances keep Quest draw calls bounded.
 * With no Species set, it scatters engine-shape placeholders. With Species set, each species gets its own HISM slot
 * (one draw call per material per visible cluster), chosen by weight; understory species fill the undergrowth.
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

	/** Real species. Empty: engine-shape placeholders. At most MaxCanopySlots canopy and MaxUnderstorySlots understory entries are used. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Forest")
	TArray<FForestSpecies> Species;

	static constexpr int32 MaxCanopySlots = 12;
	static constexpr int32 MaxUnderstorySlots = 6;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> CanopySlots;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Forest")
	TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> UnderstorySlots;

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
	/** Assign species meshes to slots; returns false when no canopy species has a mesh (placeholder mode). */
	bool BindSpeciesSlots(TArray<int32>& OutCanopy, TArray<int32>& OutUnderstory);
	static int32 PickWeighted(const TArray<FForestSpecies>& All, const TArray<int32>& Candidates, FRandomStream& R);
};
