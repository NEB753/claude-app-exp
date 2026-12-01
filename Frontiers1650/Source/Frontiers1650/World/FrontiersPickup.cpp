#include "World/FrontiersPickup.h"

#include "Frontiers1650.h"
#include "Core/FrontiersTypes.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "PhysicsEngine/BodySetup.h"
#include "TimerManager.h"

AFrontiersPickup::AFrontiersPickup()
{
	PrimaryActorTick.bCanEverTick = false;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetCastShadow(false); // matches the instances it replaces (deadfall casts no shadow on Quest)
	Mesh->bAffectDistanceFieldLighting = false;
	// Never simulating when loaded or spawned: BeginPlay's guard turns physics on once the ground has collision.
	Mesh->BodyInstance.bSimulatePhysics = false;
	Mesh->BodyInstance.bUseCCD = true;
	Mesh->BodyInstance.SetOverrideMaxDepenetrationVelocity(true);   // 5.7: the fields are protected; use the setters
	Mesh->BodyInstance.SetMaxDepenetrationVelocity(MaxDepenetrationSpeed);
	SetRootComponent(Mesh);

	Grip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Grip"));
	Grip->SetupAttachment(Mesh);
	Grip->Behavior = EFrontiersGrabBehavior::DriveActor;
	Grip->GripMode = EFrontiersGripMode::Free;
	Grip->HandPose = EFrontiersHandPose::Fist;
	Grip->bMagnetic = true;
	Grip->bSurfaceDistance = true;
	Grip->GrabRadius = 12.f;
	Grip->GrabHapticAmplitude = 0.2f;
}

void AFrontiersPickup::InitFromInstance(UStaticMesh* InMesh, float InFollowSpeed)
{
	PickupMesh = InMesh;
	Grip->FollowSpeed = InFollowSpeed;
	Tags.AddUnique(FrontiersTags::Dynamic);
	ApplyMesh();
}

void AFrontiersPickup::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMesh();
}

void AFrontiersPickup::PostLoad()
{
	Super::PostLoad();
	// Props placed before 0.3.25 were saved simulating; a body that simulates from registration falls before the
	// terrain's collision exists. Clear it before the components register.
	if (Mesh)
	{
		Mesh->BodyInstance.bSimulatePhysics = false;
	}
}

void AFrontiersPickup::BeginPlay()
{
	Super::BeginPlay();
	ApplyMesh();
	Mesh->RecreatePhysicsState();   // pick up the CCD / depenetration settings ApplyMesh set
	if (Mesh->IsSimulatingPhysics() && !UGrabbableComponent::IsActorHeld(this))
	{
		Mesh->SetSimulatePhysics(false);
	}
	RestLocation = GetActorLocation();
	RestRotation = GetActorQuat();
	GetWorldTimerManager().SetTimer(GuardTimer, this, &AFrontiersPickup::GuardTick, 0.25f, true, 0.05f);
}

void AFrontiersPickup::EndPlay(const EEndPlayReason::Type Reason)
{
	GetWorldTimerManager().ClearTimer(GuardTimer);
	Super::EndPlay(Reason);
}

bool AFrontiersPickup::TraceGround(const FVector& From, float Down, FHitResult& Hit) const
{
	FCollisionQueryParams Q(SCENE_QUERY_STAT(PickupGround), true, this);
	return GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0.f, 0.f, Down), ECC_WorldStatic, Q);
}

