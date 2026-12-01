#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PlaceholderCabin.generated.h"

class UStaticMeshComponent;

/**
 * Greybox of a small one-room, earthfast (post-in-ground) timber-framed house with clapboard walls,
 * a steep thatched roof and an end chimney: the common small dwelling of 1640s-60s English settlers in
 * New England and the Chesapeake. NOT a log cabin; horizontal log building in this period is associated
 * with New Sweden settlers on the Delaware. See HISTORICAL_REFERENCES.md.
 * ~6.0 x 4.5 m footprint, 2.4 m walls. All parts are Static mobility so they bake lighting.
 * The door itself is a separate AConstrainedInteractable placed at DoorHinge (the level builder does this).
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API APlaceholderCabin : public AActor
{
	GENERATED_BODY()

public:
	APlaceholderCabin();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cabin")
	TObjectPtr<USceneComponent> DoorHinge;

	UFUNCTION(BlueprintPure, Category = "Cabin")
	FTransform GetDoorHingeTransform() const;

private:
	UStaticMeshComponent* AddBox(const TCHAR* Name, const FVector& Centre, const FVector& Size, const FRotator& Rot = FRotator::ZeroRotator);

	UPROPERTY()
	TObjectPtr<UStaticMesh> CubeMesh;
};
