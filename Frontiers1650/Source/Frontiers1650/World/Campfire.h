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

/**
 * Camp fire: burns fuel (logs dropped in), cooks raw food held over it, warms the player, lights match cord.
 * 1 Hz gameplay timer plus a cheap light flicker; one unshadowed movable point light (budgeted in PERFORMANCE_BUDGET.md).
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

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	bool bLit = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	float FuelSeconds = 600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float MaxFuelSeconds = 1800.f;

	/** After the fuel runs out, embers can relight new fuel for this long. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Fire")
	float EmberSeconds = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float WarmthRadius = 450.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fire")
	float LightIntensity = 2500.f;

	UFUNCTION(BlueprintCallable, Category = "Fire")
	void SetLit(bool bNewLit);

	UFUNCTION(BlueprintCallable, Category = "Fire")
	bool AddFuel(float Seconds);

	// IFrontiersGrabSource: drop logs into the fire.
	virtual AActor* ProvideGrabbable(UFrontiersHandComponent* Hand) override { return nullptr; }
	virtual bool AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand) override;

	virtual void PostRestoreFromSave() override { SetLit(bLit); }

protected:
	virtual void BeginPlay() override;

private:
	void HeatTick();
	void Flicker();

	FTimerHandle HeatTimer;
	FTimerHandle FlickerTimer;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> FlameCards;
};
