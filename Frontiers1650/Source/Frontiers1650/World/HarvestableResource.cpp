#include "World/HarvestableResource.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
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

void AHarvestableResource::BeginPlay()
{
	Super::BeginPlay();
	HarvestsLeft = FMath::Clamp(HarvestsLeft, 0, MaxHarvests);
	RefreshVisuals();
	if (IsDepleted() && RegrowSeconds > 0.f)
	{
		GetWorldTimerManager().SetTimer(RegrowTimer, this, &AHarvestableResource::Regrow, FMath::Max(1.f, RegrowSecondsLeft > 0.f ? RegrowSecondsLeft : RegrowSeconds), false);
	}
}

void AHarvestableResource::RefreshVisuals()
{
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
	RefreshVisuals();
	if (RegrowSeconds > 0.f)
	{
		RegrowSecondsLeft = RegrowSeconds;
		GetWorldTimerManager().SetTimer(RegrowTimer, this, &AHarvestableResource::Regrow, RegrowSeconds, false);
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
