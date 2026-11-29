#include "World/FrontiersInstanceField.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "StaticMeshResources.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

AFrontiersInstanceField::AFrontiersInstanceField()
{
	PrimaryActorTick.bCanEverTick = false;
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	SetRootComponent(Root);
}

bool AFrontiersInstanceField::LoadCsv(const FString& InPath, TArray<FTransform>& Out)
{
	FString Path = InPath;
	if (FPaths::IsRelative(Path))
	{
		Path = FPaths::Combine(FPaths::ProjectDir(), Path);
	}
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *Path))
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField: cannot read %s"), *Path);
		return false;
	}
	Out.Reserve(Out.Num() + Lines.Num());
	TArray<FString> Cells;
	for (int32 i = 1; i < Lines.Num(); ++i) // skip header
	{
		Cells.Reset();
		Lines[i].ParseIntoArray(Cells, TEXT(","), true);
		if (Cells.Num() < 5)
		{
			continue;
		}
		const FVector Loc(FCString::Atof(*Cells[0]), FCString::Atof(*Cells[1]), FCString::Atof(*Cells[2]));
		const FRotator Rot(0.f, FCString::Atof(*Cells[3]), 0.f);
		const float S = FCString::Atof(*Cells[4]);
		Out.Emplace(Rot.Quaternion(), Loc, FVector(S));
	}
	return true;
}

