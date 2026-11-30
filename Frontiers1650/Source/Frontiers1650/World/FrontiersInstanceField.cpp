#include "World/FrontiersInstanceField.h"
#include "World/FrontiersPickup.h"
#include "World/FrontiersPickupSubsystem.h"
#include "World/FrontiersTree.h"
#include "Core/FrontiersTypes.h"
#include "Engine/DamageEvents.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "FoliageType_InstancedStaticMesh.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "StaticMeshResources.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Compression.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/MemoryWriter.h"
#include "Engine/Level.h"
#include "Misc/PackageName.h"
#include "Misc/CoreMisc.h"

namespace
{
	/** Copies the looks of a set's Foliage Type onto the set (mesh, cull distances, shadow). */
	void ApplyFoliageType(FFrontiersInstanceSet& Set)
	{
		const UFoliageType_InstancedStaticMesh* FT = Set.FoliageType;
		if (!FT)
		{
			return;
		}
		if (UStaticMesh* M = FT->GetStaticMesh())
		{
			Set.Mesh = M;
		}
		if (FT->CullDistance.Max > 0)
		{
			Set.CullStart = float(FMath::Min(FT->CullDistance.Min, FT->CullDistance.Max));
			Set.CullEnd = float(FT->CullDistance.Max);
		}
		Set.bCastShadow = FT->CastShadow != 0;
	}
}

AFrontiersInstanceField::AFrontiersInstanceField()
{
	PrimaryActorTick.bCanEverTick = false;
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	SetRootComponent(Root);
	PickupClass = AFrontiersPickup::StaticClass();
	TreeClass = AFrontiersTree::StaticClass();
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
		FVector Scale(S);
		if (Cells.Num() >= 7) // optional per-axis stretch (leaf litter: no two patches the same outline)
		{
			Scale.X *= FCString::Atof(*Cells[5]);
			Scale.Y *= FCString::Atof(*Cells[6]);
		}
		Out.Emplace(Rot.Quaternion(), Loc, Scale);
	}
	return true;
}

int32 AFrontiersInstanceField::Rebuild()
{
	RemoveHismComponents();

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
	TArray<FCacheEntry> CacheOut;
	for (FFrontiersInstanceSet& Set : Sets)
	{
		ApplyFoliageType(Set);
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
		const FTransform ActorXf = GetActorTransform();
		for (int32 Pass = 0; Pass < 2; ++Pass)
		{
			const TArray<FTransform>& List = Pass == 0 ? Near : Far;
			if (List.Num() == 0)
			{
				continue;
			}
			MakeComponent(Set, List, Pass == 0, /*bWorldSpace*/ true);
			if (bInstancesFromCache)
			{
				FCacheEntry& E = CacheOut.AddDefaulted_GetRef();
				E.Set = Set.Name;
				E.bNear = Pass == 0;
				E.Xf.Reserve(List.Num());
				for (const FTransform& X : List)
				{
					E.Xf.Add(X.GetRelativeTransform(ActorXf));
				}
			}
		}
		Total += Xforms.Num();
		UE_LOG(LogTemp, Log, TEXT("InstanceField: %s -> %d instances (%d near, %d far)"), *Set.Name.ToString(), Xforms.Num(), Near.Num(), Far.Num());

	}
	if (Zones.Num() > 0)
	{
		UE_LOG(LogTemp, Log, TEXT("InstanceField: %d clear zones removed %d instances"), Zones.Num(), TotalCleared);
	}
	if (bInstancesFromCache)
	{
		WriteCache(CacheOut);
	}
	return Total;
}

