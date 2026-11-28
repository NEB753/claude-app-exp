#include "Interaction/HolsterComponent.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Actor.h"

UHolsterComponent::UHolsterComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

bool UHolsterComponent::IsOccupied() const
{
	const AActor* A = Stored.Get();
	return A && A->GetRootComponent() && A->GetRootComponent()->GetAttachParent() == this;
}

AActor* UHolsterComponent::GetStored() const
{
	return IsOccupied() ? Stored.Get() : nullptr;
}

bool UHolsterComponent::CanAccept(const AActor* Actor) const
{
	if (!Actor || IsOccupied()) return false;
	if (AcceptedTags.Num() == 0) return true;
	for (const FName& Tag : AcceptedTags)
	{
		if (Actor->ActorHasTag(Tag)) return true;
	}
	return false;
}

bool UHolsterComponent::Store(AActor* Actor)
{
	if (!CanAccept(Actor)) return false;

	UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(Actor->GetRootComponent());
	if (RootPrim)
	{
		RootPrim->SetSimulatePhysics(false);
		StoredCollision = RootPrim->GetCollisionEnabled();
		// Keep queries so the hand overlap can still find it; no physical pushing against the body.
		RootPrim->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	}

	// Align by primary grip if there is one.
	FTransform Target = GetComponentTransform();
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (UGrabbableComponent* G : Grips)
	{
		if (G->Role == EFrontiersGripRole::Primary)
		{
			const FTransform GripInActor = G->GetComponentTransform().GetRelativeTransform(Actor->GetActorTransform());
			Target = GripInActor.Inverse() * GetComponentTransform();
			break;
		}
	}
	Actor->SetActorTransform(Target, false, nullptr, ETeleportType::TeleportPhysics);
	Actor->AttachToComponent(this, FAttachmentTransformRules::KeepWorldTransform);
	Stored = Actor;
	return true;
}

void UHolsterComponent::ReleaseStored()
{
	if (AActor* A = Stored.Get())
	{
		if (UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(A->GetRootComponent()))
		{
			RootPrim->SetCollisionEnabled(StoredCollision);
		}
	}
	Stored.Reset();
}
