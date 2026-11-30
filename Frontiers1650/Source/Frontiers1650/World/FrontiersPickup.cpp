#include "World/FrontiersPickup.h"

#include "Frontiers1650.h"
#include "Core/FrontiersTypes.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "PhysicsEngine/BodySetup.h"

AFrontiersPickup::AFrontiersPickup()
{
	PrimaryActorTick.bCanEverTick = false;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetCastShadow(false); // matches the instances it replaces (deadfall casts no shadow on Quest)
	Mesh->bAffectDistanceFieldLighting = false;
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

void AFrontiersPickup::BeginPlay()
{
	Super::BeginPlay();
	ApplyMesh();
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
	if (!Mesh->IsSimulatingPhysics() && !UGrabbableComponent::IsActorHeld(this))
	{
		Mesh->SetSimulatePhysics(true);
		Mesh->PutAllRigidBodiesToSleep();
	}
	// Grip point at the middle of the mesh; with surface distance on, reach is measured to the collision, not here.
	Grip->SetRelativeLocation(PickupMesh->GetBounds().Origin);
}

FString AFrontiersPickup::GetInteractionHint_Implementation() const
{
	return TEXT("Grip to pick up");
}