UHierarchicalInstancedStaticMeshComponent* AFrontiersInstanceField::MakeComponent(const FFrontiersInstanceSet& Set,
	const TArray<FTransform>& List, bool bNear, bool bWorldSpace)
{
	if (List.Num() == 0) return nullptr;
	const FName CompName = MakeUniqueObjectName(this, UHierarchicalInstancedStaticMeshComponent::StaticClass(),
		*FString::Printf(TEXT("HISM_%s_%s"), *Set.Name.ToString(), bNear ? TEXT("Near") : TEXT("Far")));
	UHierarchicalInstancedStaticMeshComponent* H = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, CompName,
		bInstancesFromCache ? RF_Transient : RF_Transactional);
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
	if (const UFoliageType_InstancedStaticMesh* FT = Set.FoliageType)
	{
		for (int32 m = 0; m < FT->OverrideMaterials.Num(); ++m)
		{
			if (FT->OverrideMaterials[m])
			{
				H->SetMaterial(m, FT->OverrideMaterials[m]);
			}
		}
		H->bReceivesDecals = FT->bReceivesDecals != 0;
	}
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
	// Whole-component distance cull: a set split into map cells (gen_outer.py) skips every cell whose bounds are
	// farther than CullEnd, so it costs no draw and no GPU culling until the player is near. Island-wide sets
	// have bounds around the camp, so this never removes them.
	if (Set.CullEnd > 0.f)
	{
		H->SetCullDistance(Set.CullEnd);
	}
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
	H->AddInstances(List, /*bShouldReturnIndices*/ false, bWorldSpace);
	H->BuildTreeIfOutdated(/*Async*/ false, /*ForceUpdate*/ true);
	if (SplitVar && SplitVar->GetInt() != OldSplit)
	{
		SplitVar->Set(OldSplit, ECVF_SetByCode);
	}
	Built.Add(H);
	return H;
}

// ---------------------------------------------------------------------------------------------
// Instance cache: the components are transient and rebuilt at load from Content/Data/Instances/<CacheName>.f1si,
// so the ~650k island instances are not saved in the map (it had reached GitHub's 100 MB file limit).
// File: 'F1SI', version, raw size, compressed size, zlib( int32 entries; per entry: FString set, uint8 near,
// int32 n, n x (FVector3f location, FQuat4f rotation, FVector3f scale) in actor space ).
// ---------------------------------------------------------------------------------------------

namespace
{
	constexpr uint32 CacheMagic = 0x49533146; // "F1SI" little-endian
	constexpr int32 CacheVersion = 1;
}

FString AFrontiersInstanceField::GetCachePath() const
{
	return FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/Instances"), CacheName + TEXT(".f1si"));
}

bool AFrontiersInstanceField::WriteCache(const TArray<FCacheEntry>& Entries)
{
	if (CacheName.IsEmpty())
	{
		const ULevel* Level = GetLevel();
		const FString LevelName = Level && Level->GetOutermost() ? FPackageName::GetShortName(Level->GetOutermost()->GetName()) : TEXT("Level");
		CacheName = LevelName + TEXT("_") + GetName();
	}
	TArray<uint8> Raw;
	FMemoryWriter W(Raw);
	int32 Num = Entries.Num();
	W << Num;
	for (const FCacheEntry& E : Entries)
	{
		FString Name = E.Set.ToString();
		uint8 bNear = E.bNear ? 1 : 0;
		int32 N = E.Xf.Num();
		W << Name << bNear << N;
		for (const FTransform& X : E.Xf)
		{
			FVector3f L(X.GetLocation());
			FQuat4f Q(X.GetRotation());
			FVector3f S(X.GetScale3D());
			W << L << Q << S;
		}
	}
	int32 ZBytes = FCompression::CompressMemoryBound(NAME_Zlib, Raw.Num());
	TArray<uint8> File;
	const int32 Header = 16;
	File.SetNumUninitialized(Header + ZBytes);
	if (!FCompression::CompressMemory(NAME_Zlib, File.GetData() + Header, ZBytes, Raw.GetData(), Raw.Num()))
	{
		UE_LOG(LogTemp, Error, TEXT("InstanceField %s: cache compression failed"), *GetName());
		return false;
	}
	File.SetNum(Header + ZBytes);
	const int32 RawBytes = Raw.Num();
	FMemory::Memcpy(File.GetData() + 0, &CacheMagic, 4);
	FMemory::Memcpy(File.GetData() + 4, &CacheVersion, 4);
	FMemory::Memcpy(File.GetData() + 8, &RawBytes, 4);
	FMemory::Memcpy(File.GetData() + 12, &ZBytes, 4);
	const FString Path = GetCachePath();
	if (!FFileHelper::SaveArrayToFile(File, *Path))
	{
		UE_LOG(LogTemp, Error, TEXT("InstanceField %s: cannot write %s"), *GetName(), *Path);
		return false;
	}
	UE_LOG(LogTemp, Log, TEXT("InstanceField %s: cache %s (%d components, %.1f MB)"), *GetName(), *Path, Num, File.Num() / 1048576.f);
	return true;
}

