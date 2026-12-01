#include "Construction/BuildableStructure.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/MeshComponent.h"
#include "Construction/DebrisPoolSubsystem.h"
#include "Inventory/InventoryComponent.h"
#include "Inventory/FrontiersItemActor.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/GrabbableComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/BoxComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "UObject/ConstructorHelpers.h"

ABuildableStructure::ABuildableStructure()
{
	PrimaryActorTick.bCanEverTick = false;

	Footprint = CreateDefaultSubobject<UBoxComponent>(TEXT("Footprint"));
	SetRootComponent(Footprint);
	Footprint->SetBoxExtent(FVector(80.f, 20.f, 120.f));
	Footprint->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	Footprint->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Footprint->SetGenerateOverlapEvents(false);
	Footprint->SetHiddenInGame(false);
	Footprint->ShapeColor = FColor(255, 200, 80);
	Footprint->SetLineThickness(1.5f);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Cyl.Succeeded()) DebrisMesh = Cyl.Object;

	DisplayName = FText::FromString(TEXT("Structure"));
}

void ABuildableStructure::BeginPlay()
{
	Super::BeginPlay();
	if (BuildState == EStructureState::Built && Health <= 0.f) Health = MaxHealth;
	LastStage = GetDamageStage();
	RefreshVisuals();
}

int32 ABuildableStructure::GetDamageStage() const
{
	if (BuildState != EStructureState::Built || MaxHealth <= 0.f) return 0;
	const float Frac = Health / MaxHealth;
	int32 Stage = 0;
	for (float T : StageThresholds)
	{
		if (Frac < T) ++Stage;
	}
	return Stage;
}

int32 ABuildableStructure::GetRemaining(FName ItemId) const
{
	int32 Need = 0, Have = 0;
	for (const FResourceCost& C : Cost) if (C.ItemId == ItemId) Need += C.Count;
	for (const FResourceCost& D : Delivered) if (D.ItemId == ItemId) Have += D.Count;
	return FMath::Max(0, Need - Have);
}

float ABuildableStructure::GetBuildProgress() const
{
	if (BuildState == EStructureState::Built) return 1.f;
	int32 Need = 0, Missing = 0;
	for (const FResourceCost& C : Cost)
	{
		Need += C.Count;
		Missing += GetRemaining(C.ItemId);
	}
	return Need > 0 ? 1.f - float(Missing) / float(Need) : 1.f;
}

int32 ABuildableStructure::DeliverItem(FName ItemId, int32 Count)
{
	if (bIsPreview || Count <= 0) return 0;

	if (BuildState == EStructureState::Blueprint)
	{
		const int32 Use = FMath::Min(Count, GetRemaining(ItemId));
		if (Use <= 0) return 0;
		bool bFound = false;
		for (FResourceCost& D : Delivered)
		{
			if (D.ItemId == ItemId) { D.Count += Use; bFound = true; break; }
		}
		if (!bFound)
		{
			FResourceCost NewEntry;
			NewEntry.ItemId = ItemId;
			NewEntry.Count = Use;
			Delivered.Add(NewEntry);
		}

		if (GetBuildProgress() >= 1.f - KINDA_SMALL_NUMBER) CompleteBuild();
		else RefreshVisuals();
		return Use;
	}

	// Built: the first cost item repairs.
	if (Cost.Num() > 0 && Cost[0].ItemId == ItemId && Health < MaxHealth)
	{
		const int32 Use = FMath::Min(Count, FMath::CeilToInt((MaxHealth - Health) / RepairPerItem));
		Health = FMath::Min(MaxHealth, Health + Use * RepairPerItem);
		LastStage = GetDamageStage();
		OnStageChanged.Broadcast(this, LastStage);
		RefreshVisuals();
		return Use;
	}
	return 0;
}

int32 ABuildableStructure::DeliverFromInventory(UInventoryComponent* Inventory)
{
	if (!Inventory) return 0;
	int32 Total = 0;
	TArray<FName> Ids;
	for (const FResourceCost& C : Cost) Ids.AddUnique(C.ItemId);
	for (const FName& Id : Ids)
	{
		const int32 Want = (BuildState == EStructureState::Blueprint) ? GetRemaining(Id)
			: (Health < MaxHealth && Cost.Num() > 0 && Cost[0].ItemId == Id ? FMath::CeilToInt((MaxHealth - Health) / RepairPerItem) : 0);
		const int32 Have = Inventory->GetCount(Id);
		const int32 Take = FMath::Min(Want, Have);
		if (Take <= 0) continue;
		const int32 Used = DeliverItem(Id, Take);
		Inventory->RemoveItem(Id, Used);
		Total += Used;
	}
	return Total;
}

bool ABuildableStructure::AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand)
{
	AFrontiersItemActor* Item = Cast<AFrontiersItemActor>(Released);
	if (!Item || bIsPreview) return false;
	const int32 Used = DeliverItem(Item->ItemId, Item->Count);
	if (Used <= 0) return false;
	Item->Count -= Used;
	if (Item->Count <= 0)
	{
		UGrabbableComponent::ReleaseAll(Item);
		Item->Destroy();
		return true;
	}
	return false;
}

void ABuildableStructure::CompleteBuild()
{
	BuildState = EStructureState::Built;
	Health = MaxHealth;
	LastStage = 0;
	Footprint->SetHiddenInGame(true);
	RefreshVisuals();
	OnStageChanged.Broadcast(this, 0);
}

