#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersHingedDoor.generated.h"

class UStaticMeshComponent;
class UGrabbableComponent;
class UFrontiersHandComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FFrontiersDoorEvent, float, Speed);

/**
 * A door, gate leaf, shutter or chest lid that swings on a hinge with momentum.
 *
 * Grab the pull ring (outside) or the latch (inside) and the leaf follows the hand through a critically damped spring,
 * so it feels weighty instead of glued to the hand. Let go mid-swing and it keeps the hand's angular speed, slows with
 * hinge friction, bounces softly off the stops, and catches on the latch if it swings shut slowly enough
 * (a fast slam bounces). A stuck leaf (hand pulled > BreakDistance away) releases the hand.
 * No physics engine: one cheap kinematic update per frame, and only while the leaf is held or moving.
 *
 * Angle is in degrees from closed. OpenSign picks the swing direction (+1: leaf's +X turns toward +Y).
 * Persisted by the save system (Angle, bLocked).
 *
 * Setup (Blueprint child): set LeafMesh's mesh (e.g. SM_Bld_SmallHouse_Door, hinge edge at the mesh origin), put the
 * actor at the house's DoorHinge socket, move PullRing / Latch to the handle positions.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersHingedDoor : public AActor, public IFrontiersConstrainedGrab, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersHingedDoor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
	TObjectPtr<USceneComponent> Hinge;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
	TObjectPtr<UStaticMeshComponent> LeafMesh;

	/** Handle on the outside face. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
	TObjectPtr<UGrabbableComponent> PullRing;

	/** Handle on the inside face. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
	TObjectPtr<UGrabbableComponent> Latch;

	/** Fully open angle (degrees). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door", meta = (ClampMin = "10", ClampMax = "180"))
	float MaxAngle = 105.f;

	/** +1 or -1: which way the leaf swings open (flip for doors that open outward / left-hand doors). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door")
	float OpenSign = -1.f;

	/** How hard the leaf follows the hand (1/s^2). Lower = heavier door. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "1"))
	float FollowStiffness = 140.f;

	/** 1 = critically damped follow. Below 1 overshoots a little (lighter, springier feel). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0.1", ClampMax = "2"))
	float FollowDamping = 0.9f;

	/** Free-swing slow-down (1/s). Higher = stiffer, dragging hinge. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0"))
	float HingeFriction = 1.6f;

	/** Constant friction torque (deg/s^2) so a slow leaf actually comes to rest instead of creeping. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0"))
	float StaticFriction = 25.f;

	/** Fraction of speed kept when the leaf hits a stop (frame or full-open). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0", ClampMax = "1"))
	float Restitution = 0.25f;

	/** Throw speed multiplier on release (hand tangential speed -> leaf). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0"))
	float ReleaseSpeedScale = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "0"))
	float MaxAngularSpeed = 540.f;

	/** Closing slower than this (deg/s) catches on the latch; faster bounces off the frame. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Latch", meta = (ClampMin = "0"))
	float LatchCatchSpeed = 220.f;

	/** Within this angle of closed with a slow leaf, the latch pulls it shut. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Latch", meta = (ClampMin = "0"))
	float LatchSnapAngle = 4.f;

	/** Pull the hand this far (cm) from the handle and the grip slips (door blocked, or walked away). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel", meta = (ClampMin = "5"))
	float BreakDistance = 45.f;

	/** Haptic tick every N degrees of travel while held (creaky hinge). 0 disables. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door|Feel")
	float HapticDetent = 8.f;

	/** Barred from inside: handles do nothing until unlocked. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Door|Latch")
	bool bLocked = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Door")
	float Angle = 0.f;

	/** Fired when the latch catches (Speed = closing speed, deg/s). Play the latch clack here. */
	UPROPERTY(BlueprintAssignable, Category = "Door")
	FFrontiersDoorEvent OnLatched;

	/** Fired when the leaf leaves the latch. */
	UPROPERTY(BlueprintAssignable, Category = "Door")
	FFrontiersDoorEvent OnUnlatched;

	/** Fired when the leaf hits the frame or the open stop hard (Speed in deg/s). Play a thud scaled by speed. */
	UPROPERTY(BlueprintAssignable, Category = "Door")
	FFrontiersDoorEvent OnBump;

	/** Hinge creak while moving: called ~10x/s with the current speed (deg/s). Drive a looping creak's volume. */
	UPROPERTY(BlueprintAssignable, Category = "Door")
	FFrontiersDoorEvent OnSwing;

	/** Push the leaf (e.g. a shoulder, a kick, a gust). Positive opens. */
	UFUNCTION(BlueprintCallable, Category = "Door")
	void AddAngularImpulse(float DegPerSec);

	/** Push at a world point with a world-space velocity (cm/s): converts to angular speed about the hinge. */
	UFUNCTION(BlueprintCallable, Category = "Door")
	void PushAtLocation(const FVector& WorldLocation, const FVector& WorldVelocity);

	UFUNCTION(BlueprintCallable, Category = "Door")
	void SetAngleImmediate(float NewAngle);

	UFUNCTION(BlueprintPure, Category = "Door")
	bool IsLatched() const { return bLatched; }

	UFUNCTION(BlueprintPure, Category = "Door")
	float GetAngularSpeed() const { return Omega; }

	// IFrontiersConstrainedGrab
	virtual void BeginConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) override;
	virtual void UpdateConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) override;
	virtual void EndConstrainedGrab(UFrontiersHandComponent* Hand) override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

private:
	/** Hand angle about the hinge axis in the actor's frame, degrees, or false if the hand is too close to the axis. */
	bool HandAngle(const FVector& HandWorldLocation, float& OutDeg, float& OutRadius) const;
	void Apply();
	void Wake();
	void HitStop(bool bClosedEnd);

	UPROPERTY(Transient)
	TObjectPtr<UFrontiersHandComponent> GrabHand;

	float Omega = 0.f;            // deg/s, in "open" space (positive opens)
	float TargetAngle = 0.f;
	float GrabStartHandDeg = 0.f;
	float GrabStartAngle = 0.f;
	float GrabRadius = 60.f;
	FVector GrabLocalOffset = FVector::ZeroVector;   // hand point in the leaf's frame at grab time
	float LastDetentAngle = 0.f;
	float SwingEventTimer = 0.f;
	bool bLatched = true;
};
