#pragma once

#include "CoreMinimal.h"
#include "FrontiersTypes.generated.h"

/** Which physical hand. Used everywhere instead of EControllerHand so left/right swaps stay explicit. */
UENUM(BlueprintType)
enum class EFrontiersHand : uint8
{
	Left,
	Right
};

/** Hand pose the animation layer should blend to. Read by the hand AnimBP (to be authored). */
UENUM(BlueprintType)
enum class EFrontiersHandPose : uint8
{
	Open,
	Fist,
	MusketWrist,	// Wrist of the stock, finger on trigger
	MusketFore,		// Supporting hand under the forestock
	Pinch,			// Ball, charge, small items
	Point,
	Climb
};

/** How a grip point drives the object that owns it. */
UENUM(BlueprintType)
enum class EFrontiersGrabBehavior : uint8
{
	/** The hand drives the whole actor (tools, weapons, pickups). */
	DriveActor,
	/** The hand drives a constrained part (door, drawer, lever). Owner must implement IFrontiersConstrainedGrab. */
	Constrained,
	/** The hand becomes a fixed anchor and the player is pulled toward it (ladder rung, rock hold). */
	Climb
};

/** Snap: the grip point is aligned to the palm. Free: the object keeps the offset it had when grabbed. */
UENUM(BlueprintType)
enum class EFrontiersGripMode : uint8
{
	Snap,
	Free
};

UENUM(BlueprintType)
enum class EFrontiersGripRole : uint8
{
	/** The hand that owns the object. */
	Primary,
	/** Only usable while another hand holds a Primary grip of the same actor. Aims two-handed objects. */
	Secondary
};

UENUM(BlueprintType)
enum class EFrontiersTurnMode : uint8
{
	Snap,
	Smooth
};

UENUM(BlueprintType)
enum class EFrontiersMoveOrientation : uint8
{
	Head,
	Hand
};

/**
 * What the ground underfoot is made of (footstep sounds). Order matches SurfaceMap.f1sm (gen_surface_map.py) and the
 * project's physical surface types SurfaceType1..8 (DefaultEngine.ini): Dirt = Default / SurfaceType1.
 */
UENUM(BlueprintType)
enum class EFrontiersSurface : uint8
{
	Dirt,
	Leaves,
	Grass,
	Sand,
	Mud,
	Water,
	Wood,
	Stone,
	Shell,
	MAX UMETA(Hidden)
};

namespace FrontiersTags
{
	/** Actor tag on everything spawned at runtime that the save system must recreate by class. */
	static const FName Dynamic(TEXT("F1650.Dynamic"));
	/** Component tag that makes any primitive climbable without a grip point. */
	static const FName Climbable(TEXT("Climbable"));
	/** Actor tag on tools that count as an axe for chopping. */
	static const FName Axe(TEXT("Axe"));
	/** Scene component tag marking a construction attachment point. */
	static const FName Snap(TEXT("Snap"));
	/** Actor tag for fire sources (campfire) that can light a match cord. */
	static const FName Fire(TEXT("Fire"));
	/** Actor tag for water volumes that can fill containers. */
	static const FName Water(TEXT("Water"));
}