void AFrontiersPickup::GuardTick()
{
	// Held, holstered or stored: the hand / holster owns its physics.
	if (!Mesh || !PickupMesh || UGrabbableComponent::IsActorHeld(this) || Mesh->GetAttachParent() || IsHidden())
	{
		return;
	}
	const FVector Loc = GetActorLocation();
	if (!bArmed)
	{
		// Wait (up to ~30 s) for something static under it: the terrain tile, a house floor.
		FHitResult Hit;
		if (!TraceGround(Loc + FVector(0.f, 0.f, 150.f), 3150.f, Hit) && ++ArmTries < 120)
		{
			return;
		}
		bArmed = true;
		RestLocation = Loc;
		RestRotation = GetActorQuat();
		const UBodySetup* Body = PickupMesh->GetBodySetup();
		if (Body && Body->AggGeom.GetElementCount() > 0)
		{
			Mesh->SetSimulatePhysics(true);
			Mesh->PutAllRigidBodiesToSleep();
		}
		GetWorldTimerManager().SetTimer(GuardTimer, this, &AFrontiersPickup::GuardTick, 1.f, true);
		return;
	}
	if (!Mesh->IsSimulatingPhysics())
	{
		// Picked up before it armed, the hand gives it back kinematic: let it fall now.
		if (PickupMesh->GetBodySetup() && PickupMesh->GetBodySetup()->AggGeom.GetElementCount() > 0)
		{
			Mesh->SetSimulatePhysics(true);
		}
		return;
	}
	if (!Mesh->IsAnyRigidBodyAwake())
	{
		RestLocation = Loc;
		RestRotation = GetActorQuat();
		return;
	}
	// Fell through? Well below where it last rested, with ground above it at its own spot (a piece thrown down a bank
	// lands on ground at its own height, so it is left alone).
	if (Loc.Z > RestLocation.Z - 250.f && Loc.Z > -100000.f)
	{
		return;
	}
	FHitResult Hit;
	const bool bGroundAbove = TraceGround(FVector(Loc.X, Loc.Y, RestLocation.Z + 150.f), RestLocation.Z + 150.f - Loc.Z, Hit)
		&& Hit.ImpactPoint.Z > Loc.Z + 50.f;
	if (bGroundAbove || Loc.Z <= -100000.f)
	{
		UE_LOG(LogFrontiers, Warning, TEXT("Pickup %s fell through the ground at %s; put back at %s"), *GetName(),
			*Loc.ToCompactString(), *RestLocation.ToCompactString());
		Mesh->SetPhysicsLinearVelocity(FVector::ZeroVector);
		Mesh->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
		SetActorLocationAndRotation(RestLocation + FVector(0.f, 0.f, 2.f), RestRotation, false, nullptr, ETeleportType::TeleportPhysics);
		Mesh->PutAllRigidBodiesToSleep();
	}
}

void AFrontiersPickup::PostRestoreFromSave()
{
	ApplyMesh();
}

void AFrontiersPickup::ApplyMesh()
{
	if (!PickupMesh)
	{
		return;
	}
	if (Mesh->GetStaticMesh() != PickupMesh)
	{
		Mesh->SetStaticMesh(PickupMesh);
		// 0.3.36 (neb got shoved by props): props light enough to carry never push the player
		if (MassKg > 0.f && MassKg < 20.f)
		{
			Mesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		}
	}
	const UBodySetup* Body = PickupMesh->GetBodySetup();
	const bool bHasSimple = Body && Body->AggGeom.GetElementCount() > 0;
	if (!bHasSimple)
	{
		UE_LOG(LogFrontiers, Warning, TEXT("Pickup %s: mesh %s has no simple collision; run import_pickups.py"), *GetName(), *PickupMesh->GetName());
		Mesh->SetSimulatePhysics(false);
		return;
	}
	if (MassKg > 0.f)
	{
		Mesh->SetMassOverrideInKg(NAME_None, MassKg, true);
	}
	Mesh->BodyInstance.bUseCCD = true;
	Mesh->BodyInstance.SetOverrideMaxDepenetrationVelocity(true);   // 5.7: the fields are protected; use the setters
	Mesh->BodyInstance.SetMaxDepenetrationVelocity(MaxDepenetrationSpeed);
	// Grip point at the middle of the mesh; with surface distance on, reach is measured to the collision, not here.
	Grip->SetRelativeLocation(PickupMesh->GetBounds().Origin);
}

FString AFrontiersPickup::GetInteractionHint_Implementation() const
{
	return TEXT("Grip to pick up");
}
