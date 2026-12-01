#include "Construction/ConstructionComponent.h"
#include "Engine/OverlapResult.h"
#include "Construction/BuildableStructure.h"
#include "Construction/PalisadeSection.h"
#include "Construction/BuildableMeshStructure.h"
#include "Inventory/InventoryComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"

UConstructionComponent::UConstructionComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	BuildableClasses.Add(APalisadeSection::StaticClass());
	BuildableClasses.Add(ABuildWoodpile::StaticClass());
	BuildableClasses.Add(ABuildDryingRack::StaticClass());
	BuildableClasses.Add(ABuildWorkbench::StaticClass());
	BuildableClasses.Add(ABuildSawhorse::StaticClass());
}

void UConstructionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	DestroyPreview();
	Super::EndPlay(EndPlayReason);
}

void UConstructionComponent::SetBuildMode(bool bEnable)
{
	if (bBuildMode == bEnable) return;
	bBuildMode = bEnable;
	SetComponentTickEnabled(bEnable);
	if (bEnable) SpawnPreview(); else DestroyPreview();
}

void UConstructionComponent::CycleSelection()
{
	if (BuildableClasses.Num() == 0) return;
	SelectedIndex = (SelectedIndex + 1) % BuildableClasses.Num();
	if (bBuildMode)
	{
		DestroyPreview();
		SpawnPreview();
	}
}

void UConstructionComponent::SpawnPreview()
{
	if (!BuildableClasses.IsValidIndex(SelectedIndex) || !BuildableClasses[SelectedIndex]) return;
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	P.ObjectFlags |= RF_Transient;
	Preview = GetWorld()->SpawnActor<ABuildableStructure>(BuildableClasses[SelectedIndex], FTransform::Identity, P);
	if (Preview)
	{
		Preview->SetPreview(true, false);
	}
}

void UConstructionComponent::DestroyPreview()
{
	if (Preview)
	{
		Preview->Destroy();
		Preview = nullptr;
	}
}

bool UConstructionComponent::TraceAim(FHitResult& OutGround, ABuildableStructure*& OutStructure) const
{
	OutStructure = nullptr;
	if (!AimSource) return false;
	const FVector Start = AimSource->GetComponentLocation();
	const FVector End = Start + AimSource->GetForwardVector() * MaxPlaceDistance;

	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersBuildAim), false, GetOwner());
	if (Preview) Params.AddIgnoredActor(Preview);

	// Existing structure outlines are query-only WorldDynamic boxes: find them with an object query.
	FHitResult StructHit;
	FCollisionObjectQueryParams Obj(ECC_WorldDynamic);
	if (GetWorld()->LineTraceSingleByObjectType(StructHit, Start, End, Obj, Params))
	{
		OutStructure = Cast<ABuildableStructure>(StructHit.GetActor());
	}
	return GetWorld()->LineTraceSingleByChannel(OutGround, Start, End, ECC_Visibility, Params);
}

bool UConstructionComponent::IsPlacementClear(const FTransform& Xf) const
{
	if (!Preview) return false;
	const FVector Extent = Preview->Footprint->GetUnscaledBoxExtent() * 0.9f;
	// Lift the test box slightly off the ground so terrain contact does not count.
	const FVector Centre = Xf.TransformPosition(FVector(0.f, 0.f, 10.f));
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersBuildClear), false, GetOwner());
	Params.AddIgnoredActor(Preview);
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	Obj.AddObjectTypesToQuery(ECC_Pawn);
	// Only real obstacles block: ground litter, grass, pickups (under ~50 cm) and whole terrain tiles / big shells
	// (over 40 m) are ignored, so a palisade can stand on a forest floor or a slope (it read "(blocked)" everywhere).
	TArray<FOverlapResult> Hits;
	GetWorld()->OverlapMultiByObjectType(Hits, Centre, Xf.GetRotation(), Obj, FCollisionShape::MakeBox(Extent - FVector(0, 0, 10.f)), Params);
	for (const FOverlapResult& H : Hits)
	{
		const UPrimitiveComponent* C = H.GetComponent();
		if (!C) continue;
		if (C->GetCollisionObjectType() == ECC_Pawn) return false;
		const float R = C->Bounds.SphereRadius;
		if (R > 50.f && R < 4000.f) return false;
	}
	return true;
}

