#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "ConstrainedInteractable.generated.h"

class UStaticMeshComponent;
class UGrabbableComponent;

UENUM(BlueprintType)
enum class EConstraintKind : uint8
{
	/** Rotates about local Z (doors, chest lids when rotated, gates). */
	Hinge,
	/** Slides along local X (drawers, bolts, sliding shutters). */
	Slide,
	/** Hinge that snaps to min or max on release and fires OnToggled. */
	Lever
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FConstrainedToggled, bool, bAtMax);

/**
 * Door / drawer / lever with no physics simulation: the hand position is projected onto the constraint each frame.
 * Value is in degrees (hinge/lever) or cm (slide). Persisted by the save system via SaveGame properties.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AConstrainedInteractable : public AActor, public IFrontiersConstrainedGrab, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AConstrainedInteractable();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Constraint")
	TObjectPtr<USceneComponent> Pivot;

	/** The part that moves. Its relative transform at value 0 is whatever it is in the editor. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Constraint")
	TObjectPtr<UStaticMeshComponent> MovingPart;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Constraint")
	TObjectPtr<UGrabbableComponent> Handle;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Constraint")
	EConstraintKind Kind = EConstraintKind::Hinge;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Constraint")
	float MinValue = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Constraint")
	float MaxValue = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Constraint")
	float CurrentValue = 0.f;

	/** Haptic tick every N units of travel (creaky hinge). 0 disables. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Constraint")
	float HapticDetent = 10.f;

	UPROPERTY(BlueprintAssignable, Category = "Constraint")
	FConstrainedToggled OnToggled;

	UFUNCTION(BlueprintCallable, Category = "Constraint")
	void SetValue(float NewValue);

	// IFrontiersConstrainedGrab
	virtual void BeginConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) override;
	virtual void UpdateConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) override;
	virtual void EndConstrainedGrab(UFrontiersHandComponent* Hand) override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override { ApplyValue(); }

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

private:
	float MeasureHand(const FVector& HandWorldLocation) const;
	void ApplyValue();

	FTransform RestRelative;
	float GrabStartMeasure = 0.f;
	float GrabStartValue = 0.f;
	float LastDetentValue = 0.f;
	bool bLeverAtMax = false;
};
