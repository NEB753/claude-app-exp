#include "Inventory/InventorySlotZone.h"
#include "Core/FrontiersTypes.h"
#include "Weapons/FrontiersFirearm.h"
#include "Inventory/InventoryComponent.h"
#include "Inventory/FrontiersItemActor.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Interaction/GrabbableComponent.h"

UInventorySlotZone::UInventorySlotZone()
{
	InitSphereRadius(14.f);
	SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	SetCollisionObjectType(ECC_WorldDynamic);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	SetHiddenInGame(true);
}

void UInventorySlotZone::BeginPlay()
{
	Super::BeginPlay();
	if (!Inventory && GetOwner())
	{
		Inventory = GetOwner()->FindComponentByClass<UInventoryComponent>();
	}
}

AActor* UInventorySlotZone::ProvideGrabbable(UFrontiersHandComponent* Hand)
{
	if (!Inventory || !Hand) return nullptr;
	const FName Id = Inventory->PeekLatest(AllowedItems);
	if (Id.IsNone()) return nullptr;
	// 0.3.35 (neb: every empty-hand grip near the chest produced a charge): powder charges only come off the bandolier
	// while the other hand holds a gun.
	if (Id == FrontiersItems::PowderCharge && GetOwner())
	{
		bool bGunInOtherHand = false;
		TArray<UFrontiersHandComponent*> Hands;
		GetOwner()->GetComponents(Hands);
		for (UFrontiersHandComponent* H : Hands)
		{
			if (H != Hand && H->GetHeldActor() && H->GetHeldActor()->IsA<AFrontiersFirearm>()) bGunInOtherHand = true;
		}
		if (!bGunInOtherHand) return nullptr;
	}

	UFrontiersItemRegistry* Reg = UFrontiersItemRegistry::Get(this);
	if (!Reg) return nullptr;
	if (Inventory->RemoveItem(Id, 1) != 1) return nullptr;
	return Reg->SpawnItemActor(Id, 1, Hand->GetComponentTransform());
}

bool UInventorySlotZone::AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand)
{
	AFrontiersItemActor* Item = Cast<AFrontiersItemActor>(Released);
	if (!Inventory || !Item || Item->ItemId.IsNone()) return false;
	if (AllowedItems.Num() > 0 && !AllowedItems.Contains(Item->ItemId)) return false;

	const int32 Added = Inventory->AddItem(Item->ItemId, Item->Count);
	if (Added <= 0) return false;
	if (Added < Item->Count)
	{
		Item->Count -= Added; // the rest falls out
		return false;
	}
	UGrabbableComponent::ReleaseAll(Item);
	Item->Destroy();
	return true;
}