int32 AFrontiersInstanceField::BuildFromCache()
{
	TArray<uint8> File;
	const FString Path = GetCachePath();
	if (CacheName.IsEmpty() || !FFileHelper::LoadFileToArray(File, *Path, FILEREAD_Silent) || File.Num() < 16)
	{
		return INDEX_NONE;
	}
	uint32 Magic = 0;
	int32 Version = 0, RawBytes = 0, ZBytes = 0;
	FMemory::Memcpy(&Magic, File.GetData() + 0, 4);
	FMemory::Memcpy(&Version, File.GetData() + 4, 4);
	FMemory::Memcpy(&RawBytes, File.GetData() + 8, 4);
	FMemory::Memcpy(&ZBytes, File.GetData() + 12, 4);
	if (Magic != CacheMagic || Version != CacheVersion || RawBytes <= 0 || ZBytes <= 0 || 16 + ZBytes > File.Num())
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: %s is not a valid cache"), *GetName(), *Path);
		return INDEX_NONE;
	}
	TArray<uint8> Raw;
	Raw.SetNumUninitialized(RawBytes);
	if (!FCompression::UncompressMemory(NAME_Zlib, Raw.GetData(), RawBytes, File.GetData() + 16, ZBytes))
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: %s failed to decompress"), *GetName(), *Path);
		return INDEX_NONE;
	}
	FMemoryReader R(Raw);
	int32 Num = 0;
	R << Num;
	int32 Total = 0;
	TArray<FTransform> List;
	for (int32 e = 0; e < Num && !R.IsError(); ++e)
	{
		FString Name;
		uint8 bNear = 0;
		int32 N = 0;
		R << Name << bNear << N;
		if (N < 0 || R.IsError())
		{
			break;
		}
		List.Reset(N);
		for (int32 i = 0; i < N; ++i)
		{
			FVector3f L;
			FQuat4f Q;
			FVector3f S;
			R << L << Q << S;
			List.Add(FTransform(FQuat(Q), FVector(L), FVector(S)));
		}
		FFrontiersInstanceSet* Set = Sets.FindByPredicate([&Name](const FFrontiersInstanceSet& X) { return X.Name.ToString() == Name; });
		if (!Set || !Set->Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: cache set %s has no matching set/mesh; skipped"), *GetName(), *Name);
			continue;
		}
		ApplyFoliageType(*Set);
		MakeComponent(*Set, List, bNear != 0, /*bWorldSpace*/ false);
		Total += N;
	}
	return Total;
}

void AFrontiersInstanceField::RemoveHismComponents()
{
	TArray<UHierarchicalInstancedStaticMeshComponent*> Old;
	GetComponents(Old);
	for (UHierarchicalInstancedStaticMeshComponent* H : Old)
	{
		if (H && H->GetName().StartsWith(TEXT("HISM_")))
		{
			RemoveInstanceComponent(H);
			H->DestroyComponent();
		}
	}
	Built.Reset();
}

