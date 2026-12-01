#include "World/HarvestableResource.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

AHarvestableResource::AHarvestableResource()
{
	PrimaryActorTick.bCanEverTick = false;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));

	// Default: a young pine, 35 cm trunk, ~9 m tall. Choppable into logs.
	Base = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Base"));
	Base->SetupAttachment(GetRootComponent());
	if (Cyl.Succeeded()) Base->SetStaticMesh(Cyl.Object);
	Base->SetRelativeLocation(FVector(0.f, 0.f, 300.f));
	Base->SetRelativeScale3D(FVector(0.35f, 0.35f, 6.f));
	Base->SetCollisionProfileName(TEXT("BlockAll"));

	Yieldable = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Yieldable"));
	Yieldable->SetupAttachment(GetRootComponent());
	if (Cone.Succeeded()) Yieldable->SetStaticMesh(Cone.Object);
	Yieldable->SetRelativeLocation(FVector(0.f, 0.f, 650.f));
	Yieldable->SetRelativeScale3D(FVector(4.f, 4.f, 6.f));
	Yieldable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void AHarvestableResource::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyArt();
	RefreshVisuals();
}

void AHarvestableResource::ApplyArt()
{
	if (!HasArt()) return;
	static UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	// Yieldable = the living plant with its own collision; Base = the stump (Chop) or nothing (Pick).
	Yieldable->SetStaticMesh(StandingMesh);
	Yieldable->SetRelativeLocation(FVector::ZeroVector);
	Yieldable->SetRelativeRotation(FRotator::ZeroRotator);
	Yieldable->SetRelativeScale3D(FVector(MeshScale));
	if (Method == EHarvestMethod::Chop)
	{
		Yieldable->SetCollisionProfileName(TEXT("BlockAll"));
		if (StumpMesh)
		{
			Base->SetStaticMesh(StumpMesh);
			Base->SetRelativeLocation(FVector::ZeroVector);
			Base->SetRelativeScale3D(FVector(MeshScale));
		}
		else
		{
			Base->SetStaticMesh(Cylinder);
			const float D = StumpRadius * 2.f / 100.f;
			Base->SetRelativeLocation(FVector(0.f, 0.f, 22.f));
			Base->SetRelativeScale3D(FVector(D, D, 0.45f));
		}
		if (StumpMaterial) Base->SetMaterial(0, StumpMaterial);
		Base->SetCollisionProfileName(TEXT("BlockAll"));
	}
	else
	{
		// Pick: the bush mesh is the reachable volume; overlap so a hand can go in (grab query sees WorldDynamic).
		Yieldable->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
		Yieldable->SetCollisionObjectType(ECC_WorldDynamic);
		Base->SetStaticMesh(nullptr);
		Base->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void AHarvestableResource::BeginPlay()
{
	Super::BeginPlay();
	ApplyArt();
	HarvestsLeft = FMath::Clamp(HarvestsLeft, 0, MaxHarvests);
	RefreshVisuals();
	if (IsDepleted() && RegrowSeconds > 0.f)
	{
		GetWorldTimerManager().SetTimer(RegrowTimer, this, &AHarvestableResource::Regrow, FMath::Max(1.f, RegrowSecondsLeft > 0.f ? RegrowSecondsLeft : RegrowSeconds), false);
	}
}

void AHarvestableResource::RefreshVisuals()
{
	if (HasArt())
	{
		const bool bStanding = !IsDepleted();
		Yieldable->SetRelativeRotation(FRotator::ZeroRotator);
		if (Method == EHarvestMethod::Chop)
		{
			Yieldable->SetVisibility(bStanding);
			Yieldable->SetCollisionEnabled(bStanding ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
			Base->SetVisibility(true); // stump sits inside the trunk while standing
		}
		else
		{
			// A picked-clean bush stays; only its berries are gone (no separate berry mesh yet).
			Yieldable->SetVisibility(true);
		}
		return;
	}
	Yieldable->SetVisibility(!IsDepleted());
	if (Method == EHarvestMethod::Chop)
	{
		// Felled: leave a stump.
		const FVector S = Base->GetRelativeScale3D();
		Base->SetRelativeScale3D(FVector(S.X, S.Y, IsDepleted() ? 0.4f : 6.f));
		Base->SetRelativeLocation(FVector(0.f, 0.f, IsDepleted() ? 20.f : 300.f));
	}
}

AActor* AHarvestableResource::SpawnYield(const FTransform& Xf)
{
	UFrontiersItemRegistry* Reg = UFrontiersItemRegistry::Get(this);
	return Reg ? Reg->SpawnItemActor(YieldItem, YieldPerHarvest, Xf) : nullptr;
}

float AHarvestableResource::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (Method != EHarvestMethod::Chop || IsDepleted()) return 0.f;
	if (!DamageCauser || !DamageCauser->ActorHasTag(FrontiersTags::Axe)) return 0.f; // musket balls don't fell trees

	ChopAccumulated += DamageAmount;
	while (ChopAccumulated >= DamagePerHarvest && !IsDepleted())
	{
		ChopAccumulated -= DamagePerHarvest;
		--HarvestsLeft;
		const FVector Side = FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), 0.f).GetSafeNormal() * 80.f;
		if (AActor* Log = SpawnYield(FTransform(FRotator(90.f, FMath::FRandRange(0.f, 360.f), 0.f), GetActorLocation() + Side + FVector(0, 0, 40))))
		{
			if (UPrimitiveComponent* P = Cast<UPrimitiveComponent>(Log->GetRootComponent()))
			{
				P->AddImpulse(Side * 2.f, NAME_None, true);
			}
		}
	}
	if (IsDepleted()) Deplete();
	return DamageAmount;
}

