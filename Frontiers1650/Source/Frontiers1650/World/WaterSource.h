#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WaterSource.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

/**
 * A stream, spring or pond surface. Dip an empty hand in it and bring the hand to the mouth to drink.
 * Opaque placeholder surface: real water should use a cheap mobile material (no refraction, no SSR).
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AWaterSource : public AActor
{
	GENERATED_BODY()
public:
	AWaterSource();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Water")
	TObjectPtr<UBoxComponent> Volume;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Water")
	TObjectPtr<UStaticMeshComponent> Surface;
};
