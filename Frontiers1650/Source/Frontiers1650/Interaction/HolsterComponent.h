#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "HolsterComponent.generated.h"

/**
 * Body-mounted slot (hip, back, chest). Releasing an accepted item within SnapRadius stores it here,
 * aligned by the item's primary grip so it can be drawn again from the same place.
 * Stored items are attached and kinematic; nothing ticks.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UHolsterComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UHolsterComponent();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Holster", meta = (ClampMin = "1"))
	float SnapRadius = 22.f;

	/** Item must carry one of these actor tags. Empty = accepts anything grabbable. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Holster")
	TArray<FName> AcceptedTags;

	UFUNCTION(BlueprintPure, Category = "Holster")
	bool IsOccupied() const;

	UFUNCTION(BlueprintPure, Category = "Holster")
	AActor* GetStored() const;

	UFUNCTION(BlueprintPure, Category = "Holster")
	bool CanAccept(const AActor* Actor) const;

	UFUNCTION(BlueprintCallable, Category = "Holster")
	bool Store(AActor* Actor);

	/** Called when a hand draws the stored item. Restores its collision. */
	void ReleaseStored();

private:
	TWeakObjectPtr<AActor> Stored;
	ECollisionEnabled::Type StoredCollision = ECollisionEnabled::QueryAndPhysics;
};
