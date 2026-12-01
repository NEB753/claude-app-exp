#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UI/FrontiersMenuWidget.h"
#include "FrontiersMenuActor.generated.h"

class UWidgetComponent;
class UWidgetInteractionComponent;
class UStaticMeshComponent;

/**
 * The world-space board the menu is drawn on. Spawned by the player the first time a menu opens and placed in front
 * of the head. Closing hides it (no drawing, ticking or collision) rather than destroying it, because the close usually
 * comes from inside the widget's own click handler.
 * Ticks while the game is paused so the laser pointer keeps working.
 */
UCLASS(NotPlaceable)
class FRONTIERS1650_API AFrontiersMenuActor : public AActor
{
	GENERATED_BODY()

public:
	AFrontiersMenuActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Menu")
	TObjectPtr<UWidgetComponent> Widget;

	/** World size of the board, in cm along its width. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Menu")
	float WorldWidth = 70.f;

	/** Distance in front of the head, cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Menu")
	float Distance = 120.f;

	UFrontiersMenuWidget* GetMenu() const;

	/** The board is kept and reused: hidden boards neither draw, tick nor block traces. */
	void SetMenuVisible(bool bVisible);
	bool IsMenuVisible() const { return bMenuVisible; }

	/** Stand the board upright Distance in front of the head, facing it, a little below eye level. */
	void PlaceInFrontOf(const FVector& HeadLocation, float HeadYaw);

	/** Keep re-placing in front of Head every frame (also while paused) until Head is 1 m above Origin, i.e. the
	 *  headset reports a real pose; then stop. The start menu opens before that (0.3.34). */
	void FollowHeadUntilTracked(USceneComponent* Head, USceneComponent* Origin);

	/** Laser the menu uses; the actor sizes the beam to the pointer's current hit each frame. */
	void SetPointer(UWidgetInteractionComponent* InPointer, UStaticMeshComponent* InBeam);

	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;

private:
	TWeakObjectPtr<USceneComponent> FollowHead;
	TWeakObjectPtr<USceneComponent> FollowOrigin;
	int32 FollowFrames = 0;
	TWeakObjectPtr<UWidgetInteractionComponent> Pointer;
	TWeakObjectPtr<UStaticMeshComponent> Beam;
	bool bMenuVisible = true;
};
