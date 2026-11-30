#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Core/FrontiersTypes.h"
#include "FrontiersSurfaceSubsystem.generated.h"

/**
 * What the ground is made of at a world position, for footsteps.
 *
 * The island terrain is one vertex-coloured mesh, so a trace alone can't tell sand from marsh mud. This reads a 2 m
 * surface grid baked offline (SourceArt/Island/Tools/gen_surface_map.py -> Content/Data/SurfaceMap.f1sm, staged as a
 * non-asset file) the first time it is asked. ~11 MB unpacked (one byte per 2 m cell), 72 KB on disk.
 * Outside the map, or when the file is missing, everything is Dirt.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersSurfaceSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UFrontiersSurfaceSubsystem* Get(const UObject* WorldContext);

	UFUNCTION(BlueprintPure, Category = "Surface")
	EFrontiersSurface GetSurfaceAt(const FVector& WorldLocation);

	/** The map's own answer, ignoring physical materials. False when there is no map or the point is outside it. */
	bool SampleMap(const FVector& WorldLocation, EFrontiersSurface& Out);

	/** Physical surface (SurfaceType1..9, see DefaultEngine.ini) to EFrontiersSurface. Default -> false. */
	static bool FromPhysicalSurface(uint8 PhysicalSurface, EFrontiersSurface& Out);

private:
	void LoadIfNeeded();

	bool bTriedLoad = false;
	TArray<uint8> Cells;
	FVector2f Origin = FVector2f::ZeroVector;
	float CellCm = 200.f;
	int32 Width = 0;
	int32 Height = 0;
};
