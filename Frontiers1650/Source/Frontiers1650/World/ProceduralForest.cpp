#include "World/ProceduralForest.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/World.h"
#include "Math/RandomStream.h"
#include "UObject/ConstructorHelpers.h"

AProceduralForest::AProceduralForest()
{
	PrimaryActorTick.bCanEverTick = false;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	GetRootComponent()->SetMobility(EComponentMobility::Static);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sph(TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	auto MakeHISM = [this](const TCHAR* Name, UStaticMesh* Mesh, bool bCollide) -> UHierarchicalInstancedStaticMeshComponent*
	{
		UHierarchicalInstancedStaticMeshComponent* H = CreateDefaultSubobject<UHierarchicalInstancedStaticMeshComponent>(Name);
		H->SetupAttachment(GetRootComponent());
		H->SetMobility(EComponentMobility::Static);
		if (Mesh) H->SetStaticMesh(Mesh);
		H->SetCollisionEnabled(bCollide ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		if (bCollide) H->SetCollisionProfileName(TEXT("BlockAll"));
		H->SetCanEverAffectNavigation(bCollide);
		H->bAffectDistanceFieldLighting = false;
		H->SetCastShadow(bCollide); // only trunks cast (baked) shadows; crowns are lit but not shadowing on mobile
		return H;
	};
	Trunks = MakeHISM(TEXT("Trunks"), Cyl.Succeeded() ? Cyl.Object : nullptr, true);
	ConiferCrowns = MakeHISM(TEXT("ConiferCrowns"), Cone.Succeeded() ? Cone.Object : nullptr, false);
	BroadleafCrowns = MakeHISM(TEXT("BroadleafCrowns"), Sph.Succeeded() ? Sph.Object : nullptr, false);
	Undergrowth = MakeHISM(TEXT("Undergrowth"), Sph.Succeeded() ? Sph.Object : nullptr, false);
	Undergrowth->SetCastShadow(false);
}

void AProceduralForest::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Regenerate();
}

int32 AProceduralForest::GetTreeCount() const
{
	return Trunks ? Trunks->GetInstanceCount() : 0;
}

bool AProceduralForest::IsExcluded(const FVector2D& P) const
{
	for (const FVector& E : Exclusions)
	{
		if (FVector2D::DistSquared(P, FVector2D(E.X, E.Y)) < FMath::Square(E.Z)) return true;
	}
	if (CorridorHalfWidth > 0.f)
	{
		const FVector Closest = FMath::ClosestPointOnSegment(FVector(P, 0.f), FVector(CorridorStart.X, CorridorStart.Y, 0.f), FVector(CorridorEnd.X, CorridorEnd.Y, 0.f));
		if (FVector2D::Distance(P, FVector2D(Closest.X, Closest.Y)) < CorridorHalfWidth) return true;
	}
	return false;
}

float AProceduralForest::GroundZ(const FVector2D& P) const
{
	const float Base = GetActorLocation().Z;
	UWorld* World = GetWorld();
	if (!bProjectToGround || !World) return Base;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ForestGround), false, this);
	const FVector Top(P.X, P.Y, Base + 20000.f);
	const FVector Bottom(P.X, P.Y, Base - 20000.f);
	if (World->LineTraceSingleByChannel(Hit, Top, Bottom, ECC_WorldStatic, Params))
	{
		return Hit.ImpactPoint.Z;
	}
	return Base;
}

void AProceduralForest::Regenerate()
{
	if (!Trunks) return;
	Trunks->ClearInstances();
	ConiferCrowns->ClearInstances();
	BroadleafCrowns->ClearInstances();
	Undergrowth->ClearInstances();

	FRandomStream R(Seed);
	const FVector Origin = GetActorLocation();
	const float Half = AreaSize * 0.5f;
	const int32 Cells = FMath::Max(1, FMath::FloorToInt(AreaSize / TreeSpacing));

	// Jittered grid: even coverage without the regimented look, deterministic per seed.
	for (int32 gx = 0; gx < Cells; ++gx)
	{
		for (int32 gy = 0; gy < Cells; ++gy)
		{
			const FVector2D Local(-Half + (gx + R.FRandRange(0.1f, 0.9f)) * TreeSpacing, -Half + (gy + R.FRandRange(0.1f, 0.9f)) * TreeSpacing);
			const float DistFromCentre = Local.Size();
			if (DistFromCentre < ClearingRadius) continue;

			// Thin the edge so the clearing grades into the woods instead of a hard wall of trunks.
			const float EdgeT = FMath::Clamp((DistFromCentre - ClearingRadius) / FMath::Max(1.f, EdgeFalloff), 0.f, 1.f);
			if (R.FRand() > FMath::Lerp(0.25f, 0.9f, EdgeT)) continue;

			const FVector2D World2D(Origin.X + Local.X, Origin.Y + Local.Y);
			if (IsExcluded(World2D)) continue;

			const float Z = GroundZ(World2D);
			const bool bConifer = R.FRand() < ConiferFraction;
			const float Height = bConifer ? R.FRandRange(1600.f, 2600.f) : R.FRandRange(1400.f, 2200.f);
			const float Diameter = R.FRandRange(30.f, 70.f);
			const float Yaw = R.FRandRange(0.f, 360.f);

			// Basic cylinder: 100 cm tall, pivot at centre.
			const float TrunkLen = bConifer ? Height * 0.85f : Height * 0.6f;
			Trunks->AddInstance(FTransform(FRotator(0.f, Yaw, 0.f), FVector(World2D, Z + TrunkLen * 0.5f), FVector(Diameter / 100.f, Diameter / 100.f, TrunkLen / 100.f)), true);

			if (bConifer)
			{
				// Basic cone: 100 cm tall, base radius 50, pivot at centre.
				const float CrownH = Height * 0.75f;
				const float CrownW = R.FRandRange(450.f, 700.f);
				ConiferCrowns->AddInstance(FTransform(FRotator(0.f, Yaw, 0.f), FVector(World2D, Z + Height - CrownH * 0.5f), FVector(CrownW / 100.f, CrownW / 100.f, CrownH / 100.f)), true);
			}
			else
			{
				const float CrownW = R.FRandRange(700.f, 1100.f);
				const float CrownH = CrownW * R.FRandRange(0.6f, 0.8f);
				BroadleafCrowns->AddInstance(FTransform(FRotator(0.f, Yaw, 0.f), FVector(World2D, Z + Height - CrownH * 0.45f), FVector(CrownW / 100.f, CrownW / 100.f, CrownH / 100.f)), true);
			}

			for (int32 u = 0; u < UndergrowthPerTree; ++u)
			{
				const FVector2D Off = FVector2D(R.FRandRange(-250.f, 250.f), R.FRandRange(-250.f, 250.f));
				const FVector2D UP = World2D + Off;
				if (IsExcluded(UP)) continue;
				const float S = R.FRandRange(60.f, 140.f);
				Undergrowth->AddInstance(FTransform(FRotator(0.f, R.FRandRange(0.f, 360.f), 0.f), FVector(UP, GroundZ(UP) + S * 0.3f), FVector(S / 100.f, S / 100.f, S * 0.6f / 100.f)), true);
			}
		}
	}

	const int32 TS = FMath::RoundToInt(TreeCullStart), TE = FMath::RoundToInt(TreeCullEnd);
	Trunks->SetCullDistances(TS, TE);
	ConiferCrowns->SetCullDistances(TS, TE);
	BroadleafCrowns->SetCullDistances(TS, TE);
	Undergrowth->SetCullDistances(FMath::RoundToInt(UndergrowthCullStart), FMath::RoundToInt(UndergrowthCullEnd));
}
