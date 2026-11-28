#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "Core/FrontiersTypes.h"
#include "FrontiersInteractable.generated.h"

class UFrontiersHandComponent;
class UGrabbableComponent;
class USurvivalComponent;

/** Events a held object receives from the hand holding it. All optional. */
UINTERFACE(MinimalAPI, BlueprintType)
class UFrontiersInteractable : public UInterface
{
	GENERATED_BODY()
};

class FRONTIERS1650_API IFrontiersInteractable
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	void OnGrabbed(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip);

	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	void OnReleased(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip);

	/** Index trigger pressed while held (fire, use). */
	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	void OnTriggerPressed(UFrontiersHandComponent* Hand);

	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	void OnTriggerReleased(UFrontiersHandComponent* Hand);

	/** A/X face button while held (e.g. pan cover, cock the lock). */
	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	void OnPrimaryButton(UFrontiersHandComponent* Hand);

	/** Short status text for the wrist readout. */
	UFUNCTION(BlueprintNativeEvent, Category = "Frontiers|Interaction")
	FString GetInteractionHint() const;
};

/** Implemented by actors with a part that moves under a hand on a constraint (door, drawer, lever). */
UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UFrontiersConstrainedGrab : public UInterface
{
	GENERATED_BODY()
};

class FRONTIERS1650_API IFrontiersConstrainedGrab
{
	GENERATED_BODY()
public:
	virtual void BeginConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) = 0;
	virtual void UpdateConstrainedGrab(UFrontiersHandComponent* Hand, const FVector& HandWorldLocation) = 0;
	virtual void EndConstrainedGrab(UFrontiersHandComponent* Hand) = 0;
};

/**
 * Implemented by actors or components an empty hand can pull an object out of:
 * a satchel, a bandolier, a berry bush, a chest. Returns a freshly spawned actor to put in the hand.
 */
UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UFrontiersGrabSource : public UInterface
{
	GENERATED_BODY()
};

class FRONTIERS1650_API IFrontiersGrabSource
{
	GENERATED_BODY()
public:
	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) = 0;
	/** Called when a held actor is released inside this source. Return true if it was absorbed (actor will be destroyed by the source). */
	virtual bool AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand) { return false; }
};

/** Food, drink: consumed by bringing it to the mouth. */
UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UFrontiersConsumable : public UInterface
{
	GENERATED_BODY()
};

class FRONTIERS1650_API IFrontiersConsumable
{
	GENERATED_BODY()
public:
	/** Apply effects. Return true if the actor is used up and should be destroyed. */
	virtual bool Consume(USurvivalComponent* Survival) = 0;
	virtual bool CanConsume() const { return true; }
};
