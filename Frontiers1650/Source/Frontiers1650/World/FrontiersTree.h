#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersTree.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UProceduralMeshComponent;
class UMaterialInterface;
class USoundBase;
class UNiagaraSystem;
class AFrontiersPickup;
class AFrontiersLogPiece;

/** Trunk measurements taken from the mesh itself (local space of the tree, cm). */
USTRUCT()
struct FFrontiersTrunkShape
{
	GENERATED_BODY()

	float BaseZ = 0.f;
	float TopZ = 1000.f;
	/** Trunk radius a little above the ground. */
	float Radius = 15.f;
	/** Height where the branches/crown begin. */
	float CrownZ = 450.f;
	/** Bounding box of the crown (everything above CrownZ). */
	FBox Crown = FBox(ForceInit);

	/** Trunk radius at height Z (linear taper to 45 % at the top). */
	float RadiusAt(float Z) const;
	bool IsValid() const { return TopZ > BaseZ + 50.f; }
};

namespace FrontiersChop
{
	/** Measures a mesh's trunk and crown from its LOD0 vertices (Z up, trunk on the local Z axis). */
	FRONTIERS1650_API FFrontiersTrunkShape MeasureTrunk(const UProceduralMeshComponent* Proc);
	/** Convex hull points of a tapered cylinder between Z0 and Z1 (12 sides), for proc-mesh physics. */
	FRONTIERS1650_API TArray<FVector> CylinderHull(const FFrontiersTrunkShape& Shape, float Z0, float Z1, float Scale = 1.f);
	/** Copies every section and material of From into a fresh To (To keeps its own transform). */
	FRONTIERS1650_API void CopySections(const UProceduralMeshComponent* From, UProceduralMeshComponent* To);
	/** Wood density used for log mass (kg/m^3, green pine/oak ~ 550-900). */
	constexpr float WoodDensity = 700.f;
}

/**
 * A standing tree you can chop down with an axe, fell, limb and buck into logs.
 *
 * Usually not placed by hand: AFrontiersInstanceField swaps an instance of a choppable set (the island's 91k trees) for
 * one of these on the first axe hit, so only trees someone is actually chopping cost anything.
 *
 * Chopping: the first hit sets the notch height (25-140 cm above the ground). Hits near the notch do full damage, hits
 * well above or below it little, hits in the leaves none. The trunk's health comes from its measured radius and the
 * species' Hardness. Each hit plays a chop, throws chips (ChipsFX) and calls OnChopHit for Blueprint polish.
 *
 * Felling: the mesh is copied to a procedural mesh and sliced at the notch (needs the tree mesh's Allow CPU Access in
 * cooked builds), with end-grain caps (CutMaterial). The stump stays; the trunk hinges over away from the person
 * chopping, accelerating like a falling pole, until it meets the ground, then hands over to physics to settle.
 *
 * Procedural branch cutting: axe hits on a fallen tree's crown lop branches off (each a real AFrontiersPickup branch
 * from BranchMesh); after LopsToClearCrown lops the whole crown is sliced away into branches and twig bundles, leaving
 * a clean trunk. Hits on the trunk buck it: enough damage at one spot slices it there, and the cut-off piece becomes an
 * AFrontiersLogPiece (physics, grabbable when light enough, can be cut again).
 *
 * Saved: chop progress, felled state, notch and fall direction (a felled tree comes back as its stump). The fallen
 * trunk and log pieces are not saved yet; branches and twigs are (they are pickups).
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersTree : public AActor, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersTree();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tree")
	TObjectPtr<UStaticMeshComponent> Standing;

	/** The tree's art. Saved, so a respawned tree gets its mesh back. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Tree")
	TObjectPtr<UStaticMesh> TreeMesh;

	/** Species toughness: pines ~0.8, gums 1.0, oaks and cedar 1.3, cypress 1.1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Tree|Chop", meta = (ClampMin = "0.1"))
	float Hardness = 1.f;

	/** Felling health = HealthBase + HealthPerSize * (radius / 15 cm)^1.5, times Hardness. A 25 dmg axe swing at 15 cm radius: ~6 hits. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Chop")
	float HealthBase = 30.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Chop")
	float HealthPerSize = 110.f;
	/** Bucking a fallen trunk costs this fraction of felling it (per cut, by the local radius). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Chop")
	float BuckFraction = 0.55f;
	/** Axe hits on the crown of a fallen tree before the whole crown comes away. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Chop", meta = (ClampMin = "1"))
	int32 LopsToClearCrown = 6;

	/** End-grain material for the cut faces (stump top, log ends). Empty = the bark material. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Art")
	TObjectPtr<UMaterialInterface> CutMaterial;

	/** Branch and twig meshes lopped branches spawn as (the instance field passes its deadfall meshes). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Tree|Art")
	TObjectPtr<UStaticMesh> BranchMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Tree|Art")
	TObjectPtr<UStaticMesh> TwigMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Art")
	TSubclassOf<AFrontiersPickup> PickupClass;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|Art")
	TSubclassOf<AFrontiersLogPiece> LogPieceClass;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TArray<TObjectPtr<USoundBase>> ChopSounds;
	/** Played once when the cut is ~70 % through. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<USoundBase> CreakSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<USoundBase> FallSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<USoundBase> ImpactSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<USoundBase> LopSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<UNiagaraSystem> ChipsFX;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tree|FX")
	TObjectPtr<UNiagaraSystem> LeavesFX;

	/** 0..1 through the felling cut. */
	UFUNCTION(BlueprintPure, Category = "Tree")
	float GetChopProgress() const;

	UFUNCTION(BlueprintPure, Category = "Tree")
	bool IsFelled() const { return bFelled; }

	UFUNCTION(BlueprintImplementableEvent, Category = "Tree")
	void OnChopHit(FVector Location, FVector Normal, float Progress, bool bOnFelledTree);
	UFUNCTION(BlueprintImplementableEvent, Category = "Tree")
	void OnFelled(FVector FallDirection);
	UFUNCTION(BlueprintImplementableEvent, Category = "Tree")
	void OnLanded(FVector TipLocation);

	/** Called by the instance field right after spawning (before the first frame). */
	void InitFromInstance(UStaticMesh* InMesh, float InHardness, UStaticMesh* InBranch, UStaticMesh* InTwig,
		TSubclassOf<AFrontiersPickup> InPickupClass);

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;
	virtual void Tick(float DeltaSeconds) override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