int32 AFrontiersInstanceField::WriteCacheFromComponents()
{
	TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
	GetComponents(Comps);
	TArray<FCacheEntry> Entries;
	int32 Total = 0;
	for (UHierarchicalInstancedStaticMeshComponent* H : Comps)
	{
		if (!H || !H->GetName().StartsWith(TEXT("HISM_")) || !H->GetStaticMesh())
		{
			continue;
		}
		// HISM_<Set>_<Near|Far>[_N]: the longest set name that prefixes it and uses the same mesh
		const FString CName = H->GetName();
		const FFrontiersInstanceSet* Best = nullptr;
		for (const FFrontiersInstanceSet& S : Sets)
		{
			const FString Prefix = TEXT("HISM_") + S.Name.ToString() + TEXT("_");
			if (S.Mesh == H->GetStaticMesh() && CName.StartsWith(Prefix) && (!Best || S.Name.ToString().Len() > Best->Name.ToString().Len()))
			{
				Best = &S;
			}
		}
		if (!Best)
		{
			UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: %s matches no set; not cached"), *GetName(), *CName);
			continue;
		}
		FCacheEntry& E = Entries.AddDefaulted_GetRef();
		E.Set = Best->Name;
		E.bNear = H->Mobility == EComponentMobility::Static;
		const int32 N = H->GetInstanceCount();
		E.Xf.Reserve(N);
		for (int32 i = 0; i < N; ++i)
		{
			FTransform T;
			H->GetInstanceTransform(i, T, /*bWorldSpace*/ false);
			// instance transforms are component-relative; components sit at the actor origin (SetupAttachment, no offset)
			E.Xf.Add(T * H->GetRelativeTransform());
		}
		Total += N;
	}
	if (Entries.Num() == 0 || !WriteCache(Entries))
	{
		return 0;
	}
	bInstancesFromCache = true;
	// Swap the saved components for transient ones built from the file just written, so the next level save drops them.
	RemoveHismComponents();
	const int32 Rebuilt = BuildFromCache();
	UE_LOG(LogTemp, Log, TEXT("InstanceField %s: %d instances cached, %d rebuilt from the cache"), *GetName(), Total, Rebuilt);
	MarkPackageDirty();
	return Rebuilt;
}

void AFrontiersInstanceField::PostRegisterAllComponents()
{
	Super::PostRegisterAllComponents();
	if (IsTemplate() || !GetWorld() || IsRunningCookCommandlet())
	{
		return;
	}
	// Already built for this load (components re-register on every edit in the editor).
	if (Built.Num() > 0 && Built[0] && Built[0]->IsRegistered())
	{
		return;
	}
	if (bInstancesFromCache && !CacheName.IsEmpty() && FPaths::FileExists(GetCachePath()))
	{
		const double T0 = FPlatformTime::Seconds();
		RemoveHismComponents(); // stale copies saved in older maps, or duplicated into a PIE world
		const int32 N = BuildFromCache();
		UE_LOG(LogTemp, Log, TEXT("InstanceField %s: %d instances in %d components from cache (%.2f s)"), *GetName(), N, Built.Num(), FPlatformTime::Seconds() - T0);
		return;
	}
	// No cache (older map, or caching off): use the components saved in the map.
	TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
	GetComponents(Comps);
	for (UHierarchicalInstancedStaticMeshComponent* H : Comps)
	{
		if (H && H->GetName().StartsWith(TEXT("HISM_")))
		{
			Built.Add(H);
		}
	}
	if (bInstancesFromCache && Built.Num() > 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: no instance cache yet; using %d components saved in the map (run WriteCacheFromComponents)"), *GetName(), Built.Num());
	}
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

// ---------------------------------------------------------------------------------------------
// Pickups: instances of bPickup sets become AFrontiersPickup actors when a hand comes near
// ---------------------------------------------------------------------------------------------

void AFrontiersInstanceField::CachePickupComps()
{
	PickupComps.Reset();
	for (UHierarchicalInstancedStaticMeshComponent* H : Built)
	{
		if (!H || !H->GetStaticMesh())
		{
			continue;
		}
		for (int32 i = 0; i < Sets.Num(); ++i)
		{
			if ((Sets[i].bPickup || Sets[i].bChoppable) && Sets[i].Mesh == H->GetStaticMesh())
			{
				FPickupComp& PC = PickupComps.AddDefaulted_GetRef();
				PC.Comp = H;
				PC.SetIndex = i;
				if (Sets[i].bChoppable)
				{
					H->SetGenerateOverlapEvents(true); // the axe head finds trunks by overlap
				}
				break;
			}
		}
	}
}

void AFrontiersInstanceField::BeginPlay()
{
	Super::BeginPlay();
	CachePickupComps();
	if (PickupComps.ContainsByPredicate([this](const FPickupComp& PC) { return Sets.IsValidIndex(PC.SetIndex) && Sets[PC.SetIndex].bPickup; }))
	{
		if (UFrontiersPickupSubsystem* Sub = GetWorld()->GetSubsystem<UFrontiersPickupSubsystem>())
		{
			Sub->Register(this);
		}
	}
}

void AFrontiersInstanceField::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		if (UFrontiersPickupSubsystem* Sub = World->GetSubsystem<UFrontiersPickupSubsystem>())
		{
			Sub->Unregister(this);
		}
	}
	Super::EndPlay(EndPlayReason);
}

