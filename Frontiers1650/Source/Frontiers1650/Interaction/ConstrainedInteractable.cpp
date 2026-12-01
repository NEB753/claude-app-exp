#include "Interaction/ConstrainedInteractable.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

AConstrainedInteractable::AConstrainedInteractable()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Pivot = CreateDefaultSubobject<USceneComponent>(TEXT("Pivot"));
	Pivot->SetupAttachment(Root);
	Pivot->SetMobility(EComponentMobility::Movable);

	MovingPart = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MovingPart"));
	MovingPart->SetupAttachment(Pivot);
	MovingPart->SetMobility(EComponentMobility::Movable);
	MovingPart->SetCollisionProfileName(TEXT("BlockAllDynamic"));

	// Placeholder: a plank door 90 x 4 x 190 cm hinged on its left edge.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (Cube.Succeeded())
	{
		MovingPart->SetStaticMesh(Cube.Object);
		MovingPart->SetRelativeScale3D(FVector(0.9f, 0.04f, 1.9f));
		MovingPart->SetRelativeLocation(FVector(45.f, 0.f, 95.f));
	}

	Handle = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Handle"));
	Handle->SetupAttachment(Pivot);
	Handle->SetRelativeLocation(FVector(80.f, 4.f, 100.f));
	Handle->Behavior = EFrontiersGrabBehavior::Constrained;
	Handle->HandPose = EFrontiersHandPose::Fist;
	Handle->GrabRadius = 18.f;

	MinValue = 0.f;
	MaxValue = 100.f;
}

void AConstrainedInteractable::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyValue();
}

void AConstrainedInteractable::BeginPlay()
{
	Super::BeginPlay();
	LastDetentValue = CurrentValue;
	bLeverAtMax = CurrentValue >= (MinValue + MaxValue) * 0.5f;
	ApplyValue();
}

void AConstrainedInteractable::SetValue(float NewValue)
{
	CurrentValue = FMath::Clamp(NewValue, FMath::Min(MinValue, MaxValue), FMath::Max(MinValue, MaxValue));
	ApplyValue();
}

void AConstrainedInteractable::ApplyValue()
{
	if (!Pivot) return;
	if (Kind == EConstraintKind::Slide)
	{
		Pivot->SetRelativeLocationAndRotation(FVector(CurrentValue, 0.f, 0.f), FRotator::ZeroRotator);
	}
	else
	{
		Pivot->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, CurrentValue, 0.f));
	}
}

float AConstrainedInteractable::MeasureHand(const FVector& HandWorldLocation) const
{
	const FVector Local = GetRootComponent()->GetComponentTransform().InverseTransformPosition(HandWorldLocation);
	if (Kind == EConstraintKind::Slide)
	{
		return Local.X;
	}
	return FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X));
}

void AConstrainedInteractable::BeginConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation)
{
	GrabStartMeasure = MeasureHand(HandWorldLocation);
	GrabStartValue = CurrentValue;
}

void AConstrainedInteractable::UpdateConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation)
{
	float Delta = MeasureHand(HandWorldLocation) - GrabStartMeasure;
	if (Kind != EConstraintKind::Slide)
	{
		Delta = FRotator::NormalizeAxis(Delta);
	}
	SetValue(GrabStartValue + Delta);

	if (HapticDetent > 0.f && FMath::Abs(CurrentValue - LastDetentValue) >= HapticDetent)
	{
		LastDetentValue = CurrentValue;
		if (Hand) Hand->PlayHaptic(0.12f, 0.015f);
	}
}

void AConstrainedInteractable::EndConstrainedGrab(UFrontiersHandComponent* Hand)
{
	if (Kind == EConstraintKind::Lever)
	{
		const bool bAtMax = CurrentValue >= (MinValue + MaxValue) * 0.5f;
		SetValue(bAtMax ? MaxValue : MinValue);
		if (bAtMax != bLeverAtMax)
		{
			bLeverAtMax = bAtMax;
			OnToggled.Broadcast(bAtMax);
		}
		if (Hand) Hand->PlayHaptic(0.4f, 0.04f);
	}
}
