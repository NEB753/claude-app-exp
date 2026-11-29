#include "Interaction/FrontiersHingedDoor.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

AFrontiersHingedDoor::AFrontiersHingedDoor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;   // ticks only while held or swinging

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(Root);
	Hinge->SetMobility(EComponentMobility::Movable);

	LeafMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LeafMesh"));
	LeafMesh->SetupAttachment(Hinge);
	LeafMesh->SetMobility(EComponentMobility::Movable);
	LeafMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	LeafMesh->SetCanEverAffectNavigation(false);

	// Placeholder leaf until a Blueprint child sets the real door mesh: 95 x 5 x 190 cm, hinge edge at the origin.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (Cube.Succeeded())
	{
		LeafMesh->SetStaticMesh(Cube.Object);
		LeafMesh->SetRelativeScale3D(FVector(0.95f, 0.05f, 1.9f));
		LeafMesh->SetRelativeLocation(FVector(47.5f, 0.f, 95.f));
	}

	PullRing = CreateDefaultSubobject<UGrabbableComponent>(TEXT("PullRing"));
	PullRing->SetupAttachment(Hinge);
	PullRing->SetRelativeLocation(FVector(82.f, 7.f, 100.f));
	PullRing->Behavior = EFrontiersGrabBehavior::Constrained;
	PullRing->HandPose = EFrontiersHandPose::Fist;
	PullRing->GrabRadius = 18.f;

	Latch = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Latch"));
	Latch->SetupAttachment(Hinge);
	Latch->SetRelativeLocation(FVector(82.f, -7.f, 100.f));
	Latch->Behavior = EFrontiersGrabBehavior::Constrained;
	Latch->HandPose = EFrontiersHandPose::Fist;
	Latch->GrabRadius = 18.f;
}

void AFrontiersHingedDoor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Angle = FMath::Clamp(Angle, 0.f, MaxAngle);
	Apply();
}

void AFrontiersHingedDoor::BeginPlay()
{
	Super::BeginPlay();
	Angle = FMath::Clamp(Angle, 0.f, MaxAngle);
	bLatched = Angle < 0.5f;
	LastDetentAngle = Angle;
	Apply();
}

void AFrontiersHingedDoor::PostRestoreFromSave()
{
	Omega = 0.f;
	Angle = FMath::Clamp(Angle, 0.f, MaxAngle);
	bLatched = Angle < 0.5f;
	Apply();
}

void AFrontiersHingedDoor::Apply()
{
	if (Hinge)
	{
		Hinge->SetRelativeRotation(FRotator(0.f, OpenSign * Angle, 0.f));
	}
}

void AFrontiersHingedDoor::Wake()
{
	SetActorTickEnabled(true);
}

void AFrontiersHingedDoor::SetAngleImmediate(float NewAngle)
{
	Angle = FMath::Clamp(NewAngle, 0.f, MaxAngle);
	Omega = 0.f;
	bLatched = Angle < 0.5f;
	Apply();
}

bool AFrontiersHingedDoor::HandAngle(const FVector& HandWorldLocation, float& OutDeg, float& OutRadius) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(HandWorldLocation);
	OutRadius = FVector2D(Local.X, Local.Y).Size();
	if (OutRadius < 12.f)
	{
		return false;   // too close to the hinge line: the angle is meaningless
	}
	OutDeg = OpenSign * FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X));
	return true;
}

void AFrontiersHingedDoor::AddAngularImpulse(float DegPerSec)
{
	if (bLocked && bLatched)
	{
		return;
	}
	Omega = FMath::Clamp(Omega + DegPerSec, -MaxAngularSpeed, MaxAngularSpeed);
	if (bLatched && Omega > 0.f)
	{
		bLatched = false;
		OnUnlatched.Broadcast(Omega);
	}
	Wake();
}

void AFrontiersHingedDoor::PushAtLocation(const FVector& WorldLocation, const FVector& WorldVelocity)
{
	const FTransform& T = GetActorTransform();
	const FVector P = T.InverseTransformPosition(WorldLocation);
	const FVector V = T.InverseTransformVector(WorldVelocity);
	const float R2 = P.X * P.X + P.Y * P.Y;
	if (R2 < 100.f)
	{
		return;
	}
	// d(atan2(y, x))/dt = (x vy - y vx) / r^2 : no handedness assumptions needed
	const float YawRate = FMath::RadiansToDegrees((P.X * V.Y - P.Y * V.X) / R2);
	AddAngularImpulse(OpenSign * YawRate * 0.6f);
}

void AFrontiersHingedDoor::BeginConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation)
{
	GrabHand = Hand;
	float Deg = 0.f, R = 60.f;
	HandAngle(HandWorldLocation, Deg, R);
	GrabStartHandDeg = Deg;
	GrabStartAngle = Angle;
	TargetAngle = Angle;
	GrabRadius = R;
	GrabLocalOffset = LeafMesh->GetComponentTransform().InverseTransformPosition(HandWorldLocation);
	LastDetentAngle = Angle;
	if (bLocked)
	{
		if (Hand) Hand->PlayHaptic(0.35f, 0.06f);   // rattle against the bar
		return;
	}
	if (bLatched)
	{
		bLatched = false;
		OnUnlatched.Broadcast(0.f);
		if (Hand) Hand->PlayHaptic(0.25f, 0.03f);  // latch lifts
	}
	Wake();
}