AActor* AHarvestableResource::ProvideGrabbable(UFrontiersHandComponent* Hand)
{
	if (Method != EHarvestMethod::Pick || IsDepleted() || !Hand) return nullptr;
	--HarvestsLeft;
	AActor* Yield = SpawnYield(Hand->GetComponentTransform());
	if (IsDepleted()) Deplete();
	return Yield;
}

void AHarvestableResource::Deplete()
{
	if (HasArt() && Method == EHarvestMethod::Chop && FellSeconds > 0.f)
	{
		StartFell();
	}
	else
	{
		RefreshVisuals();
	}
	if (RegrowSeconds > 0.f)
	{
		RegrowSecondsLeft = RegrowSeconds;
		GetWorldTimerManager().SetTimer(RegrowTimer, this, &AHarvestableResource::Regrow, RegrowSeconds, false);
	}
}

void AHarvestableResource::StartFell()
{
	// Topple away from a random side; collision off at once so the falling trunk can't trap the player.
	FellAxis = FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), 0.f).GetSafeNormal();
	if (FellAxis.IsNearlyZero()) FellAxis = FVector::RightVector;
	FellElapsed = 0.f;
	Yieldable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetWorldTimerManager().SetTimer(FellTimer, this, &AHarvestableResource::StepFell, 1.f / 30.f, true);
}

void AHarvestableResource::StepFell()
{
	FellElapsed += 1.f / 30.f;
	const float T = FMath::Clamp(FellElapsed / FellSeconds, 0.f, 1.f);
	const float Angle = 88.f * T * T; // accelerates like a real fall
	Yieldable->SetRelativeRotation(FQuat(FellAxis, FMath::DegreesToRadians(Angle)).Rotator());
	if (T >= 1.f)
	{
		GetWorldTimerManager().ClearTimer(FellTimer);
		RefreshVisuals();
	}
}

void AHarvestableResource::Regrow()
{
	HarvestsLeft = MaxHarvests;
	RegrowSecondsLeft = 0.f;
	ChopAccumulated = 0.f;
	RefreshVisuals();
}

void AHarvestableResource::PreSaveSnapshot()
{
	RegrowSecondsLeft = GetWorldTimerManager().IsTimerActive(RegrowTimer) ? GetWorldTimerManager().GetTimerRemaining(RegrowTimer) : 0.f;
}

void AHarvestableResource::PostRestoreFromSave()
{
	GetWorldTimerManager().ClearTimer(RegrowTimer);
	RefreshVisuals();
	if (IsDepleted() && RegrowSeconds > 0.f)
	{
		GetWorldTimerManager().SetTimer(RegrowTimer, this, &AHarvestableResource::Regrow, FMath::Max(1.f, RegrowSecondsLeft), false);
	}
}

ABerryBush::ABerryBush()
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sph(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	Method = EHarvestMethod::Pick;
	YieldItem = TEXT("berries");
	YieldPerHarvest = 1;
	MaxHarvests = 6;
	HarvestsLeft = 6;
	RegrowSeconds = 600.f;
	if (Sph.Succeeded())
	{
		Base->SetStaticMesh(Sph.Object);
		Yieldable->SetStaticMesh(Sph.Object);
	}
	Base->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
	Base->SetRelativeScale3D(FVector(1.2f, 1.2f, 0.9f));
	// Overlap-only so a hand can reach into the bush; the hand's grab query sees WorldDynamic.
	Base->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	Base->SetCollisionObjectType(ECC_WorldDynamic);
	Yieldable->SetRelativeLocation(FVector(30.f, 0.f, 70.f));
	Yieldable->SetRelativeScale3D(FVector(0.4f, 0.4f, 0.3f));
}
