#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FrontiersImpactAudioSubsystem.generated.h"

class USoundBase;
class UPrimitiveComponent;

UENUM()
enum class EFrontiersImpactMaterial : uint8 { Wood, Metal, Soft };

/**
 * Handling sounds (neb 2026-11-30: "sounds when I drop it or move it around"). Every actor with a UGrabbableComponent,
 * placed or spawned, gets its root body's hits turned into a knock, clank or thud scaled by how hard it hit
 * (SourceArt/Audio/gen_impacts.py, /Game/Audio/Impact). The material comes from the actor's tags / class / mesh name.
 * Event driven: no tick; a per-body cooldown stops rattling from spamming sounds.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersImpactAudioSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;

	/** Hooks an actor's root body (no-op if it has no grabbable or no primitive root, or is already hooked). */
	void Register(AActor* Actor);

private:
	UFUNCTION()
	void OnBodyHit(UPrimitiveComponent* HitComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	void OnActorSpawned(AActor* Actor);
	static EFrontiersImpactMaterial Classify(const AActor* Actor);

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> WoodSounds;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> MetalSounds;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> SoftSounds;

	TMap<TWeakObjectPtr<UPrimitiveComponent>, EFrontiersImpactMaterial> Bodies;
	TMap<TWeakObjectPtr<UPrimitiveComponent>, double> LastPlayed;
	FDelegateHandle SpawnHandle;
};