void AFrontiersHingedDoor::UpdateConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation)
{
	if (bLocked || Hand != GrabHand)
	{
		return;
	}
	float Deg = 0.f, R = 0.f;
	if (HandAngle(HandWorldLocation, Deg, R))
	{
		const float Delta = FRotator::NormalizeAxis(Deg - GrabStartHandDeg);
		TargetAngle = FMath::Clamp(GrabStartAngle + Delta, -3.f, MaxAngle + 3.f);
	}
	Wake();
}

void AFrontiersHingedDoor::EndConstrainedGrab(UFrontiersHandComponent* Hand)
{
	if (Hand != GrabHand)
	{
		return;
	}
	if (Hand && !bLocked)
	{
		// Keep the hand's swing: angular rate of the hand about the hinge.
		const FTransform& T = GetActorTransform();
		const FVector P = T.InverseTransformPosition(Hand->GetComponentLocation());
		const FVector V = T.InverseTransformVector(Hand->GetHandVelocity());
		const float R2 = FMath::Max(P.X * P.X + P.Y * P.Y, 400.f);
		const float Thrown = OpenSign * FMath::RadiansToDegrees((P.X * V.Y - P.Y * V.X) / R2) * ReleaseSpeedScale;
		Omega = FMath::Clamp(FMath::Lerp(Omega, Thrown, 0.7f), -MaxAngularSpeed, MaxAngularSpeed);
	}
	GrabHand = nullptr;
	// Other hand still on the other handle: it takes over from where the leaf is now.
	for (UGrabbableComponent* G : { PullRing.Get(), Latch.Get() })
	{
		UFrontiersHandComponent* Other = G ? G->GetHoldingHand() : nullptr;
		if (Other && Other != Hand)
		{
			BeginConstrainedGrab(Other, Other->GetComponentLocation());
			break;
		}
	}
	Wake();
}

void AFrontiersHingedDoor::HitStop(bool bClosedEnd)
{
	const float Speed = FMath::Abs(Omega);
	if (bClosedEnd && !GrabHand && Omega <= 0.f && Speed <= LatchCatchSpeed)
	{
		Angle = 0.f;
		Omega = 0.f;
		if (!bLatched)
		{
			bLatched = true;
			OnLatched.Broadcast(Speed);
		}
		return;
	}
	if (Speed > 25.f)
	{
		OnBump.Broadcast(Speed);
		if (GrabHand) GrabHand->PlayHaptic(FMath::Clamp(Speed / 400.f, 0.15f, 0.8f), 0.05f);
	}
	Omega = -Omega * Restitution;
}

void AFrontiersHingedDoor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// Sub-step so a fast slam can't tunnel through the stops or go unstable on a hitch.
	const int32 Steps = FMath::Clamp(FMath::CeilToInt(DeltaSeconds / (1.f / 120.f)), 1, 4);
	const float Dt = DeltaSeconds / Steps;

	for (int32 S = 0; S < Steps; ++S)
	{
		if (GrabHand && !bLocked)
		{
			// Critically damped spring toward the hand: smooth, weighty, never jittery.
			const float K = FollowStiffness;
			const float C = 2.f * FMath::Sqrt(K) * FollowDamping;
			Omega += (K * (TargetAngle - Angle) - C * Omega) * Dt;
		}
		else
		{
			Omega *= FMath::Exp(-HingeFriction * Dt);
			const float Drop = StaticFriction * Dt;
			Omega = FMath::Abs(Omega) <= Drop ? 0.f : Omega - FMath::Sign(Omega) * Drop;
			// The latch's spring tongue draws a slow, nearly closed leaf home.
			if (!bLatched && Angle < LatchSnapAngle && Omega < 15.f)
			{
				Omega = FMath::Min(Omega, -45.f);
			}
		}
		Omega = FMath::Clamp(Omega, -MaxAngularSpeed, MaxAngularSpeed);
		Angle += Omega * Dt;

		if (Angle <= 0.f)
		{
			Angle = 0.f;
			if (Omega < 0.f) HitStop(true);
		}
		else if (Angle >= MaxAngle)
		{
			Angle = MaxAngle;
			if (Omega > 0.f) HitStop(false);
		}
	}

	if (GrabHand && HapticDetent > 0.f && FMath::Abs(Angle - LastDetentAngle) >= HapticDetent)
	{
		LastDetentAngle = Angle;
		GrabHand->PlayHaptic(0.1f, 0.012f);
	}

	SwingEventTimer += DeltaSeconds;
	if (SwingEventTimer >= 0.1f)
	{
		SwingEventTimer = 0.f;
		OnSwing.Broadcast(FMath::Abs(Omega));
	}

	Apply();

	if (GrabHand)
	{
		// Hand dragged far from where it holds the leaf (blocked door, player walked off): let go.
		const FVector GripWorld = LeafMesh->GetComponentTransform().TransformPosition(GrabLocalOffset);
		if (FVector::Dist(GripWorld, GrabHand->GetComponentLocation()) > BreakDistance)
		{
			GrabHand->PlayHaptic(0.3f, 0.04f);
			UGrabbableComponent::ReleaseAll(this);   // calls EndConstrainedGrab
		}
	}
	else if (Omega == 0.f)
	{
		OnSwing.Broadcast(0.f);
		SetActorTickEnabled(false);
	}
}
