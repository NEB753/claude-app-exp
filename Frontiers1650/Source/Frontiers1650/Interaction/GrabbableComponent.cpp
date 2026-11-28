#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersHandComponent.h"
#include "GameFramework/Actor.h"

UGrabbableComponent::UGrabbableComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UGrabbableComponent::AddKick(float BackCm, float PitchDeg)
{
	const FTransform Kick(FRotator(PitchDeg, 0.f, 0.f), FVector(-BackCm, 0.f, 0.f));
	AdditiveOffset = Kick * AdditiveOffset;
}

bool UGrabbableComponent::IsActorHeld(const AActor* Actor)
{
	if (!Actor) return false;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (const UGrabbableComponent* G : Grips)
	{
		if (G->IsHeld()) return true;
	}
	return false;
}

UFrontiersHandComponent* UGrabbableComponent::GetPrimaryHand(const AActor* Actor)
{
	if (!Actor) return nullptr;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (UGrabbableComponent* G : Grips)
	{
		if (G->IsHeld() && G->Role == EFrontiersGripRole::Primary) return G->GetHoldingHand();
	}
	return nullptr;
}

void UGrabbableComponent::ReleaseAll(AActor* Actor)
{
	if (!Actor) return;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (UGrabbableComponent* G : Grips)
	{
		if (UFrontiersHandComponent* Hand = G->GetHoldingHand())
		{
			Hand->Release(false);
		}
	}
}