int32 AFrontiersInstanceField::WakePickupsNear(const FVector& Location, float Radius)
{
	UWorld* World = GetWorld();
	if (!World || !PickupClass)
	{
		return 0;
	}
	int32 Spawned = 0;
	for (const FPickupComp& PC : PickupComps)
	{
		UHierarchicalInstancedStaticMeshComponent* H = PC.Comp.Get();
		if (!H || !Sets.IsValidIndex(PC.SetIndex) || !Sets[PC.SetIndex].bPickup)
		{
			continue;
		}
		// Map-cell sets (gen_outer.py) have many components: skip the ones whose bounds are nowhere near the hand.
		if (FVector::DistSquared(Location, H->Bounds.Origin) > FMath::Square(H->Bounds.SphereRadius + Radius))
		{
			continue;
		}
		const TArray<int32> Hits = H->GetInstancesOverlappingSphere(Location, Radius, /*bSphereInWorldSpace*/ true);
		if (Hits.Num() == 0)
		{
			continue;
		}
		const FFrontiersInstanceSet& Set = Sets[PC.SetIndex];
		for (const int32 Idx : Hits)
		{
			FTransform Xf;
			if (!H->GetInstanceTransform(Idx, Xf, /*bWorldSpace*/ true))
			{
				continue;
			}
			AFrontiersPickup* Pickup = World->SpawnActorDeferred<AFrontiersPickup>(PickupClass, Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (!Pickup)
			{
				continue;
			}
			Pickup->InitFromInstance(Set.Mesh, Set.PickupFollowSpeed);
			Pickup->FinishSpawning(Xf);
			FFrontiersTakenInstance T;
			T.Set = Set.Name;
			T.Xf = Xf;
			Taken.Add(T);
			Applied.Add(T);
			++Spawned;
		}
		H->RemoveInstances(Hits); // removes highest index first, so the hit indices stay valid
	}
	return Spawned;
}

// ---------------------------------------------------------------------------------------------
// Chopping: an axe hit on a choppable instance becomes an AFrontiersTree
// ---------------------------------------------------------------------------------------------

float AFrontiersInstanceField::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	UWorld* World = GetWorld();
	if (!World || !TreeClass || !DamageCauser || !DamageCauser->ActorHasTag(FrontiersTags::Axe) || !DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		return 0.f;
	}
	const FPointDamageEvent& Point = static_cast<const FPointDamageEvent&>(DamageEvent);
	UHierarchicalInstancedStaticMeshComponent* Hit = Cast<UHierarchicalInstancedStaticMeshComponent>(Point.HitInfo.GetComponent());
	if (PickupComps.Num() == 0)
	{
		CachePickupComps();
	}
	const FPickupComp* Found = PickupComps.FindByPredicate([Hit](const FPickupComp& PC) { return PC.Comp.Get() == Hit; });
	if (!Hit || !Found || !Sets.IsValidIndex(Found->SetIndex) || !Sets[Found->SetIndex].bChoppable)
	{
		return 0.f;
	}
	const FFrontiersInstanceSet& Set = Sets[Found->SetIndex];
	// The overlapped instance (Item = body index), or else the nearest trunk to the impact.
	const FVector At = Point.HitInfo.ImpactPoint.IsNearlyZero() ? FVector(Point.HitInfo.Location) : FVector(Point.HitInfo.ImpactPoint);
	int32 Index = Point.HitInfo.Item;
	FTransform Xf;
	if (Index == INDEX_NONE || !Hit->GetInstanceTransform(Index, Xf, true))
	{
		Index = INDEX_NONE;
		float Best = TNumericLimits<float>::Max();
		for (const int32 I : Hit->GetInstancesOverlappingSphere(At, 250.f, true))
		{
			FTransform T;
			if (Hit->GetInstanceTransform(I, T, true))
			{
				const float D = FVector::DistSquared2D(T.GetLocation(), At);
				if (D < Best)
				{
					Best = D;
					Index = I;
					Xf = T;
				}
			}
		}
	}
	if (Index == INDEX_NONE)
	{
		return 0.f;
	}
	UStaticMesh* Branch = nullptr;
	UStaticMesh* Twig = nullptr;
	for (const FFrontiersInstanceSet& S : Sets)
	{
		if (!Branch && S.Name == TEXT("DeadfallBranch")) Branch = S.Mesh;
		if (!Twig && S.Name == TEXT("DeadfallTwigs")) Twig = S.Mesh;
	}
	AFrontiersTree* Tree = World->SpawnActorDeferred<AFrontiersTree>(TreeClass, Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Tree)
	{
		return 0.f;
	}
	Tree->InitFromInstance(Set.Mesh, Set.ChopHardness, Branch, Twig, PickupClass);
	Tree->FinishSpawning(Xf);
	Hit->RemoveInstance(Index);
	FFrontiersTakenInstance T;
	T.Set = Set.Name;
	T.Xf = Xf;
	Taken.Add(T);
	Applied.Add(T);
	return Tree->TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
}

