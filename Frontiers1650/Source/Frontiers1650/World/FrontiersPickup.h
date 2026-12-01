#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersPickup.generated.h"

class UStaticMeshComponent;
class UStaticMesh;
class UGrabbableComponent;

/**
 * A loose thing lying on the ground (a fallen branch, a bundle of twigs) that the hand can pick up, carry and throw.
 * Usually not placed by hand: AFrontiersInstanceField turns an instance of a pickup set into one of these when a hand
 * comes near it (see FFrontiersInstanceSet::bPickup), so ~13k branches and twigs cost nothing until touched.
 *
 * Physics: kinematic until the ground under it answers a trace (terrain tile collision is built asynchronously after
 * load, so a body simulating from frame 0 fell through it), then simulated and put to sleep where it lay, so it does not
 * hop or settle until moved. Continuous collision and a low depenetration speed stop pieces that start touching (a
 * woodpile, a sunk deadfall instance) from kicking each other through the ground; a once-a-second guard puts back any
 * piece that still ends up below the ground where it last rested.
 * Needs simple collision on the mesh (import_pickups.py adds convex hulls to the deadfall meshes); without it the hand
 * cannot find it and it is left kinematic.
 * The grip is Free and magnetic: the hand takes it where it touches, and pulls it in from MagnetRadius away.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersPickup : public AActor, public IFrontiersInteractable, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersPickup();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Pickup")
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Pickup")
	TObjectPtr<UGrabbableComponent> Grip;

	/** The art. Saved, so a respawned pickup gets its mesh back. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Pickup")
	TObjectPtr<UStaticMesh> PickupMesh;

	/** Mass (kg). 0 = from the collision volume (wood is light, so a 1.5 m branch comes out ~2 kg). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pickup", meta = (ClampMin = "0"))
	float MassKg = 0.f;

	/** Fastest a piece is pushed out of something it starts inside (cm/s). Engine default is ~unlimited; low = no kicks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pickup", meta = (ClampMin = "1"))
	float MaxDepenetrationSpeed = 40.f;

	/** Called by the instance field right after spawning (before the first frame). */
	void InitFromInstance(UStaticMesh* InMesh, float InFollowSpeed);

	// IFrontiersInteractable
	virtual FString GetInteractionHint_Implementation() const override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void PostLoad() override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void ApplyMesh();
	/** 4 Hz until armed (physics on once the ground is there), then 1 Hz: remember where it rests, rescue it if it fell through. */
	void GuardTick();
	bool TraceGround(const FVector& From, float Down, FHitResult& Hit) const;

	FTimerHandle GuardTimer;
	FVector RestLocation = FVector::ZeroVector;
	FQuat RestRotation = FQuat::Identity;
	bool bArmed = false;
	int32 ArmTries = 0;
};
