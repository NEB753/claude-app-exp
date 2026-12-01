#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Weapons/FirearmTypes.h"
#include "Save/FrontiersSaveable.h"
#include "FrontiersFirearm.generated.h"

class UBoxComponent;
class USphereComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UGrabbableComponent;
class USoundBase;
class UNiagaraSystem;
class AReloadTool;
class AFrontiersFirearm;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FFirearmReloadStep, AFrontiersFirearm*, Firearm, EReloadStep, Step);

/**
 * Muzzle-loading long arm with a physically performed reload:
 *   1. Muzzle up, pour a powder charge (bandolier charger) into the muzzle.
 *   2. Drop a ball into the muzzle.
 *   3. Ram it home with the ramrod (RamStrokesRequired strokes).
 *   4. Open the pan (A/X), prime it with the flask.
 *   5. Matchlock: light the match cord at a fire (touch the serpentine to it). Flintlock: cock with A/X and close the frizzen.
 *   6. Pull the trigger. Pan flash -> short ignition delay -> discharge, or a misfire.
 * All of it is a gameplay state machine: no fluid or chemistry simulation, no per-frame cost when idle.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersFirearm : public AActor, public IFrontiersInteractable, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	AFrontiersFirearm();

	// ---------- Components (placeholder geometry; swap meshes in a Blueprint child) ----------
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UBoxComponent> Body;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> StockMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> BarrelMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> SerpentineMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PanCoverMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> MatchGlowMesh;
	/** The little heap of priming powder in the pan: grows while the flask pours, gone when it flashes or spills. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PanPowderMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> Muzzle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USphereComponent> MuzzleZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USphereComponent> PanZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USphereComponent> MatchZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UGrabbableComponent> WristGrip;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UGrabbableComponent> ForeGrip;

	// ---------- Config ----------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm")
	EFirearmLock Lock = EFirearmLock::Matchlock;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm")
	FFirearmTuning Tuning;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Firearm")
	FFirearmState State;

	// ---------- Art (0.3.25: modelled guns from neb's sheet, SourceArt/Weapons) ----------
	// When set, these replace the placeholder shapes: the stock mesh holds stock, barrel and furniture in actor space
	// (identity transform, barrel component hidden); the serpentine/cock sits at the lock pivot and the pan cover /
	// frizzen at the pan, both at scale 1.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	TObjectPtr<UStaticMesh> StockArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	TObjectPtr<UStaticMesh> SerpentineArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	TObjectPtr<UStaticMesh> PanCoverArt;
	/** Serpentine / cock pitch at rest, while the trigger is pulled, and (flintlock) cocked. Matchlock art: 0 / -50 / 0;
	 *  flintlock art: -45 / -45 / 0 (cock drawn back at 0, down on the frizzen at -45). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	float SerpentineRestPitch = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	float SerpentineFirePitch = -50.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	float SerpentineCockedPitch = 0.f;
	/** Pan cover / frizzen hinge, relative to the pan, and its rotation when open (matchlock swivel: yaw -80;
	 *  flintlock frizzen: pitch -70). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	FVector PanCoverHinge = FVector(1.6f, 0.f, 0.35f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	FRotator PanCoverOpenRotation = FRotator(0.f, -80.f, 0.f);
	/** Burning end of the match in the serpentine's own space (glow and the light-the-match zone follow it). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Art")
	FVector MatchTipLocal = FVector(1.65f, 0.f, 7.0f);

	// ---------- Layout (0.3.29: one class carries the muskets and the wheellock pistol; defaults are the muskets') ----------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	FVector MuzzleLocation = FVector(128.f, 0.f, 3.f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	FVector PanLocation = FVector(14.5f, 2.7f, 3.4f);
	/** Serpentine / cock / dog pivot on the lock plate. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	FVector LockPivotLocation = FVector(8.f, 2.7f, 0.6f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	FVector WristGripLocation = FVector(-2.f, 0.f, -3.f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	FVector BodyExtent = FVector(84.f, 2.5f, 6.f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	float MassKg = 4.8f;
	/** Off-hand forestock grip (false for a pistol). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Layout")
	bool bHasForeGrip = true;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|FX")
	TObjectPtr<UNiagaraSystem> MuzzleSmokeFX;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|FX")
	TObjectPtr<UNiagaraSystem> PanFlashFX;
	/** Several shot variants; one is chosen at random with a small pitch variation. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Audio")
	TArray<TObjectPtr<USoundBase>> ShotSounds;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Audio")
	TObjectPtr<USoundBase> PanFlashSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Audio")
	TObjectPtr<USoundBase> LockClickSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Firearm|Audio")
	TObjectPtr<USoundBase> LoadStepSound;

	UPROPERTY(BlueprintAssignable, Category = "Firearm")
	FFirearmReloadStep OnReloadStep;

	/** Blueprint hook for extra audio/visuals on any step. */
	UFUNCTION(BlueprintImplementableEvent, Category = "Firearm")
	void ReceiveReloadStep(EReloadStep Step);

	UFUNCTION(BlueprintPure, Category = "Firearm")
	bool IsReadyToFire() const;

	UFUNCTION(BlueprintPure, Category = "Firearm")
	FString DescribeState() const;

	/** The next thing to do to this musket, in words (shown over the gun while held, and on the wrist). */
	UFUNCTION(BlueprintPure, Category = "Firearm")
	FString GetNextStepHint() const;

	/** Powder poured by a charger into the muzzle (bPan false) or by the flask into the pan (bPan true). Amount is the
	 *  share of a full charge / priming poured this frame. False = not taken (spilled). */
	bool ReceivePowder(bool bPan, float Amount, AReloadTool* From);

	/** Test path (f1650.Gun.Test): 0 rest, 1 pan cover open, 2 serpentine down / cocked (held, no reset),
	 *  3 loaded + primed (+ match lit) and the trigger pulled without a hand. Logs the lock pose. */
	void DebugLockStage(int32 Stage);

	/** Called by fires / match sources. */
	UFUNCTION(BlueprintCallable, Category = "Firearm")
	void LightMatch();

	/** Rain or water: makes the next ignition very unreliable until dried (not yet driven by weather). */
	UFUNCTION(BlueprintCallable, Category = "Firearm")
	void SetWet(bool bNewWet) { State.bWet = bNewWet; }

	// IFrontiersInteractable
	virtual void OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip) override;
	virtual void OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip) override;
	virtual void OnTriggerPressed_Implementation(UFrontiersHandComponent* Hand) override;
	virtual void OnPrimaryButton_Implementation(UFrontiersHandComponent* Hand) override;
	virtual FString GetInteractionHint_Implementation() const override;

	// IFrontiersSaveable
	virtual void PostRestoreFromSave() override;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	void ApplyArt();

	UFUNCTION()
	void OnMuzzleOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
	UFUNCTION()
	void OnPanOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
	UFUNCTION()
	void OnMatchOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

private:
	void HandleMuzzleTool(AReloadTool* Tool);
	void HandlePanTool(AReloadTool* Tool);
	void Step(EReloadStep S, bool bHaptic = true);
	void SetPanCover(bool bOpen);
	void IgnitePan();
	void Discharge();
	/** The trigger's work once the wrist hand is known to be on it. */
	void PullTrigger();
	void SlowTick();
	void UpdateLockVisuals();
	void UpdateSlowTimer();
	float MuzzleUp() const;
	void ConsumeTool(AReloadTool* Tool);
	void PulseHeldHands(float Amplitude, float Seconds);

	FTimerHandle SlowTickTimer;
	FTimerHandle IgnitionTimer;
	FTimerHandle SerpentineResetTimer;
	float LastRamTime = -10.f;
	float PourAccum = 0.f;
	float PanAccum = 0.f;
	float LastPourRejectTime = -10.f;
	float PowderLoadedTime = -10.f;
	void UpdatePanPowder();
	bool bSerpentineDown = false;
	bool bIgnitionPending = false;
};