private:
	UPROPERTY(SaveGame)
	float ChopDamage = 0.f;
	/** Local Z of the felling cut; < 0 until the first hit. */
	UPROPERTY(SaveGame)
	float NotchZ = -1.f;
	UPROPERTY(SaveGame)
	bool bFelled = false;
	UPROPERTY(SaveGame)
	FVector FallDir = FVector::ForwardVector;

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Stump;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Trunk;

	FFrontiersTrunkShape Shape;
	bool bShapeKnown = false;
	bool bCreaked = false;
	bool bLimbed = false;
	int32 Lops = 0;
	TMap<int32, float> BuckDamage;

	// Falling (kinematic hinge until the trunk meets the ground)
	bool bFalling = false;
	float FallAngle = 0.f;
	float FallRate = 0.f;
	FVector Pivot = FVector::ZeroVector;
	FVector FallAxis = FVector::RightVector;
	FTransform TrunkStart;

	void ApplyMesh();
	void EnsureShape();
	float FellHealth() const;
	/** Slice the standing mesh at the notch. bKeepTrunk false = stump only (restore from a save). */
	bool CutAtNotch(bool bKeepTrunk);
	void BeginFall(const FVector& AwayFrom);
	void Land(const FVector& Tip);
	void ChopFelled(const FVector& Hit, float Damage);
	void ClearCrown();
	void SpawnBranch(const FVector& At, bool bTwig);
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume = 1.f) const;
	void FxAt(UNiagaraSystem* Fx, const FVector& At, const FVector& Normal) const;
};

/**
 * A length of trunk cut from a felled tree: procedural mesh, physics, can be bucked again with an axe, and carried when
 * light enough (UGrabbableComponent, heavier logs trail the hand). Not saved yet.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersLogPiece : public AActor
{
	GENERATED_BODY()

public:
	AFrontiersLogPiece();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Log")
	TObjectPtr<UProceduralMeshComponent> Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Log")
	TObjectPtr<class UGrabbableComponent> Grip;

	/** Logs heavier than this can't be lifted, only cut. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Log")
	float MaxCarryKg = 45.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Log")
	TObjectPtr<UMaterialInterface> CutMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Log")
	TArray<TObjectPtr<USoundBase>> ChopSounds;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Log")
	TObjectPtr<UNiagaraSystem> ChipsFX;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Log")
	float Hardness = 1.f;

	/** Takes the sections of Source (already sliced) and the trunk shape between Z0 and Z1 (Source's local space). */
	void InitFrom(const UProceduralMeshComponent* Source, const FFrontiersTrunkShape& InShape, float Z0, float Z1);

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

private:
	FFrontiersTrunkShape Shape;
	float ZMin = 0.f;
	float ZMax = 100.f;
	TMap<int32, float> BuckDamage;

	void RefreshPhysics();
};
