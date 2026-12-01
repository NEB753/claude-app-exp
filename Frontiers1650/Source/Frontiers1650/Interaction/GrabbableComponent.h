#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "Core/FrontiersTypes.h"
#include "GrabbableComponent.generated.h"

class UFrontiersHandComponent;
class UHapticFeedbackEffect_Base;

/**
 * A grip point. Put one or more on any actor to make it grabbable.
 * The component's transform is where the palm goes (X forward along the fingers' pointing direction, Z up out of the back of the hand).
 * Has no tick and no collision of its own: hands find grip points by overlapping the owner's primitives.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UGrabbableComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UGrabbableComponent();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	EFrontiersGrabBehavior Behavior = EFrontiersGrabBehavior::DriveActor;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	EFrontiersGripMode GripMode = EFrontiersGripMode::Free;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	EFrontiersGripRole Role = EFrontiersGripRole::Primary;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	EFrontiersHandPose HandPose = EFrontiersHandPose::Fist;

	/** The palm must be within this distance (cm) of the grip point. Free grips on small items can use a large value. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab", meta = (ClampMin = "1"))
	float GrabRadius = 15.f;

	/** Higher wins when several grip points are in range. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	int32 Priority = 0;

	/**
	 * Simulated weight. 0 = rigidly follows the hand (attached, cheapest, gets late-update).
	 * Above 0 the object trails the hand: higher values feel heavier. Muskets use ~12-18.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab|Weight", meta = (ClampMin = "0"))
	float FollowSpeed = 0.f;

	/** Rotation follow speed for weighted objects. 0 = same as FollowSpeed. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab|Weight", meta = (ClampMin = "0"))
	float RotationFollowSpeed = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab|Haptics", meta = (ClampMin = "0", ClampMax = "1"))
	float GrabHapticAmplitude = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab|Haptics")
	TObjectPtr<UHapticFeedbackEffect_Base> GrabHapticEffect;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	bool bEnabled = true;

	/**
	 * Measure reach from the palm to the owner's collision surface instead of to this grip point. For long Free-grip
	 * things (branches, poles) whose grip point is in the middle but which should be taken wherever the hand touches.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	bool bSurfaceDistance = false;

	/**
	 * Magnetic: an empty hand closing within the hand's MagnetRadius (beyond GrabRadius) pulls the object in, so the
	 * player need not bend all the way to the ground. Pulled objects arrive with the touched point in the palm.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	bool bMagnetic = false;

	/**
	 * Snap grips on handles, hafts and forestocks: the hand can take the grip anywhere within this distance (cm) along
	 * the grip's X axis, keeping the authored hand angle (Pavlov / Blade & Sorcery style handle). 0 = one fixed point.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab", meta = (ClampMin = "0"))
	float SlideHalfLength = 0.f;

	/** Free grips: on grab, close the gap so the touched surface sits in the palm (nothing floats in the hand). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	bool bPalmToSurface = true;

	/** Where the palm goes for a hand at PalmWorld: the grip transform, slid along X for handle grips. */
	FTransform GetGripWorldTransformFor(const FVector& PalmWorld) const;

	/** Show the faded white hover outline (the hand's HoverOverlayMaterial) on the owner while an empty hand could take it. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grab")
	bool bHighlightOnHover = true;

	UFUNCTION(BlueprintPure, Category = "Grab")
	bool IsHeld() const { return HoldingHand != nullptr; }

	UFUNCTION(BlueprintPure, Category = "Grab")
	UFrontiersHandComponent* GetHoldingHand() const { return HoldingHand; }

	/** Transient additive offset in grip space (used for recoil kick). Decays in the holding hand. */
	FTransform AdditiveOffset = FTransform::Identity;

	/** Adds a recoil kick: backwards translation (cm) and muzzle-rise pitch (deg). */
	UFUNCTION(BlueprintCallable, Category = "Grab")
	void AddKick(float BackCm, float PitchDeg);

	// Hand bookkeeping (called by UFrontiersHandComponent only).
	void SetHoldingHand(UFrontiersHandComponent* Hand) { HoldingHand = Hand; }

	/** Returns true when any grip on this actor is held. */
	static bool IsActorHeld(const AActor* Actor);
	/** Returns the hand holding this actor's primary grip, if any. */
	static UFrontiersHandComponent* GetPrimaryHand(const AActor* Actor);
	/** Forcibly releases every hand holding this actor (e.g. before destroying it). */
	static void ReleaseAll(AActor* Actor);

private:
	UPROPERTY(Transient)
	TObjectPtr<UFrontiersHandComponent> HoldingHand;
};
