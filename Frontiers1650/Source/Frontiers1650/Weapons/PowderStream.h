#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "PowderStream.generated.h"

/**
 * Falling powder grains (neb 2026-11-30: "particles for the gunpowder falling in"). A handful of tiny instanced grains
 * in world space, integrated on the CPU only while any are alive: no Niagara asset, nothing ticks when idle.
 * Emit() from a pouring charger or flask; grains fall under gravity and vanish after Lifetime or LandDepth.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UPowderStreamComponent : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()

public:
	UPowderStreamComponent();

	/** Grains per second while pouring. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Powder")
	float Rate = 110.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Powder")
	float Lifetime = 0.55f;

	/** Grain size, cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Powder")
	float GrainSize = 0.32f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Powder")
	int32 MaxGrains = 70;

	/** Pour from World (the spout) with this initial direction this frame. */
	void Emit(const FVector& World, const FVector& Direction, float DeltaTime);

	/** Grains vanish this far below where they left the spout (the muzzle / pan swallows them). */
	float LandDepth = 40.f;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void BeginPlay() override;

private:
	struct FGrain { FVector P; FVector V; float Age; float StartZ; float Scale; };
	TArray<FGrain> Grains;
	float SpawnAccum = 0.f;
	void Rebuild();
};
