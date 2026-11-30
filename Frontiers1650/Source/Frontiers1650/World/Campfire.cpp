#include "World/Campfire.h"
#include "Inventory/FrontiersItemActor.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/GrabbableComponent.h"
#include "Survival/SurvivalComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/PointLightComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

ACampfire::ACampfire()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));

	StoneRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StoneRing"));
	SetRootComponent(StoneRing);
	if (Cyl.Succeeded()) StoneRing->SetStaticMesh(Cyl.Object);
	StoneRing->SetRelativeScale3D(FVector(1.f, 1.f, 0.15f));
	StoneRing->SetCollisionProfileName(TEXT("BlockAll"));

	FlameMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlameMesh"));
	FlameMesh->SetupAttachment(StoneRing);
	FlameMesh->SetUsingAbsoluteScale(true);
	if (Cone.Succeeded()) FlameMesh->SetStaticMesh(Cone.Object);
	FlameMesh->SetWorldScale3D(FVector(0.45f, 0.45f, 0.6f));
	FlameMesh->SetRelativeLocation(FVector(0.f, 0.f, 250.f)); // in ring-scaled space: ~37 cm up
	FlameMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FlameMesh->CastShadow = false;

	FireZone = CreateDefaultSubobject<USphereComponent>(TEXT("FireZone"));
	FireZone->SetupAttachment(StoneRing);
	FireZone->SetUsingAbsoluteScale(true);
	FireZone->SetRelativeLocation(FVector(0.f, 0.f, 200.f));
	FireZone->InitSphereRadius(35.f);
	FireZone->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	FireZone->SetCollisionObjectType(ECC_WorldDynamic);
	FireZone->SetGenerateOverlapEvents(true);

	CookZone = CreateDefaultSubobject<USphereComponent>(TEXT("CookZone"));
	CookZone->SetupAttachment(StoneRing);
	CookZone->SetUsingAbsoluteScale(true);
	CookZone->SetRelativeLocation(FVector(0.f, 0.f, 500.f)); // ~75 cm up: held over the flames
	CookZone->InitSphereRadius(40.f);
	CookZone->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	CookZone->SetGenerateOverlapEvents(true);

	Light = CreateDefaultSubobject<UPointLightComponent>(TEXT("Light"));
	Light->SetupAttachment(StoneRing);
	Light->SetRelativeLocation(FVector(0.f, 0.f, 400.f));
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetCastShadows(false);
	Light->SetAttenuationRadius(900.f);
	Light->SetLightColor(FLinearColor(1.f, 0.55f, 0.25f));
	Light->SetIntensity(LightIntensity);

	FireFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("FireFX"));
	FireFX->SetupAttachment(StoneRing);
	FireFX->SetUsingAbsoluteScale(true);
	FireFX->SetRelativeLocation(FVector(0.f, 0.f, 150.f));
	FireFX->bAutoActivate = true;
}

void ACampfire::BeginPlay()
{
	Super::BeginPlay();
	SetLit(bLit);
	GetWorldTimerManager().SetTimer(HeatTimer, this, &ACampfire::HeatTick, 1.f, true);
}

void ACampfire::SetLit(bool bNewLit)
{
	bLit = bNewLit && FuelSeconds > 0.f;
	// The cone was a greybox flame (a grey cone on a disc at the camp, 2026-11-30): never shown. The fire reads from
	// its light (and FireFX once a Niagara fire is assigned).
	FlameMesh->SetVisibility(false);
	Light->SetVisibility(bLit);
	if (bLit) FireFX->Activate(); else FireFX->Deactivate();

	// The Fire tag is what match cords and other ignition checks look for.
	if (bLit) Tags.AddUnique(FrontiersTags::Fire); else Tags.Remove(FrontiersTags::Fire);

	if (bLit && !GetWorldTimerManager().IsTimerActive(FlickerTimer))
	{
		GetWorldTimerManager().SetTimer(FlickerTimer, this, &ACampfire::Flicker, 0.12f, true);
	}
	else if (!bLit)
	{
		GetWorldTimerManager().ClearTimer(FlickerTimer);
	}
}

bool ACampfire::AddFuel(float Seconds)
{
	if (Seconds <= 0.f || FuelSeconds >= MaxFuelSeconds) return false;
	FuelSeconds = FMath::Min(MaxFuelSeconds, FuelSeconds + Seconds);
	if (!bLit && EmberSeconds > 0.f) SetLit(true);
	return true;
}

bool ACampfire::AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand)
{
	AFrontiersItemActor* Item = Cast<AFrontiersItemActor>(Released);
	if (!Item) return false;
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, Item->ItemId);
	if (!Info || Info->FuelSeconds <= 0.f) return false;
	if (!AddFuel(Info->FuelSeconds * Item->Count)) return false;
	UGrabbableComponent::ReleaseAll(Item);
	Item->Destroy();
	return true;
}

void ACampfire::HeatTick()
{
	if (!bLit)
	{
		EmberSeconds = FMath::Max(0.f, EmberSeconds - 1.f);
		return;
	}

	FuelSeconds -= 1.f;
	if (FuelSeconds <= 0.f)
	{
		FuelSeconds = 0.f;
		EmberSeconds = 300.f;
		SetLit(false);
		return;
	}

	// Cook whatever is held over the flames.
	TArray<AActor*> Over;
	CookZone->GetOverlappingActors(Over, AFrontiersItemActor::StaticClass());
	for (AActor* A : Over)
	{
		Cast<AFrontiersItemActor>(A)->AddCookHeat(1.f);
	}

	// Warm nearby players. One pawn in the slice; cheap distance test.
	if (APawn* P = UGameplayStatics::GetPlayerPawn(this, 0))
	{
		if (FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) < FMath::Square(WarmthRadius))
		{
			if (USurvivalComponent* S = P->FindComponentByClass<USurvivalComponent>())
			{
				S->AddHeatSource(100.f);
			}
		}
	}
}

void ACampfire::Flicker()
{
	const float Fuel = FMath::Clamp(FuelSeconds / 300.f, 0.3f, 1.f);
	Light->SetIntensity(LightIntensity * Fuel * FMath::FRandRange(0.8f, 1.1f));
}
