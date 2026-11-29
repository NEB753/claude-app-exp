#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FrontiersAmbience.generated.h"

class UAudioComponent;
class USoundBase;
class USoundAttenuation;

/** Where a sound belongs. Weights are recomputed a few times a second from the listener's position. */
UENUM(BlueprintType)
enum class EFrontiersAmbienceZone : uint8
{
	/** Always (wind in the pines, distant forest bed). */
	Everywhere,
	/** Fades in toward the shore (surf, lapping water, gulls). */
	Shore,
	/** Fades out toward the shore (songbirds, insects, woodpeckers). */
	Inland
};

/** A looping bed. */
USTRUCT(BlueprintType)
struct FFrontiersAmbienceLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	TObjectPtr<USoundBase> Sound = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience", meta = (ClampMin = "0", ClampMax = "2"))
	float Volume = 0.6f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	EFrontiersAmbienceZone Zone = EFrontiersAmbienceZone::Everywhere;

	/** Play from the nearest shore point (spatialised, so the surf has a direction) instead of as a 2D bed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	bool bAtNearestShore = false;
};

/** Random one-shot calls placed around the listener (gull, crow, woodpecker, branch creak). */
USTRUCT(BlueprintType)
struct FFrontiersAmbienceOneShot
{
	GENERATED_BODY()

	/** One is picked at random each time. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	TArray<TObjectPtr<USoundBase>> Sounds;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	EFrontiersAmbienceZone Zone = EFrontiersAmbienceZone::Inland;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience", meta = (ClampMin = "0.5"))
	float MinInterval = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience", meta = (ClampMin = "0.5"))
	float MaxInterval = 20.f;

	/** Distance from the listener, cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	FVector2D DistanceRange = FVector2D(1500.f, 4500.f);

	/** Height above the listener's feet, cm (birds call from the canopy). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	FVector2D HeightRange = FVector2D(300.f, 1500.f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	FVector2D VolumeRange = FVector2D(0.5f, 0.9f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	FVector2D PitchRange = FVector2D(0.94f, 1.06f);

	float NextTime = 0.f;
};

/**
 * Island soundscape: looping beds (wind, surf, insects) cross-faded by how close the listener is to the shore, random
 * spatialised one-shots around the listener, and a muffled, quieter mix indoors (a roof overhead and walls on most
 * sides). Updates at 4 Hz on a timer; nothing ticks per frame. One per level.
 *
 * Setup: place one, fill SoundLayers / OneShots with sounds (see Content/Python/setup_ambience.py, which also loads
 * ShorePoints from SourceArt/Island/Masks/shore_points.csv). Volume follows the menu's "Nature sounds" setting.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersAmbience : public AActor
{
	GENERATED_BODY()

public:
	AFrontiersAmbience();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	TArray<FFrontiersAmbienceLayer> SoundLayers;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience")
	TArray<FFrontiersAmbienceOneShot> OneShots;

	/** Shoreline samples in world XY (cm), about every 40 m. */
	UPROPERTY(EditAnywhere, Category = "Ambience|Shore")
	TArray<FVector2D> ShorePoints;

	/** Height of the water surface (cm), for placing the surf source. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience|Shore")
	float SeaLevel = -297.f;

	/** Full shore mix within this distance of the water (cm) ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience|Shore")
	float ShoreNear = 3000.f;

	/** ... and none beyond this. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience|Shore")
	float ShoreFar = 25000.f;

	/** Indoors: beds and calls are low-passed to this frequency (Hz) and scaled by IndoorVolume. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience|Indoors")
	float IndoorLowPassHz = 900.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambience|Indoors", meta = (ClampMin = "0", ClampMax = "1"))
	float IndoorVolume = 0.45f;

	/** Menu setting, 0..1. */
	UFUNCTION(BlueprintCallable, Category = "Ambience")
	void SetUserVolume(float InVolume);

	UFUNCTION(BlueprintPure, Category = "Ambience")
	bool IsListenerIndoors() const { return bIndoors; }

	UFUNCTION(BlueprintPure, Category = "Ambience")
	float GetShoreWeight() const { return ShoreWeight; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	void Update();
	bool GetListener(FVector& OutLocation, AActor*& OutPawn) const;
	float ZoneWeight(EFrontiersAmbienceZone Zone) const;
	bool TestIndoors(const FVector& Head, AActor* Ignore) const;
	void PlayOneShot(FFrontiersAmbienceOneShot& Shot, const FVector& Listener, float Weight);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> LayerComponents;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> OneShotAttenuation;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> ShoreAttenuation;

	FTimerHandle UpdateTimer;
	float UserVolume = 1.f;
	float ShoreWeight = 0.f;
	float IndoorBlend = 0.f;     // 0 outdoors .. 1 indoors, eased
	bool bIndoors = false;
	FVector NearestShore = FVector::ZeroVector;
};
