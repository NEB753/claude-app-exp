#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "Save/FrontiersSaveable.h"
#include "Campfire.generated.h"

class UStaticMeshComponent;
class USphereComponent;
class UPointLightComponent;
class UNiagaraComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;

/** What the fire looks like right now (derived from fuel and the bed of coals). */
UENUM(BlueprintType)
enum class EFirePhase : uint8
{
	/** Wood burning: flames, bright flickering light. */
	Flames,
	/** No wood left, the coal bed still hot: a red glow, a thread of smoke, faint light. Cooks well; relights. */
	Embers,
	/** Cold: grey ash and black charcoal. Needs a light to start again. */
	Cold
};

/**
 * Camp fire: burns wood, cooks raw food held over it, warms the player, lights match cord.
 * 1 Hz gameplay timer plus an ~8 Hz look update while anything is warm; one unshadowed movable point light (budgeted in
 * PERFORMANCE_BUDGET.md).
 *
 * Burns down like a real fire. Wood (FuelSeconds) feeds flames whose size follows the wood left, and builds a bed of
 * coals (EmberHeat 0..1). As it burns the logs char black, get thinner and shorter and slump flat into the ash. When
 * the wood is gone the flames die over half a minute, the coals glow red under the ash and cool over EmberLifeSeconds
 * (hours, as real coals do) to a cold heap of grey ash and charcoal stubs; the heap grows with the wood burned
 * (BurnedSeconds). Wood put on hot coals catches by itself; on cold ash it needs a light. Coals still cook and still
 * light match cord. A camp found in the daytime starts as last night's embers (no wood, EmberHeat 0.6).
 *
 * Its own look: three crossed flame cards (FlameMaterial, scalar "Intensity"), three split logs (LogMesh + LogMaterial,
 * scalars "Char" 0 fresh .. 1 charcoal and "Glow"), a low ash-and-coal mound (CoalMaterial, scalar "Glow", "Ash").
 * Extra components on a Blueprint child are driven by tag:
 *   "Fire.Flame"  visibility, scalar "Intensity" = flame size
 *   "Fire.Logs"   scalar "Char", "Glow"; Z scale shrinks as the wood burns down
 *   "Fire.Embers" scalar "Glow" = coal heat
 *   "Fire.Smoke"  Niagara (FireFX is one): active while there are flames or warm coals, user float "Amount"
 * and OnFirePhaseChanged / OnFireUpdated for anything else.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API ACampfire : public AActor, public IFrontiersGrabSource, public IFrontiersSaveable
{
	GENERATED_BODY()

public:
	ACampfire();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UStaticMeshComponent> StoneRing;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UStaticMeshComponent> FlameMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<USphereComponent> FireZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<USphereComponent> CookZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UPointLightComponent> Light;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UNiagaraComponent> FireFX;
	/** Ash and coal mound (an Engine sphere squashed flat, half sunk); grows with the wood burned. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UStaticMeshComponent> CoalBed;
	/** The three split logs leaned together; laid out from LogMesh and the wood left. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TArray<TObjectPtr<UStaticMeshComponent>> Logs;

	/** Mesh for the logs (any log; its longest side is laid along the log). None: logs hidden. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire|Look")
	TObjectPtr<UStaticMesh> LogMesh;
	/** Material with scalars Char / Glow (M_FireLog instance made by make_fire_burndown.py). None: the mesh's own. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire|Look")
	TObjectPtr<UMaterialInterface> LogMaterial;
	/** Ash/coal mound material with scalars Glow / Ash (M_CoalBed). None: mound hidden. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire|Look")
	TObjectPtr<UMaterialInterface> CoalMaterial;
	/** Additive flame material with scalar Intensity (M_FlameCard). None: /Game/FX/M_FlameCard if it exists. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire|Look")
	TObjectPtr<UMaterialInterface> FlameMaterial;
	/** Length of a fresh log, cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire|Look", meta = (ClampMin = "10"))
	float LogLength = 58.f;

	/** True while the wood is burning (wood on cold ash, or a doused fire, is not). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, SaveGame, Category = "Fire")
	bool bLit = false;

	/** Wood left, in seconds of burning. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	float FuelSeconds = 0.f;

	/** Heat of the coal bed, 0 (cold ash) .. 1 (a deep bed of red coals). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	float EmberHeat = 0.6f;

	/** Wood burned in this hearth (how much ash and charcoal there is). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	float BurnedSeconds = 1800.f;

	/** How charred the wood in the fire is, 0 fresh .. 1 charcoal (fresh wood thins it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire", meta = (ClampMin = "0", ClampMax = "1"))
	float WoodChar = 1.f;

	/** Seconds of burning to char fresh wood black. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire", meta = (ClampMin = "10"))
	float CharSeconds = 600.f;

	/** Seconds for a full bed of coals to cool to ash once the wood is gone (real coals glow for hours). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire", meta = (ClampMin = "60"))
	float EmberLifeSeconds = 5400.f;

	/** Seconds of steady burning to build a full bed of coals. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire", meta = (ClampMin = "10"))
	float CoalBuildSeconds = 900.f;

	/** Wood (seconds) at which the flames are full size; less wood, smaller flames. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire", meta = (ClampMin = "10"))
	float FullFlameFuelSeconds = 600.f;

	/** Coals at least this hot catch new wood by themselves. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire", meta = (ClampMin = "0", ClampMax = "1"))
	float CatchEmberHeat = 0.12f;

	/** Current flame size 0..1 (eases toward the wood left). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	float FlameAlpha = 0.f;

	UFUNCTION(BlueprintPure, Category = "Fire")
	EFirePhase GetPhase() const;

	UFUNCTION(BlueprintImplementableEvent, Category = "Fire")
	void OnFirePhaseChanged(EFirePhase NewPhase);

	/** Every update (about 8 Hz while anything is warm). Flame 0..1, coal glow 0..1, char 0..1. */
	UFUNCTION(BlueprintImplementableEvent, Category = "Fire")
	void OnFireUpdated(float Flame, float Glow, float Char);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float MaxFuelSeconds = 1800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float WarmthRadius = 450.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float LightIntensity = 2500.f;

	/** true: light it (a match or flint): needs wood; puts 5 min of kindling in if there is none. false: douse it. */
	UFUNCTION(BlueprintCallable, Category = "Fire")
	void SetLit(bool bNewLit);

	UFUNCTION(BlueprintCallable, Category = "Fire")
	bool AddFuel(float Seconds);

	// IFrontiersGrabSource: drop logs into the fire.
	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) override { return nullptr; }
	virtual bool AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand) override;

	virtual void PostRestoreFromSave() override;

protected:
	virtual void BeginPlay() override;
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	void HeatTick();
	void Flicker();
	void UpdateVisuals(bool bForce);
	void CacheTagged();
	float TargetFlame() const;
	void ApplyLookAssets();
	void LayoutLogs(float Wood);
	void LayoutFlames(float Flame);
	void LayoutCoalBed();
	void StartLookTimer();
	void SetCompTransform(USceneComponent* C, const FVector& LocalPos, const FQuat& LocalRot, const FVector& WorldScale) const;

	FTimerHandle HeatTimer;
	FTimerHandle FlickerTimer;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> FlameCards;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> FlameMIDs;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> LogMIDs;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> OwnLogMIDs;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> CoalMID;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> EmberMIDs;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> LogComps;
	UPROPERTY() TArray<TObjectPtr<UNiagaraComponent>> SmokeComps;
	TArray<FVector> LogBaseScale;
	int32 LogLongAxis = 0;
	FVector LogBoundsCentre = FVector::ZeroVector;
	float LogMeshLength = 100.f;
	EFirePhase LastPhase = EFirePhase::Cold;
	bool bPhaseKnown = false;
};
