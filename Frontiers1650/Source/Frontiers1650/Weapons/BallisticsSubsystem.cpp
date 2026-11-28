#include "Weapons/BallisticsSubsystem.h"
#include "Frontiers1650.h"
#include "Engine/World.h"
#include "Engine/HitResult.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/Controller.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "Components/PrimitiveComponent.h"
#include "DrawDebugHelpers.h"
#include "HAL/IConsoleManager.h"

static TAutoConsoleVariable<int32> CVarDebugBallistics(
	TEXT("f1650.DebugBallistics"), 0, TEXT("Draw musket ball trajectories (1 = on)."), ECVF_Cheat);

bool UFrontiersBallisticsSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UFrontiersBallisticsSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UFrontiersBallisticsSubsystem, STATGROUP_Tickables);
}

void UFrontiersBallisticsSubsystem::FireBall(const FBallisticShot& Shot)
{
	if (Balls.Num() >= MaxActive)
	{
		Balls.RemoveAt(0, 1, EAllowShrinking::No);
	}
	// Quadratic drag: a = 0.5 * rho * Cd * A / m * |v| v. Computed in SI then converted to per-cm.
	const float Rho = 1.225f;
	const float Area = PI * FMath::Square(Shot.DiameterM * 0.5f);
	const float KSI = 0.5f * Rho * Shot.DragCoefficient * Area / FMath::Max(Shot.MassKg, 0.001f); // 1/m

	FBall B;
	B.Pos = Shot.Origin;
	B.Vel = Shot.VelocityCmS;
	B.InitialSpeed = FMath::Max(1.f, Shot.VelocityCmS.Size());
	B.DragK = KSI / 100.f;
	B.MassKg = Shot.MassKg;
	B.BaseDamage = Shot.BaseDamage;
	B.Age = 0.f;
	B.Causer = Shot.Causer;
	B.Instigator = Shot.Instigator;
	Balls.Add(B);
}

void UFrontiersBallisticsSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	Accumulator += FMath::Min(DeltaTime, 0.1f);
	while (Accumulator >= StepSeconds && Balls.Num() > 0)
	{
		Accumulator -= StepSeconds;
		for (int32 i = Balls.Num() - 1; i >= 0; --i)
		{
			if (!StepBall(Balls[i], StepSeconds))
			{
				Balls.RemoveAtSwap(i, 1, EAllowShrinking::No);
			}
		}
	}
	if (Balls.Num() == 0) Accumulator = 0.f;
}

bool UFrontiersBallisticsSubsystem::StepBall(FBall& B, float Dt)
{
	UWorld* World = GetWorld();
	B.Age += Dt;
	if (!World || B.Age > MaxLifetime) return false;

	const FVector Gravity(0.f, 0.f, World->GetGravityZ());
	const float Speed = B.Vel.Size();
	const FVector Accel = Gravity - B.DragK * Speed * B.Vel;
	const FVector NewVel = B.Vel + Accel * Dt;
	const FVector NewPos = B.Pos + (B.Vel + NewVel) * 0.5f * Dt;

	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersBall), true);
	if (AActor* C = B.Causer.Get()) Params.AddIgnoredActor(C);
	if (APawn* P = B.Instigator.Get()) Params.AddIgnoredActor(P);
	Params.bReturnPhysicalMaterial = true;

	FHitResult Hit;
	const bool bHit = World->LineTraceSingleByChannel(Hit, B.Pos, NewPos, ECC_Projectile, Params);

	if (CVarDebugBallistics.GetValueOnGameThread() > 0)
	{
		DrawDebugLine(World, B.Pos, bHit ? Hit.ImpactPoint : NewPos, FColor::Orange, false, 3.f, 0, 0.3f);
	}

	if (bHit)
	{
		const float ImpactSpeed = Speed;
		const float EnergyFrac = FMath::Square(ImpactSpeed / B.InitialSpeed);
		const float Damage = B.BaseDamage * EnergyFrac;
		AController* InstigatorController = B.Instigator.IsValid() ? B.Instigator->GetController() : nullptr;
		if (AActor* HitActor = Hit.GetActor())
		{
			UGameplayStatics::ApplyPointDamage(HitActor, Damage, B.Vel.GetSafeNormal(), Hit, InstigatorController, B.Causer.Get(), UDamageType::StaticClass());
		}
		if (UPrimitiveComponent* Comp = Hit.GetComponent())
		{
			if (Comp->IsSimulatingPhysics())
			{
				// Momentum transfer in UE units (kg*cm/s).
				Comp->AddImpulseAtLocation(B.Vel * B.MassKg, Hit.ImpactPoint);
			}
		}
		OnImpact.Broadcast(Hit, ImpactSpeed / 100.f, Damage);
		return false;
	}

	B.Pos = NewPos;
	B.Vel = NewVel;
	return true;
}
