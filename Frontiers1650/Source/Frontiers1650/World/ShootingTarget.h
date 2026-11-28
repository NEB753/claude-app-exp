#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShootingTarget.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

/** Wooden board on a post. Records hits and range, swings back when struck, resets itself. */
UCLASS(Blueprintable)
class FRONTIERS1650_API AShootingTarget : public AActor
{
	GENERATED_BODY()

public:
	AShootingTarget();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	TObjectPtr<UStaticMeshComponent> Post;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	TObjectPtr<UStaticMeshComponent> Board;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	TObjectPtr<UTextRenderComponent> Scoreboard;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	int32 Hits = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	float LastRangeMeters = 0.f;

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

protected:
	virtual void BeginPlay() override;

private:
	void ResetBoard();
	void UpdateText();
	FTimerHandle ResetTimer;
};
