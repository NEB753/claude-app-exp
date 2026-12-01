#pragma once

#include "CoreMinimal.h"
#include "Inventory/FrontiersItemActor.h"
#include "ReloadTool.generated.h"

class USphereComponent;
class UStaticMesh;
class UPowderStreamComponent;
class AFrontiersFirearm;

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

	// ---------- Pouring (0.3.41, neb: "unscrew the cap and there'd be particles for the gunpowder falling in") ----------

	/** Charger and flask: tip the spout down to pour. Grains fall from the Tip; a muzzle (charger) or open pan (flask)
	 *  under the spout takes them. Touching alone no longer loads. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reload|Pour")
	bool bPours = false;

	/** Seconds for a whole charge (charger) or one priming (flask). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reload|Pour", meta = (ClampMin = "0.05"))
	float PourSeconds = 0.8f;

	/** The charger's cap must come off first: trigger or A/X while holding it. The flask has no cap. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Reload|Pour")
	bool bCapOpen = true;

	/** Powder left in a charger, 1 = full. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Reload|Pour")
	float Fill = 1.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Reload|Pour")
	TObjectPtr<UPowderStreamComponent> Stream;

	/** The charger's cap, separate so it can slide up its cords when opened (SM_Kit_ApostleCap). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Reload|Pour")
	TObjectPtr<UStaticMeshComponent> CapMesh;

	UFUNCTION(BlueprintPure, Category = "Reload|Pour")
	bool IsPouring() const { return bPouringNow; }

	UFUNCTION(BlueprintCallable, Category = "Reload|Pour")
	void SetCapOpen(bool bOpen);

	virtual FString GetInteractionHint_Implementation() const override;
	virtual void OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip) override;
	virtual void OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip) override;
	virtual void OnTriggerPressed_Implementation(UFrontiersHandComponent* Hand) override;
	virtual void OnPrimaryButton_Implementation(UFrontiersHandComponent* Hand) override;
	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	void ApplyArt();
	/** The firearm whose muzzle (charger) or pan (flask) is under the spout, or null. */
	AFrontiersFirearm* FindTarget() const;

	/** Body without the cap (charger), swapped in for the one-piece art when the cap mesh exists. */
	UPROPERTY()
	TObjectPtr<UStaticMesh> BodyArt;
	FVector CapClosedLocal{ 0.f, 0.f, 6.3f };
	float CapAnim = 0.f;
	bool bPouringNow = false;
	float SpilledWhileOpen = 0.f;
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