int32 AFrontiersInstanceField::Rebuild()
{
	for (UHierarchicalInstancedStaticMeshComponent* H : Built)
	{
		if (H)
		{
			RemoveInstanceComponent(H);
			H->DestroyComponent();
		}
	}
	Built.Reset();

	// Clear zones: tagged actors' local boxes (grown by ClearMargin in X/Y), tested in each actor's local space.
	struct FZone { FTransform Xf; FBox Local; FBox2D World; };
	TArray<FZone> Zones;
	// A field that itself clears vegetation (e.g. the palisade ring) is never cleared by other buildings.
	if (UWorld* World = GetWorld(); World && !ClearTag.IsNone() && !ActorHasTag(ClearTag))
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* A = *It;
			if (A == this || !A->ActorHasTag(ClearTag))
			{
				continue;
			}
			// A tagged instance field (e.g. the palisade ring) clears under each of its instances, not its whole bounds.
			if (const AFrontiersInstanceField* F = Cast<AFrontiersInstanceField>(A))
			{
				for (const UHierarchicalInstancedStaticMeshComponent* H : F->Built)
				{
					if (!H || !H->GetStaticMesh())
					{
						continue;
					}
					const FBox MeshBox = H->GetStaticMesh()->GetBoundingBox();
					for (int32 i = 0; i < H->GetInstanceCount(); ++i)
					{
						FTransform T;
						H->GetInstanceTransform(i, T, /*bWorldSpace*/ true);
						const FVector S = T.GetScale3D().GetAbs();
						const FVector Grow(ClearMargin / FMath::Max(S.X, 0.01f), ClearMargin / FMath::Max(S.Y, 0.01f), 0.f);
						const FBox Local(MeshBox.Min - Grow, MeshBox.Max + Grow);
						const FBox WorldBox = Local.TransformBy(T);
						Zones.Add({T, Local, FBox2D(FVector2D(WorldBox.Min), FVector2D(WorldBox.Max))});
					}
				}
				continue;
			}
			FBox Local = A->CalculateComponentsBoundingBoxInLocalSpace(/*bNonColliding*/ true);
			if (!Local.IsValid)
			{
				continue;
			}
			const FVector S = A->GetActorScale3D().GetAbs();
			const FVector Grow(ClearMargin / FMath::Max(S.X, 0.01f), ClearMargin / FMath::Max(S.Y, 0.01f), 0.f);
			Local = FBox(Local.Min - Grow, Local.Max + Grow);
			const FBox WorldBox = Local.TransformBy(A->GetActorTransform());
			Zones.Add({A->GetActorTransform(), Local, FBox2D(FVector2D(WorldBox.Min), FVector2D(WorldBox.Max))});
		}
	}
	auto Cleared = [&Zones](const FVector& P)
	{
		const FVector2D P2(P);
		for (const FZone& Z : Zones)
		{
			if (!Z.World.IsInside(P2))
			{
				continue;
			}
			const FVector L = Z.Xf.InverseTransformPosition(P);
			if (L.X >= Z.Local.Min.X && L.X <= Z.Local.Max.X && L.Y >= Z.Local.Min.Y && L.Y <= Z.Local.Max.Y)
			{
				return true;
			}
		}
		return false;
	};
	int32 TotalCleared = 0;

	int32 Total = 0;
	for (const FFrontiersInstanceSet& Set : Sets)
	{
		if (!Set.Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("InstanceField: set %s has no mesh"), *Set.Name.ToString());
			continue;
		}
		TArray<FTransform> Xforms;
		if (!LoadCsv(Set.CsvPath, Xforms) || Xforms.Num() == 0)
		{
			continue;
		}
		// Split by distance: near instances may cast baked shadows, far ones never do.
		TArray<FTransform> Near, Far;
		const FVector2D Centre(GetActorLocation());
		const float R2 = FMath::Square(StaticShadowRadius);
		const int32 Before = Xforms.Num();
		if (Zones.Num() > 0)
		{
			Xforms.RemoveAll([&Cleared](const FTransform& X) { return Cleared(X.GetLocation()); });
		}
		TotalCleared += Before - Xforms.Num();
		for (const FTransform& X : Xforms)
		{
			(FVector2D::DistSquared(FVector2D(X.GetLocation()), Centre) <= R2 ? Near : Far).Add(X);
		}
		auto Make = [&](const TArray<FTransform>& List, bool bNear)
		{
			if (List.Num() == 0) return;
			const FName CompName = MakeUniqueObjectName(this, UHierarchicalInstancedStaticMeshComponent::StaticClass(),
				*FString::Printf(TEXT("HISM_%s_%s"), *Set.Name.ToString(), bNear ? TEXT("Near") : TEXT("Far")));
			UHierarchicalInstancedStaticMeshComponent* H = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, CompName, RF_Transactional);
			H->CreationMethod = EComponentCreationMethod::Instance;
			// Near: static, baked shadows, a tiny per-instance lightmap. Far: movable, so Lightmass ignores it entirely
			// and it is lit by the volumetric lightmap (ForceVolumetric is not honoured by instanced components:
			// the 2026-11-29 bake still gave them full lightmaps and ran >30 min).
			H->SetMobility(bNear ? EComponentMobility::Static : EComponentMobility::Movable);
			H->SetupAttachment(GetRootComponent());
			if (bNear)
			{
				H->bOverrideLightMapRes = true;
				H->OverriddenLightMapRes = NearLightmapRes;
			}
			H->SetStaticMesh(Set.Mesh);
			// Leaf size is MinVertsToSplitNode / LOD0 verts (engine); raise the cvar while this component builds its tree.
			const int32 PerLeaf = Set.InstancesPerLeaf > 0 ? Set.InstancesPerLeaf : (Set.bCollision ? TreeInstancesPerLeaf : 0);
			IConsoleVariable* SplitVar = IConsoleManager::Get().FindConsoleVariable(TEXT("foliage.MinVertsToSplitNode"));
			const int32 OldSplit = SplitVar ? SplitVar->GetInt() : 0;
			if (PerLeaf > 0 && SplitVar && Set.Mesh->GetRenderData() && Set.Mesh->GetRenderData()->LODResources.Num() > 0)
			{
				const int32 Verts = Set.Mesh->GetRenderData()->LODResources[0].GetNumVertices();
				SplitVar->Set(FMath::Max(OldSplit, Verts * PerLeaf), ECVF_SetByCode);
			}
			H->SetCullDistances(FMath::RoundToInt(Set.CullStart), FMath::RoundToInt(Set.CullEnd));
			H->SetCollisionEnabled(Set.bCollision ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
			if (Set.bCollision)
			{
				H->SetCollisionProfileName(TEXT("BlockAll"));
			}
			H->SetCanEverAffectNavigation(Set.bCollision);
			H->SetCastShadow(Set.bCastShadow && bNear);
			H->bAffectDistanceFieldLighting = false;
			AddInstanceComponent(H);
			H->RegisterComponent();
			H->AddInstances(List, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ true);
			H->BuildTreeIfOutdated(/*Async*/ false, /*ForceUpdate*/ true);
			if (SplitVar && SplitVar->GetInt() != OldSplit)
			{
				SplitVar->Set(OldSplit, ECVF_SetByCode);
			}
			Built.Add(H);
		};
		Make(Near, true);
		Make(Far, false);
		Total += Xforms.Num();
		UE_LOG(LogTemp, Log, TEXT("InstanceField: %s -> %d instances (%d near, %d far)"), *Set.Name.ToString(), Xforms.Num(), Near.Num(), Far.Num());

	}
	if (Zones.Num() > 0)
	{
		UE_LOG(LogTemp, Log, TEXT("InstanceField: %d clear zones removed %d instances"), Zones.Num(), TotalCleared);
	}
	return Total;
}

int32 AFrontiersInstanceField::GetInstanceCount() const
{
	int32 N = 0;
	for (const UHierarchicalInstancedStaticMeshComponent* H : Built)
	{
		N += H ? H->GetInstanceCount() : 0;
	}
	return N;
}
