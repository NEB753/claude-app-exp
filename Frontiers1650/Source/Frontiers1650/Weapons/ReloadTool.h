#pragma once

#include "CoreMinimal.h"
#include "Inventory/FrontiersItemActor.h"
#include "ReloadTool.generated.h"

class USphereComponent;
class UStaticMesh;

UENUM(BlueprintType)
enum class EReloadToolType : uint8
{
	/** One measured charge of coarse powder in a wooden charger (bandolier). Poured into the muzzle. */
	PowderCharge,
	/** Lead ball, seated in the muzzle. */
	Ball,
	/** Scouring stick; rams the load home, or swabs fouling from an empty barrel. */
	Ramrod,
	/** Small flask of fine priming powder for the pan. */
	PrimingFlask
};

/**
 * Any object used in the reload sequence. The firearm validates the step; the tool only reports contact through its Tip.
 * Charges and balls are inventory items (they come out of the bandolier / shot bag); the ramrod and flask are tools.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AReloadTool : public AFrontiersItemActor
{
	GENERATED_BODY()

public:
	AReloadTool();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Reload")
	TObjectPtr<USphereComponent> Tip;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reload")
	EReloadToolType ToolType = EReloadToolType::PowderCharge;

	/** Remaining uses (priming flask). -1 = unlimited (ramrod). Single-use items are destroyed by the firearm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Reload")
	int32 UsesRemaining = -1;

	/** Modelled art (0.3.25, SourceArt/Weapons): replaces the placeholder shape at scale 1, its tip sensor at ArtTipLocal.
	 *  Needs simple collision (the FBX carries UCX hulls). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reload|Art")
	TObjectPtr<UStaticMesh> ArtMesh;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reload|Art")
	FVector ArtTipLocal = FVector::ZeroVector;

	virtual FString GetInteractionHint_Implementation() const override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	void ApplyArt();
};

UCLASS()
class FRONTIERS1650_API APowderChargeTool : public AReloadTool
{
	GENERATED_BODY()
public:
	APowderChargeTool();
};

UCLASS()
class FRONTIERS1650_API AMusketBallTool : public AReloadTool
{
	GENERATED_BODY()
public:
	AMusketBallTool();
};

UCLASS()
class FRONTIERS1650_API ARamrodTool : public AReloadTool
{
	GENERATED_BODY()
public:
	ARamrodTool();
};

UCLASS()
class FRONTIERS1650_API APrimingFlaskTool : public AReloadTool
{
	GENERATED_BODY()
public:
	APrimingFlaskTool();
};
