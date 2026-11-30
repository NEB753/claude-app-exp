#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersInstanceField.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMesh;
class UFoliageType_InstancedStaticMesh;
class AFrontiersPickup;
class AFrontiersTree;

/** One species / mesh placed from a pre-computed point list (SourceArt/Island/Masks/Scatter/<Species>.csv). */
USTRUCT(BlueprintType)
struct FFrontiersInstanceSet
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	TObjectPtr<UStaticMesh> Mesh = nullptr;

	/**
	 * Foliage Type asset for this set (/Game/Foliage/Types/FT_<Name>, made by make_foliage_types.py). When set, Rebuild
	 * takes the mesh, material overrides, cull distances, shadow casting and decal setting from it, so one asset drives
	 * every map-cell copy of the set and the same asset paints with the Foliage tool. Collision, pickup and chopping stay
	 * on the set (gameplay, not looks).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	TObjectPtr<UFoliageType_InstancedStaticMesh> FoliageType = nullptr;

	/** CSV path, absolute or relative to the project directory. Columns: x_cm, y_cm, z_cm, yaw_deg, scale [, sx, sy] (optional local X/Y stretch on top of scale). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	FString CsvPath;

	/** Instances start fading (dithered) at CullStart and are gone by CullEnd (cm). 0 = never culled. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	float CullStart = 40000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	float CullEnd = 45000.f;

	/** Trees collide (trunk UCX hull); shrubs and grass do not. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	bool bCollision = false;

	/** Dynamic shadows from foliage are expensive on Quest; only canopy trees should cast (and only baked). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	bool bCastShadow = false;

	/**
	 * Instances per HISM leaf cluster (one cluster is at most one draw per LOD). 0 = the engine's choice, which for
	 * high-poly trees is tiny: the 2026-11-29 ES3.1 profile at the spawn drew trees 1-2 instances per draw (790 tree
	 * draws in the mobile base pass). Bigger leaves mean far fewer draws for slightly coarser culling.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances", meta = (ClampMin = "0"))
	int32 InstancesPerLeaf = 0;

	/**
	 * Loose things the player can pick up (fallen branches, twigs). An instance becomes a real AFrontiersPickup (the
	 * field's PickupClass) when an empty hand comes near it, and stays one; which instances were taken is saved.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Pickup")
	bool bPickup = false;

	/** Weight feel of a picked-up instance: 0 = rigid in the hand, higher = trails the hand (heavier). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Pickup", meta = (ClampMin = "0"))
	float PickupFollowSpeed = 0.f;

	/**
	 * Trees that can be chopped down: the first axe hit swaps the instance for an AFrontiersTree (the field's TreeClass),
	 * which is felled, limbed and bucked from there. Which instances became trees is saved. Needs bCollision.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Chop")
	bool bChoppable = false;

	/** Species toughness for chopping (pines ~0.8, gums 1.0, cypress 1.1, oaks and cedar 1.3). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Chop", meta = (ClampMin = "0.1"))
	float ChopHardness = 1.f;
};

/** An instance of a pickup set that was turned into an actor. Matched back by set name and position on load. */
USTRUCT()
struct FFrontiersTakenInstance
{
	GENERATED_BODY()

	UPROPERTY(SaveGame)
	FName Set;

	UPROPERTY(SaveGame)
	FTransform Xf;
};

/**
 * Builds hierarchical instanced static mesh components from point lists generated offline
 * (see SourceArt/Island/Tools/gen_scatter.py). One HISM per set; instances are saved with the level,
 * so the game pays nothing to build them. Distance culling and dithered LOD fades keep Quest cost bounded.
 * Usage (editor): fill Sets, press Rebuild (or call Rebuild from Python).
 */
