#pragma once

#include "CoreMinimal.h"
#include "FirearmTypes.generated.h"

UENUM(BlueprintType)
enum class EFirearmLock : uint8
{
	/** Serpentine lowers a smouldering match cord into an open pan. Standard infantry arm of the 1650s. */
	Matchlock,
	/** Flint strikes a steel (frizzen/battery) over a closed pan. Snaphance / English lock / early "true" flintlock family. */
	Flintlock
};

/** Every balancing value in one place. These are fictional gameplay numbers, not ballistics claims; see HISTORICAL_REFERENCES.md. */
USTRUCT(BlueprintType)
struct FRONTIERS1650_API FFirearmTuning
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float MuzzleVelocityMS = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float BallMassKg = 0.030f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float BallDiameterM = 0.0175f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float DragCoefficient = 0.47f;
	/** Cone half-angle of random dispersion (smoothbore, undersized ball). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float SpreadDegrees = 0.9f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float BaseDamage = 120.f;
	/** Velocity multiplier when fired without ramming the ball home. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics")
	float UnrammedVelocityScale = 0.65f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float IgnitionDelayMin = 0.12f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float IgnitionDelayMax = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float HangFireChance = 0.05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float HangFireExtraDelayMax = 1.2f;
	/** Chance the pan flashes but the main charge does not light ("flash in the pan"), at zero fouling and full condition. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float FlashInPanBaseChance = 0.04f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float FlashInPanPerFouling = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float WetFlashInPanChance = 0.6f;
	/** Flintlock only: chance that the flint throws a usable spark at full condition. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float SparkChance = 0.85f;
	/** Matchlock only: seconds a lit match lasts before it must be relit. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ignition")
	float MatchBurnSeconds = 240.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loading")
	int32 RamStrokesRequired = 2;
	/** Muzzle must point at least this far up (dot with world up) to pour powder / seat a ball. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loading")
	float MuzzleUpDot = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Feel")
	float RecoilBackCm = 6.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Feel")
	float RecoilPitchDeg = 9.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Feel")
	float FireHapticAmplitude = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Feel")
	float FireHapticSeconds = 0.18f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Maintenance")
	float FoulingPerShot = 0.12f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Maintenance")
	float FoulingCleanedPerStroke = 0.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Maintenance")
	float WearPerShot = 0.004f;
};

/** Everything about the load. Saved. */
USTRUCT(BlueprintType)
struct FRONTIERS1650_API FFirearmState
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bPowder = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bBall = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	int32 RamStrokes = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bPanPrimed = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bPanCoverOpen = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bMatchLit = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	float MatchSecondsLeft = 0.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bCocked = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	bool bWet = false;
	/** 0 clean .. 1 badly fouled. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	float Fouling = 0.f;
	/** 1 new .. 0 broken lock. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "State")
	float Condition = 1.f;
};

UENUM(BlueprintType)
enum class EReloadStep : uint8
{
	PowderPoured,
	PowderRejected,
	BallSeated,
	BallRejected,
	BallRolledOut,
	RamStroke,
	Rammed,
	CleaningStroke,
	PanPrimed,
	PanRejected,
	PrimingSpilled,
	PanCoverOpened,
	PanCoverClosed,
	MatchLit,
	MatchOut,
	Cocked,
	Click,
	FlashInPan,
	Fired
};
