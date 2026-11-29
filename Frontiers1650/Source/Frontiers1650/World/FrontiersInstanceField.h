#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FrontiersInstanceField.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMesh;

/** One species / mesh placed from a pre-computed point list (SourceArt/Island/Masks/Scatter/<Species>.csv). */
USTRUCT(BlueprintType)
struct FFrontiersInstanceSet
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	TObjectPtr<UStaticMesh> Mesh = nullptr;

	/** CSV path, absolute or relative to the project directory. Columns: x_cm, y_cm, z_cm, yaw_deg, scale. */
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
};

/**
 * Builds hierarchical instanced static mesh components from point lists generated offline
 * (see SourceArt/Island/Tools/gen_scatter.py). One HISM per set; instances are saved with the level,
 * so the game pays nothing to build them. Distance culling and dithered LOD fades keep Quest cost bounded.
 * Usage (editor): fill Sets, press Rebuild (or call Rebuild from Python).
 */
UCLASS()
class FRONTIERS1650_API AFrontiersInstanceField : public AActor
{
	GENERATED_BODY()

public:
	AFrontiersInstanceField();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Instances")
	TArray<FFrontiersInstanceSet> Sets;

	/** Clears and rebuilds every set from its CSV. Returns the total instance count. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Instances")
	int32 Rebuild();

	UFUNCTION(BlueprintPure, Category = "Instances")
	int32 GetInstanceCount() const;

private:
	UPROPERTY()
	TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Built;

	static bool LoadCsv(const FString& Path, TArray<FTransform>& Out);
};
