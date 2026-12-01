#include "Survival/SurvivalComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"

USurvivalComponent::USurvivalComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void USurvivalComponent::BeginPlay()
{
	Super::BeginPlay();
	GetWorld()->GetTimerManager().SetTimer(StepTimer, this, &USurvivalComponent::StepSurvival, StepSeconds, true);
}

void USurvivalComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(StepTimer);
	}
	Super::EndPlay(EndPlayReason);
}

void USurvivalComponent::StepSurvival()
{
	if (IsDead()) return;
	const float Dt = StepSeconds;

	Hunger -= HungerPerMinute * NeedsRateScale * Dt / 60.f;
	Thirst -= ThirstPerMinute * NeedsRateScale * Dt / 60.f;

	const float Nourished = FMath::Min(Hunger, Thirst) / MaxValue; // 0..1
	const float RegenMult = FMath::Lerp(StarvingRegenMultiplier, 1.f, Nourished);

	if (bSprinting)
	{
		Stamina -= StaminaSprintPerSecond * Dt;
		if (Stamina <= 0.f) bExhausted = true;
	}
	else
	{
		Stamina += StaminaRegenPerSecond * RegenMult * Dt;
	}
	if (bExhausted && Stamina > 25.f) bExhausted = false;

	// Warmth drifts toward the ambient target, or a nearby fire's target.
	const float Target = PendingHeatTarget > 0.f ? PendingHeatTarget : AmbientWarmthTarget;
	PendingHeatTarget = 0.f;
	Warmth = FMath::FInterpConstantTo(Warmth, Target, Dt, 0.5f);

	if (Hunger <= 0.f || Thirst <= 0.f)
	{
		Health -= StarvationDamagePerSecond * Dt * ((Hunger <= 0.f && Thirst <= 0.f) ? 2.f : 1.f);
	}
	else if (Warmth < 25.f)
	{
		Health -= 0.1f * Dt;
	}
	else if (Nourished > 0.5f)
	{
		Health += HealthRegenPerSecondWhenFed * Dt;
	}

	Clamp();
	OnChanged.Broadcast(this);
	if (IsDead()) OnDied.Broadcast();
}

void USurvivalComponent::Clamp()
{
	Health = FMath::Clamp(Health, 0.f, MaxValue);
	Hunger = FMath::Clamp(Hunger, 0.f, MaxValue);
	Thirst = FMath::Clamp(Thirst, 0.f, MaxValue);
	Stamina = FMath::Clamp(Stamina, 0.f, MaxValue);
	Warmth = FMath::Clamp(Warmth, 0.f, MaxValue);
}

void USurvivalComponent::Eat(float Nutrition, float Hydration, float HealthDelta)
{
	if (IsDead()) return;
	Hunger += Nutrition;
	Thirst += Hydration;
	Health += HealthDelta;
	Clamp();
	OnChanged.Broadcast(this);
	if (IsDead()) OnDied.Broadcast();
}

void USurvivalComponent::ApplyDamage(float Amount)
{
	if (IsDead() || Amount <= 0.f) return;
	Health -= Amount;
	Clamp();
	OnChanged.Broadcast(this);
	if (IsDead()) OnDied.Broadcast();
}

void USurvivalComponent::SpendStamina(float Amount)
{
	Stamina -= Amount;
	if (Stamina <= 0.f) bExhausted = true;
	Clamp();
	OnChanged.Broadcast(this);
}

void USurvivalComponent::RestoreValues(float InHealth, float InHunger, float InThirst, float InStamina, float InWarmth)
{
	Health = InHealth; Hunger = InHunger; Thirst = InThirst; Stamina = InStamina; Warmth = InWarmth;
	bExhausted = false;
	Clamp();
	OnChanged.Broadcast(this);
}

FString USurvivalComponent::Describe() const
{
	return FString::Printf(TEXT("HP %3.0f  Food %3.0f  Water %3.0f\nStam %3.0f  Warm %3.0f"), Health, Hunger, Thirst, Stamina, Warmth);
}
