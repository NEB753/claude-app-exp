#include "Inventory/InventoryComponent.h"
#include "Inventory/FrontiersItemRegistry.h"

UInventoryComponent::UInventoryComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

float UInventoryComponent::WeightOf(FName ItemId) const
{
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	return Info ? Info->UnitWeightKg : 0.f;
}

int32 UInventoryComponent::AddItem(FName ItemId, int32 Count)
{
	if (ItemId.IsNone() || Count <= 0) return 0;
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	const int32 MaxStack = Info ? Info->MaxStack : 99;
	const float UnitWeight = Info ? Info->UnitWeightKg : 0.f;

	int32 Fit = Count;
	if (UnitWeight > 0.f)
	{
		const float Spare = MaxWeightKg - GetTotalWeight();
		Fit = FMath::Min(Fit, FMath::FloorToInt(Spare / UnitWeight + KINDA_SMALL_NUMBER));
	}
	int32 Remaining = FMath::Max(0, Fit);

	// Top up existing stacks; move them to the back so they count as "latest".
	for (int32 i = Stacks.Num() - 1; i >= 0 && Remaining > 0; --i)
	{
		if (Stacks[i].ItemId != ItemId || Stacks[i].Count >= MaxStack) continue;
		const int32 Add = FMath::Min(Remaining, MaxStack - Stacks[i].Count);
		Stacks[i].Count += Add;
		Remaining -= Add;
		FInventoryStack S = Stacks[i];
		Stacks.RemoveAt(i);
		Stacks.Add(S);
	}
	while (Remaining > 0 && Stacks.Num() < MaxStacks)
	{
		FInventoryStack S;
		S.ItemId = ItemId;
		S.Count = FMath::Min(Remaining, MaxStack);
		Remaining -= S.Count;
		Stacks.Add(S);
	}

	const int32 Added = FMath::Max(0, Fit) - Remaining;
	if (Added > 0) OnInventoryChanged.Broadcast();
	return Added;
}

int32 UInventoryComponent::RemoveItem(FName ItemId, int32 Count)
{
	int32 Removed = 0;
	for (int32 i = Stacks.Num() - 1; i >= 0 && Removed < Count; --i)
	{
		if (Stacks[i].ItemId != ItemId) continue;
		const int32 Take = FMath::Min(Count - Removed, Stacks[i].Count);
		Stacks[i].Count -= Take;
		Removed += Take;
		if (Stacks[i].Count <= 0) Stacks.RemoveAt(i);
	}
	if (Removed > 0) OnInventoryChanged.Broadcast();
	return Removed;
}

int32 UInventoryComponent::GetCount(FName ItemId) const
{
	int32 N = 0;
	for (const FInventoryStack& S : Stacks)
	{
		if (S.ItemId == ItemId) N += S.Count;
	}
	return N;
}

float UInventoryComponent::GetTotalWeight() const
{
	float W = 0.f;
	for (const FInventoryStack& S : Stacks)
	{
		W += WeightOf(S.ItemId) * S.Count;
	}
	return W;
}

FName UInventoryComponent::PeekLatest(const TArray<FName>& Filter) const
{
	for (int32 i = Stacks.Num() - 1; i >= 0; --i)
	{
		if (Stacks[i].Count > 0 && (Filter.Num() == 0 || Filter.Contains(Stacks[i].ItemId)))
		{
			return Stacks[i].ItemId;
		}
	}
	return NAME_None;
}

bool UInventoryComponent::HasAll(const TArray<FResourceCost>& Costs) const
{
	for (const FResourceCost& C : Costs)
	{
		if (GetCount(C.ItemId) < C.Count) return false;
	}
	return true;
}

bool UInventoryComponent::ConsumeAll(const TArray<FResourceCost>& Costs)
{
	if (!HasAll(Costs)) return false;
	for (const FResourceCost& C : Costs)
	{
		RemoveItem(C.ItemId, C.Count);
	}
	return true;
}

FString UInventoryComponent::Describe() const
{
	TMap<FName, int32> Totals;
	for (const FInventoryStack& S : Stacks) Totals.FindOrAdd(S.ItemId) += S.Count;
	FString Out;
	for (const TPair<FName, int32>& P : Totals)
	{
		Out += FString::Printf(TEXT("%s %d  "), *P.Key.ToString(), P.Value);
	}
	return Out.IsEmpty() ? TEXT("(empty)") : Out;
}

void UInventoryComponent::SetStacks(const TArray<FInventoryStack>& NewStacks)
{
	Stacks = NewStacks;
	OnInventoryChanged.Broadcast();
}