UCLASS()
class FRONTIERS1650_API AFrontiersInstanceField : public AActor, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersInstanceField();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	TArray<FFrontiersInstanceSet> Sets;

	/**
	 * Only instances within this distance of the actor (camp) are static and cast baked shadows; farther ones go into
	 * a movable component that casts none and is lit by the volumetric lightmap. Sending all ~97k island trees to
	 * Lightmass crashed it (Embree), and 35 m-radius near sets with default lightmaps still baked >30 min (2026-11-29).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Lighting")
	float StaticShadowRadius = 12000.f;

	/** Per-instance lightmap size for the near (static) instances. Tiny on purpose: trees are mostly self-shadowed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Lighting")
	int32 NearLightmapRes = 8;

	/**
	 * Actors with this tag (buildings, palisade, wharf) clear the vegetation under them on Rebuild: any instance whose
	 * position falls inside the actor's local bounding box, grown by ClearMargin in X/Y, is skipped. Moving a building
	 * and pressing Rebuild keeps the ground under it clean.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Clearing")
	FName ClearTag = TEXT("F1650.ClearsVegetation");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Clearing", meta = (ClampMin = "0"))
	float ClearMargin = 150.f;

	/**
	 * Used for sets whose InstancesPerLeaf is 0 and that collide (trees). 0 keeps the engine's choice.
	 * Measured 2026-11-29 at the spawn, ES3.1 preview with the Quest 2 profile (no mobile GPUScene, so LOD is picked
	 * per cluster): engine default 2980 draws / 3.7M tris; 16 per leaf 1675 / 8.6M; 128 per leaf 934 / 32M. Bigger
	 * clusters trade draws for triangles badly, so the default stays until mobile GPUScene or far-tree HLODs exist.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Batching", meta = (ClampMin = "0"))
	int32 TreeInstancesPerLeaf = 0;

	/**
	 * Build the instance components at load from Content/Data/Instances/<CacheName>.f1si (written by Rebuild) instead of
	 * saving them in the map. The components are transient, so the map stays small: with every instance saved in it the
	 * island map reached 104.8 MB, at GitHub's 100 MB file limit (2026-11-30). Costs one file read and the HISM tree
	 * builds at level load. Off = the old behaviour (components saved in the map).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Cache")
	bool bInstancesFromCache = true;

	/** File name of this field's cache (set by the first Rebuild / WriteCacheFromComponents: <Level>_<ActorName>). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Instances|Cache")
	FString CacheName;

	/**
	 * Writes the cache from the components as they are now (no CSV re-read, nothing moves) and swaps them for transient
	 * ones built from it. Use once on a map saved before the cache existed, then save the level. Returns the instances.
	 */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Instances|Cache")
	int32 WriteCacheFromComponents();

	/** Clears and rebuilds every set from its CSV. Returns the total instance count. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Instances")
	int32 Rebuild();

	UFUNCTION(BlueprintPure, Category = "Instances")
	int32 GetInstanceCount() const;

	/** Actor spawned in place of a pickup-set instance. Blueprint children can add sounds or a different grip. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Pickup")
	TSubclassOf<AFrontiersPickup> PickupClass;

	/** Actor a choppable-set instance becomes on the first axe hit. Blueprint children add sounds, chips and cut material. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances|Chop")
	TSubclassOf<AFrontiersTree> TreeClass;

	/** An axe hit on a choppable instance turns it into a tree actor and passes the hit on. */
	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	/**
	 * Turns every pickup-set instance whose bounds reach within Radius of Location into an AFrontiersPickup.
	 * Called by the hands a few times a second (UFrontiersPickupSubsystem). Returns how many were spawned.
	 */
	int32 WakePickupsNear(const FVector& Location, float Radius);

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

	virtual void PostRegisterAllComponents() override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	/** Instances turned into actors so far (pickups and chopped trees; saved). */
	UPROPERTY(SaveGame)
	TArray<FFrontiersTakenInstance> Taken;

	/** What is actually removed from the components right now (differs from Taken just after a load). */
	TArray<FFrontiersTakenInstance> Applied;

	/** Components of sets whose instances can become actors (pickup or choppable sets). */
	struct FPickupComp
	{
		TWeakObjectPtr<UHierarchicalInstancedStaticMeshComponent> Comp;
		int32 SetIndex = INDEX_NONE;
	};
	TArray<FPickupComp> PickupComps;

	void CachePickupComps();
	/** Removes the instance of Set at Xf (within 2 cm). */
	bool RemoveInstanceAt(const FFrontiersTakenInstance& T);
	void RestoreInstance(const FFrontiersTakenInstance& T);


	UPROPERTY(Transient)
	TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Built;

	struct FCacheEntry
	{
		FName Set;
		bool bNear = false;
		TArray<FTransform> Xf; // actor space
	};
	UHierarchicalInstancedStaticMeshComponent* MakeComponent(const FFrontiersInstanceSet& Set, const TArray<FTransform>& List, bool bNear, bool bWorldSpace);
	FString GetCachePath() const;
	bool WriteCache(const TArray<FCacheEntry>& Entries);
	/** Builds the components from the cache file. INDEX_NONE if there is no valid cache. */
	int32 BuildFromCache();
	void RemoveHismComponents();

	static bool LoadCsv(const FString& Path, TArray<FTransform>& Out);
};