static bool SameInstance(const FFrontiersTakenInstance& A, const FFrontiersTakenInstance& B)
{
	return A.Set == B.Set && FVector::DistSquared(A.Xf.GetLocation(), B.Xf.GetLocation()) < 4.f;
}

bool AFrontiersInstanceField::RemoveInstanceAt(const FFrontiersTakenInstance& T)
{
	for (const FPickupComp& PC : PickupComps)
	{
		UHierarchicalInstancedStaticMeshComponent* H = PC.Comp.Get();
		if (!H || !Sets.IsValidIndex(PC.SetIndex) || Sets[PC.SetIndex].Name != T.Set)
		{
			continue;
		}
		for (const int32 Idx : H->GetInstancesOverlappingSphere(T.Xf.GetLocation(), 2.f, true))
		{
			FTransform Xf;
			if (H->GetInstanceTransform(Idx, Xf, true) && FVector::DistSquared(Xf.GetLocation(), T.Xf.GetLocation()) < 4.f)
			{
				H->RemoveInstance(Idx);
				return true;
			}
		}
	}
	return false;
}

void AFrontiersInstanceField::RestoreInstance(const FFrontiersTakenInstance& T)
{
	// Back into the set's first component (near/far only differ in mobility and shadows, which pickups never cast).
	for (const FPickupComp& PC : PickupComps)
	{
		UHierarchicalInstancedStaticMeshComponent* H = PC.Comp.Get();
		if (H && Sets.IsValidIndex(PC.SetIndex) && Sets[PC.SetIndex].Name == T.Set)
		{
			H->AddInstance(T.Xf, /*bWorldSpace*/ true);
			return;
		}
	}
}

void AFrontiersInstanceField::PostRestoreFromSave()
{
	// Taken now holds the loaded list; Applied what this session removed. Make the components match the save.
	if (PickupComps.Num() == 0)
	{
		CachePickupComps();
	}
	for (const FFrontiersTakenInstance& A : Applied)
	{
		if (!Taken.ContainsByPredicate([&A](const FFrontiersTakenInstance& T) { return SameInstance(A, T); }))
		{
			RestoreInstance(A);
		}
	}
	int32 Missing = 0;
	for (const FFrontiersTakenInstance& T : Taken)
	{
		if (!Applied.ContainsByPredicate([&T](const FFrontiersTakenInstance& A) { return SameInstance(A, T); }) && !RemoveInstanceAt(T))
		{
			++Missing;
		}
	}
	Applied = Taken;
	if (Missing > 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField %s: %d saved pickups no longer match an instance (field rebuilt since the save?)"), *GetName(), Missing);
	}
}
