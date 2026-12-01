#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "FrontiersSaveable.generated.h"

/**
 * Marker for actors the save system persists. Every UPROPERTY flagged SaveGame on the actor and on its components
 * is written. Level-placed actors are matched by name; actors tagged F1650.Dynamic are respawned by class.
 */
UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UFrontiersSaveable : public UInterface
{
	GENERATED_BODY()
};

class FRONTIERS1650_API IFrontiersSaveable
{
	GENERATED_BODY()
public:
	/** Snapshot transient runtime state (timers) into SaveGame properties. */
	virtual void PreSaveSnapshot() {}
	/** Re-apply visuals/timers from freshly loaded SaveGame properties. */
	virtual void PostRestoreFromSave() {}
};
