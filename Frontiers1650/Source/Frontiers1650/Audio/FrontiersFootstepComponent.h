#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/FrontiersTypes.h"
#include "FrontiersFootstepComponent.generated.h"

class USoundBase;
class USoundAttenuation;

/** Recordings for one kind of ground. Several variations each; the same one never plays twice in a row. */
USTRUCT(BlueprintType)
struct FFrontiersFootstepSounds
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<TObjectPtr<USoundBase>> Walk;

	/** Heavier footfalls when running. Empty = Walk, played louder. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<TObjectPtr<USoundBase>> Run;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "0"))
	float Volume = 1.f;
};

/**
 * Footsteps for the VR player (or any character): a step every stride of real ground covered, from stick locomotion
 * or from walking around the play space, with the sound picked by what is underfoot.
 *
 * Surface: a short trace down from the feet. Terrain tiles and creek chunks (actors tagged F1650.Island / F1650.Creek)
 * have no physical material per layer, so they ask UFrontiersSurfaceSubsystem (the baked 2 m surface map: forest
 * litter, sand, marsh mud, grass, wading water, shell drifts). Anything else uses its physical material's surface
 * type (SurfaceType1..9 = Dirt..Shell, DefaultEngine.ini) and falls back to NonTerrainSurface (wood: floors, wharf, logs).
 * Ticks at ~30 Hz; one trace per step. No sound assets are referenced in C++: set Sounds in the character Blueprint.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UFrontiersFootstepComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UFrontiersFootstepComponent();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TMap<EFrontiersSurface, FFrontiersFootstepSounds> Sounds;

	/** Ground covered per footfall (cm) when walking and at full run speed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "10"))
	float WalkStride = 72.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "10"))
	float RunStride = 120.f;

	/** Above this ground speed (cm/s) the run sounds and stride are used. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float RunSpeed = 320.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "0"))
	float WalkVolume = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "0"))
	float RunVolume = 0.9f;

	/** Random pitch spread (+-) so repeated recordings don't sound mechanical. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps", meta = (ClampMin = "0", ClampMax = "0.3"))
	float PitchJitter = 0.06f;

	/** Surface for things with no physical material that aren't terrain (house floors, the wharf, fallen logs). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	EFrontiersSurface NonTerrainSurface = EFrontiersSurface::Wood;

	/** Optional attenuation; empty = the sound assets' own. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TObjectPtr<USoundAttenuation> Attenuation;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	bool bEnabled = true;

	/** What the last step landed on (for UI, debug, wetness effects). */
	UFUNCTION(BlueprintPure, Category = "Footsteps")
	EFrontiersSurface GetLastSurface() const { return LastSurface; }

	/** The surface under a point, by the same rules the steps use. */
	UFUNCTION(BlueprintCallable, Category = "Footsteps")
	EFrontiersSurface TraceSurface(const FVector& From, FVector& OutGround) const;

	/** Called on every footfall after the sound; Blueprints can add splashes, dust or haptics. */
	UFUNCTION(BlueprintImplementableEvent, Category = "Footsteps")
	void OnFootstep(EFrontiersSurface Surface, FVector Location, bool bRunning);

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void BeginPlay() override;

private:
	void Step(float Speed);

	FVector LastPos = FVector::ZeroVector;
	float Travelled = 0.f;
	float SmoothedSpeed = 0.f;
	bool bLeftFoot = false;
	int32 LastIndex = INDEX_NONE;
	EFrontiersSurface LastSurface = EFrontiersSurface::Dirt;
};
