#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "Core/FrontiersTypes.h"
#include "FrontiersHandComponent.generated.h"

class UGrabbableComponent;
class UHapticFeedbackEffect_Base;
class APlayerController;
class UFrontiersHandComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FFrontiersHandGrabEvent, UFrontiersHandComponent*, Hand, AActor*, Actor);

/**
 * One per motion controller. Finds grip points, holds objects, throws them, climbs, and plays haptics.
 * Weighted and two-handed objects are driven kinematically from this component's tick (no physics simulation while held).
 * Rigid single-hand objects are simply attached, which is cheaper and benefits from controller late-update.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UFrontiersHandComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UFrontiersHandComponent();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hand")
	EFrontiersHand Hand = EFrontiersHand::Right;

	/** Radius of the palm query sphere. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hand", meta = (ClampMin = "1"))
	float GrabQueryRadius = 10.f;

	/** Multiplier applied to hand velocity when throwing. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hand")
	float ThrowVelocityScale = 1.15f;

	/** Throw speeds above this (cm/s) are clamped, to hide tracking spikes. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hand")
	float MaxThrowSpeed = 2000.f;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "Hand")
	TObjectPtr<UFrontiersHandComponent> OtherHand;

	/** Analog values fed by the pawn every frame; used for the open/fist pose when empty. */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "Hand")
	float GripAxis = 0.f;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "Hand")
	float TriggerAxis = 0.f;

	UPROPERTY(BlueprintAssignable, Category = "Hand")
	FFrontiersHandGrabEvent OnGrab;
	UPROPERTY(BlueprintAssignable, Category = "Hand")
	FFrontiersHandGrabEvent OnRelease;

	/** Try to grab the best grip point, grab source or climbable in reach. */
	UFUNCTION(BlueprintCallable, Category = "Hand")
	bool TryGrab();

	/** Release whatever is held. bThrow applies hand velocity to physics objects. */
	UFUNCTION(BlueprintCallable, Category = "Hand")
	void Release(bool bThrow = true);

	/** Put an actor straight into this hand (used by grab sources). */
	UFUNCTION(BlueprintCallable, Category = "Hand")
	bool GrabActor(AActor* Actor);

	UFUNCTION(BlueprintCallable, Category = "Hand")
	void TriggerPressed();
	UFUNCTION(BlueprintCallable, Category = "Hand")
	void TriggerReleased();
	UFUNCTION(BlueprintCallable, Category = "Hand")
	void PrimaryButtonPressed();

	UFUNCTION(BlueprintPure, Category = "Hand")
	AActor* GetHeldActor() const;

	UFUNCTION(BlueprintPure, Category = "Hand")
	UGrabbableComponent* GetHeldGrip() const { return HeldGrip; }

	UFUNCTION(BlueprintPure, Category = "Hand")
	bool IsHoldingPrimary() const;

	UFUNCTION(BlueprintPure, Category = "Hand")
	bool IsClimbing() const { return bClimbing; }

	/** World point the climbing hand is anchored to. */
	FVector GetClimbAnchor() const { return ClimbAnchor; }

	UFUNCTION(BlueprintPure, Category = "Hand")
	FVector GetHandVelocity() const { return LinearVelocity; }

	UFUNCTION(BlueprintPure, Category = "Hand")
	EFrontiersHandPose GetCurrentPose() const;

	/** Simple rumble. Uses Effect when provided, otherwise a constant buzz for Duration seconds. */
	UFUNCTION(BlueprintCallable, Category = "Hand|Haptics")
	void PlayHaptic(float Amplitude, float Duration = 0.05f, float Frequency = 1.f, UHapticFeedbackEffect_Base* Effect = nullptr);

	/** Called by the other hand when it drops the primary grip of an object this hand supports. */
	void PromoteSecondaryToPrimary();

	/** True if this hand holds the Secondary grip of Actor. */
	bool IsSupporting(const AActor* Actor) const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UGrabbableComponent* FindBestGrip(AActor*& OutSourceActor, UObject*& OutSource, bool& bOutClimbable) const;
	bool BeginHold(UGrabbableComponent* Grip);
	void BeginDriveActor(UGrabbableComponent* Grip);
	void UpdateDrivenActor(float DeltaTime);
	void UpdateVelocity(float DeltaTime);
	bool TryDepositOnRelease(AActor* Actor);
	void StartClimb(const FVector& Anchor);
	void StopHaptic();
	APlayerController* GetOwnerPC() const;

	UPROPERTY(Transient)
	TObjectPtr<UGrabbableComponent> HeldGrip;

	/** Held actor transform expressed relative to this hand. */
	FTransform ActorRelativeToHand = FTransform::Identity;
	bool bAttached = false;
	bool bRootWasSimulating = false;
	ECollisionResponse PreviousPawnResponse = ECR_Block;

	bool bClimbing = false;
	FVector ClimbAnchor = FVector::ZeroVector;

	// Velocity estimation (ring buffer of recent palm transforms)
	static constexpr int32 NumSamples = 6;
	FVector SamplePos[NumSamples];
	FQuat SampleRot[NumSamples];
	float SampleDt[NumSamples];
	int32 SampleHead = 0;
	int32 SampleCount = 0;
	FVector LinearVelocity = FVector::ZeroVector;
	FVector AngularVelocityDeg = FVector::ZeroVector;

	FTimerHandle HapticTimer;
};
