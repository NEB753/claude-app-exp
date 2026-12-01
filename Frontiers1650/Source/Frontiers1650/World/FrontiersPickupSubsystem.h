#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FrontiersPickupSubsystem.generated.h"

class AFrontiersInstanceField;

/**
 * Knows which instance fields hold pickup sets, so a hand can wake the instances near it without searching the level.
 * No tick: the hands call WakeNear from their hover check (HoverRate, ~15 Hz), only while empty.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersPickupSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	// Defined in the .cpp: TWeakObjectPtr needs the complete AFrontiersInstanceField type (MSVC C2338 when inline here).
	void Register(AFrontiersInstanceField* Field);
	void Unregister(AFrontiersInstanceField* Field);

	/** Turns pickup instances whose bounds reach within Radius of Location into actors. Returns how many. */
	int32 WakeNear(const FVector& Location, float Radius);

private:
	TArray<TWeakObjectPtr<AFrontiersInstanceField>> Fields;
};