void UConstructionComponent::UpdatePreview()
{
	if (!Preview) return;
	FHitResult Ground;
	ABuildableStructure* Struct = nullptr;
	const bool bGround = TraceAim(Ground, Struct);
	AimedStructure = Struct;

	if (Struct || !bGround || Ground.ImpactNormal.Z < 0.75f)
	{
		bPreviewValid = false;
		Preview->SetActorHiddenInGame(true);
		return;
	}
	Preview->SetActorHiddenInGame(false);

	// Grid + yaw snap. The footprint box is centred, so lift by its half height.
	const float HalfZ = Preview->Footprint->GetUnscaledBoxExtent().Z;
	FVector Loc = Ground.ImpactPoint;
	Loc.X = FMath::GridSnap(Loc.X, GridSize);
	Loc.Y = FMath::GridSnap(Loc.Y, GridSize);
	Loc.Z = Ground.ImpactPoint.Z + HalfZ;
	float Yaw = FMath::GridSnap(AimSource->GetComponentRotation().Yaw + 90.f, YawStep);
	FTransform Xf(FRotator(0.f, Yaw, 0.f), Loc);

	// Attachment snap: bring the closest pair of snap points together and adopt the neighbour's yaw.
	Preview->SetActorTransform(Xf);
	TArray<FTransform> Mine;
	Preview->GetSnapPoints(Mine);
	float BestDist = SnapRadius;
	FVector BestOffset = FVector::ZeroVector;
	float BestYaw = Yaw;
	bool bSnapped = false;
	for (TActorIterator<ABuildableStructure> It(GetWorld()); It; ++It)
	{
		ABuildableStructure* Other = *It;
		if (Other == Preview || Other->bIsPreview) continue;
		if (FVector::DistSquared(Other->GetActorLocation(), Loc) > FMath::Square(600.f)) continue;
		TArray<FTransform> Theirs;
		Other->GetSnapPoints(Theirs);
		for (const FTransform& A : Mine)
		{
			for (const FTransform& B : Theirs)
			{
				const float D = FVector::Dist(A.GetLocation(), B.GetLocation());
				if (D < BestDist)
				{
					BestDist = D;
					BestYaw = Other->GetActorRotation().Yaw;
					bSnapped = true;
					// Recompute offset after adopting the neighbour's yaw below.
					BestOffset = B.GetLocation();
				}
			}
		}
	}
	if (bSnapped)
	{
		Xf.SetRotation(FRotator(0.f, BestYaw, 0.f).Quaternion());
		Preview->SetActorTransform(Xf);
		Mine.Reset();
		Preview->GetSnapPoints(Mine);
		// Pick our point nearest to the target and translate onto it.
		FVector Nearest = Mine.Num() ? Mine[0].GetLocation() : Loc;
		for (const FTransform& A : Mine)
		{
			if (FVector::DistSquared(A.GetLocation(), BestOffset) < FVector::DistSquared(Nearest, BestOffset)) Nearest = A.GetLocation();
		}
		Xf.AddToTranslation(BestOffset - Nearest);
		Preview->SetActorTransform(Xf);
	}

	bPreviewValid = IsPlacementClear(Xf);
	Preview->SetPreview(true, bPreviewValid);
}

void UConstructionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	UpdatePreview();
}

void UConstructionComponent::HandleTrigger(UInventoryComponent* Inventory)
{
	if (ABuildableStructure* Target = AimedStructure.Get())
	{
		Target->DeliverFromInventory(Inventory);
		return;
	}
	if (!Preview || !bPreviewValid || !BuildableClasses.IsValidIndex(SelectedIndex)) return;

	const FTransform Xf = Preview->GetActorTransform();
	ABuildableStructure* Placed = GetWorld()->SpawnActorDeferred<ABuildableStructure>(BuildableClasses[SelectedIndex], Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Placed)
	{
		Placed->Tags.AddUnique(FrontiersTags::Dynamic);
		Placed->FinishSpawning(Xf);
		Placed->DeliverFromInventory(Inventory);
	}
}

FString UConstructionComponent::Describe(const UInventoryComponent* Inventory) const
{
	if (const ABuildableStructure* Target = AimedStructure.Get())
	{
		return Target->Describe();
	}
	if (Preview)
	{
		return Preview->Describe() + (bPreviewValid ? TEXT(" (trigger: place)") : TEXT(" (blocked)"));
	}
	return FString();
}
