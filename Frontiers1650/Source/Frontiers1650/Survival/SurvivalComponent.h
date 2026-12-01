#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SurvivalComponent.generated.h"

class USurvivalComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FSurvivalChanged, USurvivalComponent*, Survival);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FSurvivalDied);

/**
 * Health, hunger, thirst, stamina and a simple warmth value.
 * Runs on a 1 Hz timer, not on tick. All stats are 0..Max where Max = 100 means "full / well".
 * Rates are per in-game minute of real time so they are easy to tune.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API USurvivalComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	USurvivalComponent();

	// --- Current values (saved) ---
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Survival")
	float Health = 100.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Survival")
	float Hunger = 100.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Survival")
	float Thirst = 100.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Survival")
	float Stamina = 100.f;
	/** 100 = comfortable. Drops when cold, recovers near fire or shelter. Placeholder for full exposure model. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Survival")
	float Warmth = 100.f;

	// --- Tuning ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float MaxValue = 100.f;
	/** Full to empty in ~100 minutes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float HungerPerMinute = 1.0f;
	/** Full to empty in ~60 minutes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float ThirstPerMinute = 1.6f;
	/** Player setting (menu: World > Survival): 1 normal, 0.5 relaxed, 0 off. Scales hunger and thirst drain. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning", meta = (ClampMin = "0"))
	float NeedsRateScale = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float StaminaSprintPerSecond = 3.6f;   // 0.3.36: ~28 s of running from full (was 9: ~11 s)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float StaminaRegenPerSecond = 6.f;
	/** Regen is slower when hungry or thirsty (multiplier at 0 hunger/thirst). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float StarvingRegenMultiplier = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float StarvationDamagePerSecond = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float HealthRegenPerSecondWhenFed = 0.08f;
	/** Ambient warmth target when not near a fire. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Tuning")
	float AmbientWarmthTarget = 75.f;

	UPROPERTY(BlueprintAssignable, Category = "Survival")
	FSurvivalChanged OnChanged;
	UPROPERTY(BlueprintAssignable, Category = "Survival")
	FSurvivalDied OnDied;

	/** Set by the pawn when sprint input is held and the player is moving. */
	UFUNCTION(BlueprintCallable, Category = "Survival")
	void SetSprinting(bool bNewSprinting) { bSprinting = bNewSprinting; }

	UFUNCTION(BlueprintPure, Category = "Survival")
	bool CanSprint() const { return Stamina > 5.f && !bExhausted; }

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void Eat(float Nutrition, float Hydration, float HealthDelta = 0.f);

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void Drink(float Hydration) { Eat(0.f, Hydration, 0.f); }

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void ApplyDamage(float Amount);

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void SpendStamina(float Amount);

	/** Fires call this for players in range: pushes warmth target up until the next tick. */
	UFUNCTION(BlueprintCallable, Category = "Survival")
	void AddHeatSource(float WarmthTarget) { PendingHeatTarget = FMath::Max(PendingHeatTarget, WarmthTarget); }

	UFUNCTION(BlueprintPure, Category = "Survival")
	bool IsDead() const { return Health <= 0.f; }

	UFUNCTION(BlueprintPure, Category = "Survival")
	FString Describe() const;

	/** Restore values after load; does not fire OnDied. */
	void RestoreValues(float InHealth, float InHunger, float InThirst, float InStamina, float InWarmth);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	void StepSurvival();
	void Clamp();

	static constexpr float StepSeconds = 1.f;
	FTimerHandle StepTimer;
	bool bSprinting = false;
	bool bExhausted = false;
	float PendingHeatTarget = 0.f;
};