float ABuildableStructure::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (bIsPreview || BuildState != EStructureState::Built || DamageAmount <= 0.f) return 0.f;
	if (DamageCauserTags.Num() > 0)
	{
		bool bOk = false;
		for (const FName& T : DamageCauserTags) if (DamageCauser && DamageCauser->ActorHasTag(T)) { bOk = true; break; }
		if (!bOk) return 0.f;
	}

	const float Applied = Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
	Health = FMath::Max(0.f, Health - DamageAmount);

	FVector Dir = FVector::UpVector;
	if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		Dir = static_cast<const FPointDamageEvent&>(DamageEvent).ShotDirection;
	}

	if (Health <= 0.f)
	{
		OnDestroyedByDamage(DamageCauser);
		return DamageAmount;
	}

	const int32 Stage = GetDamageStage();
	if (Stage != LastStage)
	{
		LastStage = Stage;
		SpawnDebrisBurst(3, Dir);
		OnStageChanged.Broadcast(this, Stage);
		RefreshVisuals();
	}
	return Applied > 0.f ? Applied : DamageAmount;
}

void ABuildableStructure::OnDestroyedByDamage(AActor* DamageCauser)
{
	SpawnDebrisBurst(6, FVector::UpVector);
	// Salvage: one of the main material drops where it stood.
	if (Cost.Num() > 0)
	{
		if (UFrontiersItemRegistry* Reg = UFrontiersItemRegistry::Get(this))
		{
			Reg->SpawnItemActor(Cost[0].ItemId, 1, FTransform(GetActorLocation() + FVector(0, 0, 40)));
		}
	}
	BuildState = EStructureState::Blueprint;
	Delivered.Reset();
	Health = 0.f;
	LastStage = 0;
	Footprint->SetHiddenInGame(false);
	OnStageChanged.Broadcast(this, -1);
	RefreshVisuals();
}

void ABuildableStructure::SpawnDebrisBurst(int32 Count, const FVector& Direction)
{
	UDebrisPoolSubsystem* Pool = GetWorld() ? GetWorld()->GetSubsystem<UDebrisPoolSubsystem>() : nullptr;
	if (!Pool || !DebrisMesh) return;
	const FBox Box = Footprint->Bounds.GetBox();
	for (int32 i = 0; i < Count; ++i)
	{
		const FVector P = FMath::RandPointInBox(Box);
		const FTransform Xf(FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), 0.f), P, FVector(0.08f, 0.08f, 0.35f));
		const FVector Impulse = (Direction.GetSafeNormal() + FMath::VRand() * 0.6f) * FMath::FRandRange(150.f, 350.f);
		Pool->SpawnDebris(DebrisMesh, Xf, Impulse, 6.f);
	}
}

void ABuildableStructure::SetPreview(bool bPreview, bool bValid)
{
	if (bIsPreview == bPreview && bPreviewValid == bValid && bPreview) return; // called every frame in build mode
	bIsPreview = bPreview;
	bPreviewValid = bValid;
	if (bPreview)
	{
		SetActorEnableCollision(false);
		Footprint->SetHiddenInGame(false);
		Footprint->ShapeColor = bValid ? FColor(80, 255, 120) : FColor(255, 60, 60);
		Footprint->MarkRenderStateDirty();
	}
	else
	{
		SetActorEnableCollision(true);
		Footprint->ShapeColor = FColor(255, 200, 80);
		Footprint->MarkRenderStateDirty();
	}
	RefreshVisuals();
	// neb 2026-11-30: "it popped open a build menu, but nothing showed up". The preview drew only the footprint's
	// debug lines; now every mesh of the preview shows as a see-through ghost, green-white when it can go there,
	// red when blocked (M_BuildGhost, made by setup_build_ghost.py; without it the meshes just show as they are).
	// The preview actor is destroyed when placed (a fresh actor is spawned), so nothing needs restoring.
	if (bPreview) ApplyGhost(bValid);
}

void ABuildableStructure::ApplyGhost(bool bValid)
{
	static TWeakObjectPtr<UMaterialInterface> GhostBase;
	if (!GhostBase.IsValid())
	{
		GhostBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Frontiers/Build/M_BuildGhost.M_BuildGhost"));
	}
	if (!GhostBase.IsValid()) return;
	if (!GhostMID) GhostMID = UMaterialInstanceDynamic::Create(GhostBase.Get(), this);
	GhostMID->SetVectorParameterValue(TEXT("Color"), bValid ? FLinearColor(0.55f, 1.f, 0.65f) : FLinearColor(1.f, 0.25f, 0.2f));
	TArray<UMeshComponent*> Meshes;
	GetComponents<UMeshComponent>(Meshes);
	for (UMeshComponent* M : Meshes)
	{
		for (int32 i = 0; i < FMath::Max(1, M->GetNumMaterials()); ++i) M->SetMaterial(i, GhostMID);
		M->SetCastShadow(false);
	}
}

void ABuildableStructure::RefreshVisuals()
{
	ReceiveRefreshVisuals(GetDamageStage(), GetBuildProgress());
}

void ABuildableStructure::PostRestoreFromSave()
{
	Footprint->SetHiddenInGame(BuildState == EStructureState::Built);
	LastStage = GetDamageStage();
	RefreshVisuals();
}

void ABuildableStructure::GetSnapPoints(TArray<FTransform>& Out) const
{
	TInlineComponentArray<USceneComponent*> Comps(this);
	for (const USceneComponent* C : Comps)
	{
		if (C->ComponentHasTag(FrontiersTags::Snap)) Out.Add(C->GetComponentTransform());
	}
}

FString ABuildableStructure::Describe() const
{
	FString S = DisplayName.ToString();
	if (BuildState == EStructureState::Blueprint)
	{
		for (const FResourceCost& C : Cost)
		{
			S += FString::Printf(TEXT("  %s %d/%d"), *C.ItemId.ToString(), C.Count - GetRemaining(C.ItemId), C.Count);
		}
	}
	else
	{
		S += FString::Printf(TEXT("  %.0f/%.0f"), Health, MaxHealth);
	}
	return S;
}
