#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Engine/HitResult.h"
#include "BallisticsSubsystem.generated.h"

class AActor;
class APawn;

USTRUCT(BlueprintType)
struct FRONTIERS1650_API FBallisticShot
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") FVector Origin = FVector::ZeroVector;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") FVector VelocityCmS = FVector::ZeroVector;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") float MassKg = 0.03f;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") float DiameterM = 0.0175f;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") float DragCoefficient = 0.47f;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") float BaseDamage = 100.f;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") TObjectPtr<AActor> Causer;
	UPROPERTY(BlueprintReadWrite, Category = "Ballistics") TObjectPtr<APawn> Instigator;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FBallImpact, const FHitResult&, Hit, float, SpeedMS, float, Damage);

/**
 * Simulates musket balls as points with gravity and quadratic drag, line-tracing each step.
 * No actors, no components, no per-ball allocation: a flat array that ticks only while it is non-empty.
 * Console: f1650.DebugBallistics 1 draws trajectories.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersBallisticsSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "Frontiers|Ballistics")
	void FireBall(const FBallisticShot& Shot);

	UPROPERTY(BlueprintAssignable, Category = "Frontiers|Ballistics")
	FBallImpact OnImpact;

	/** Balls older than this are dropped (spent). */
	float MaxLifetime = 4.f;
	/** Fixed simulation step. 1/120 s keeps steps ~3 m at muzzle velocity. */
	float StepSeconds = 1.f / 120.f;
	int32 MaxActive = 64;

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return Balls.Num() > 0; }

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	struct FBall
	{
		FVector Pos;
		FVector Vel;		// cm/s
		float InitialSpeed;	// cm/s
		float DragK;		// 1/cm  (a = -K |v| v)
		float MassKg;
		float BaseDamage;
		float Age;
		TWeakObjectPtr<AActor> Causer;
		TWeakObjectPtr<APawn> Instigator;
	};
	TArray<FBall> Balls;
	float Accumulator = 0.f;

	/** Returns false when the ball is finished. */
	bool StepBall(FBall& B, float Dt);
};
