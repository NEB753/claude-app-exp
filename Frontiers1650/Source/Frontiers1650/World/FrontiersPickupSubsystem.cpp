#include "World/FrontiersPickupSubsystem.h"
#include "World/FrontiersInstanceField.h"

void UFrontiersPickupSubsystem::Register(AFrontiersInstanceField* Field)
{
	Fields.AddUnique(Field);
}

void UFrontiersPickupSubsystem::Unregister(AFrontiersInstanceField* Field)
{
	Fields.Remove(Field);
}

int32 UFrontiersPickupSubsystem::WakeNear(const FVector& Location, float Radius)
{
	int32 N = 0;
	for (int32 i = Fields.Num() - 1; i >= 0; --i)
	{
		if (AFrontiersInstanceField* F = Fields[i].Get())
		{
			N += F->WakePickupsNear(Location, Radius);
		}
		else
		{
			Fields.RemoveAtSwap(i);
		}
	}
	return N;
}

#if !UE_BUILD_SHIPPING
// Test aid without a headset (desktop -game):
//   f1650.Pickups.Wake [radius cm] [x y z]   wake pickup instances near a point (default: the player's feet)
//   f1650.Pickups.Report                     log every AFrontiersPickup: location, linear speed, sleeping, overlay
//   f1650.Pickups.Outline [material]         put the hover overlay on the pickup nearest the player (as the hand does)
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Components/StaticMeshComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "World/FrontiersPickup.h"

namespace
{
	FVector PlayerFeet(UWorld* W)
	{
		APawn* P = UGameplayStatics::GetPlayerPawn(W, 0);
		return P ? P->GetActorLocation() - FVector(0, 0, 90.f) : FVector::ZeroVector;
	}
}

static FAutoConsoleCommandWithWorldAndArgs GF1650PickupsWake(TEXT("f1650.Pickups.Wake"), TEXT("Wake pickup instances near a point"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		UFrontiersPickupSubsystem* S = World ? World->GetSubsystem<UFrontiersPickupSubsystem>() : nullptr;
		if (!S) return;
		const float R = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 300.f;
		FVector L = PlayerFeet(World);
		if (Args.Num() >= 4)
		{
			L = FVector(FCString::Atof(*Args[1]), FCString::Atof(*Args[2]), FCString::Atof(*Args[3]));
		}
		const int32 N = S->WakeNear(L, R);
		UE_LOG(LogTemp, Log, TEXT("f1650.Pickups.Wake: %d instances woken within %.0f cm of %s"), N, R, *L.ToCompactString());
	}));

static FAutoConsoleCommandWithWorld GF1650PickupsReport(TEXT("f1650.Pickups.Report"), TEXT("Log every pickup actor"),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		int32 N = 0;
		for (TActorIterator<AFrontiersPickup> It(World); It; ++It)
		{
			UStaticMeshComponent* C = It->FindComponentByClass<UStaticMeshComponent>();
			UE_LOG(LogTemp, Log, TEXT("f1650.Pickups.Report %s at %s speed %.1f cm/s sim %d asleep %d overlay %s"),
				*It->GetName(), *It->GetActorLocation().ToCompactString(),
				C ? C->GetPhysicsLinearVelocity().Size() : -1.f, C ? C->IsSimulatingPhysics() : 0,
				C ? !C->IsAnyRigidBodyAwake() : 0, C && C->GetOverlayMaterial() ? *C->GetOverlayMaterial()->GetName() : TEXT("none"));
			++N;
		}
		UE_LOG(LogTemp, Log, TEXT("f1650.Pickups.Report: %d pickup actors"), N);
	}));

static FAutoConsoleCommandWithWorldAndArgs GF1650PickupsOutline(TEXT("f1650.Pickups.Outline"), TEXT("Overlay the hover outline on the nearest pickup"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const FString Path = Args.Num() ? Args[0] : TEXT("/Game/Materials/FX/M_HoverOutline.M_HoverOutline");
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Path);
		const FVector L = PlayerFeet(World);
		AFrontiersPickup* Best = nullptr;
		float BestD = TNumericLimits<float>::Max();
		for (TActorIterator<AFrontiersPickup> It(World); It; ++It)
		{
			const float D = FVector::DistSquared(It->GetActorLocation(), L);
			if (D < BestD) { BestD = D; Best = *It; }
		}
		if (Best && M)
		{
			TInlineComponentArray<UMeshComponent*> Meshes(Best);
			for (UMeshComponent* C : Meshes) { C->SetOverlayMaterial(M); }
		}
		UE_LOG(LogTemp, Log, TEXT("f1650.Pickups.Outline: %s on %s (%.0f cm away)"), M ? *M->GetName() : TEXT("material not found"),
			Best ? *Best->GetName() : TEXT("no pickup"), Best ? FMath::Sqrt(BestD) : 0.f);
	}));
#endif
