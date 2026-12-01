#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/FrontiersInteractable.h"
#include "MeleeTool.generated.h"

class UBoxComponent;
class UCapsuleComponent;
class UStaticMeshComponent;
class UGrabbableComponent;

/**
 * Hatchet / felling axe / hanger. Damage comes from how fast the head is moving when it touches something.
 * Ticks only while held (to measure head speed); tagged "Axe" so trees accept it for chopping.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AMeleeTool : public AActor, public IFrontiersInteractable
{
	GENERATED_BODY()

public:
	AMeleeTool();

	/** Unscaled physics root (60 cm along local Z). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Melee")
	TObjectPtr<UCapsuleComponent> Body;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Melee")
	TObjectPtr<UStaticMeshComponent> Haft;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Melee")
	TObjectPtr<UStaticMeshComponent> HeadMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Melee")
	TObjectPtr<UBoxComponent> HeadZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Melee")
	TObjectPtr<UGrabbableComponent> Grip;

	/** Head speed (cm/s) below which contact does nothing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Melee")
	float MinSpeed = 250.f;
	/** Head speed that deals BaseDamage. Faster swings scale up to 1.5x. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Melee")
	float ReferenceSpeed = 600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Melee")
	float BaseDamage = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Melee")
	float HitCooldown = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Melee")
	float StaminaPerSwing = 3.f;

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip) override;
	virtual void OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip) override;

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void OnHeadOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

private:
	FVector LastHeadPos = FVector::ZeroVector;
	FVector HeadVelocity = FVector::ZeroVector;
	float LastHitTime = -10.f;
};
