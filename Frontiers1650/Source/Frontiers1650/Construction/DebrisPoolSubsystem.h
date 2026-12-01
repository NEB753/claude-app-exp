#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GameFramework/Actor.h"
#include "DebrisPoolSubsystem.generated.h"

class UStaticMeshComponent;
class UStaticMesh;

/** One pooled physics chunk. Physics is enabled only while it is "live". */
UCLASS(NotBlueprintable)
class FRONTIERS1650_API ADebrisChunk : public AActor
{
	GENERATED_BODY()
public:
	ADebrisChunk();

	UPROPERTY(VisibleAnywhere, Category = "Debris")
	TObjectPtr<UStaticMeshComponent> Mesh;

	void Activate(UStaticMesh* InMesh, const FTransform& Xf, const FVector& Impulse, float Lifetime);
	void Deactivate();
	bool IsLive() const { return bLive; }
	float GetActivatedTime() const { return ActivatedTime; }

private:
	FTimerHandle LifeTimer;
	bool bLive = false;
	float ActivatedTime = 0.f;
};

/**
 * Fixed-size pool of debris chunks for destruction. Never allocates during gameplay after warm-up;
 * when exhausted it recycles the oldest live chunk. Destruction never simulates more than PoolSize bodies.
 */
UCLASS()
class FRONTIERS1650_API UDebrisPoolSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	/** Max simultaneously simulated debris bodies. Quest 2 budget: see PERFORMANCE_BUDGET.md. */
	int32 PoolSize = 24;

	UFUNCTION(BlueprintCallable, Category = "Frontiers|Debris")
	void SpawnDebris(UStaticMesh* Mesh, const FTransform& Transform, const FVector& Impulse, float Lifetime = 6.f);

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	ADebrisChunk* Acquire();

	UPROPERTY()
	TArray<TObjectPtr<ADebrisChunk>> Pool;
};
