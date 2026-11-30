#include "World/FrontiersTree.h"
#include "World/FrontiersPickup.h"
#include "Interaction/GrabbableComponent.h"
#include "Core/FrontiersTypes.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "KismetProceduralMeshLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraFunctionLibrary.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundBase.h"

// ---------------------------------------------------------------------------------------------
// Trunk measuring and proc-mesh helpers
// ---------------------------------------------------------------------------------------------

float FFrontiersTrunkShape::RadiusAt(float Z) const
{
	const float T = FMath::Clamp((Z - BaseZ) / FMath::Max(TopZ - BaseZ, 1.f), 0.f, 1.f);
	return Radius * (1.f - 0.55f * T);
}

FFrontiersTrunkShape FrontiersChop::MeasureTrunk(const UProceduralMeshComponent* Proc)
{
	FFrontiersTrunkShape S;
	if (!Proc)
	{
		return S;
	}
	TArray<FVector3f> P;
	UProceduralMeshComponent* Mutable = const_cast<UProceduralMeshComponent*>(Proc);
	for (int32 i = 0; i < Proc->GetNumSections(); ++i)
	{
		if (const FProcMeshSection* Sec = Mutable->GetProcMeshSection(i))
		{
			for (const FProcMeshVertex& V : Sec->ProcVertexBuffer)
			{
				P.Add(FVector3f(V.Position));
			}
		}
	}
	if (P.Num() < 16)
	{
		S.TopZ = S.BaseZ; // invalid
		return S;
	}
	float Lo = TNumericLimits<float>::Max(), Hi = -TNumericLimits<float>::Max();
	for (const FVector3f& V : P)
	{
		Lo = FMath::Min(Lo, V.Z);
		Hi = FMath::Max(Hi, V.Z);
	}
	S.BaseZ = Lo;
	S.TopZ = Hi;
	const float H = Hi - Lo;
	// Trunk radius: low percentile of the radial distance in a band just above the ground (leaf cards and roots spread
	// wider, so the median would overestimate).
	TArray<float> R;
	for (float Band = FMath::Min(160.f, 0.2f * H); R.Num() < 8 && Band < H; Band *= 1.6f)
	{
		R.Reset();
		for (const FVector3f& V : P)
		{
			if (V.Z > Lo + 20.f && V.Z < Lo + 20.f + Band)
			{
				R.Add(FVector2f(V.X, V.Y).Size());
			}
		}
	}
	if (R.Num() > 0)
	{
		R.Sort();
		S.Radius = FMath::Clamp(R[R.Num() * 3 / 10], 4.f, 120.f);
	}
	// Crown: the first 50 cm band (above 1.5 m) with a real share of vertices far from the trunk.
	const float Far = 3.f * S.Radius + 40.f;
	const int32 Need = FMath::Max(12, P.Num() / 100);
	S.CrownZ = Lo + 0.45f * H;
	for (float Z = Lo + 150.f; Z < Hi - 50.f; Z += 50.f)
	{
		int32 N = 0;
		for (const FVector3f& V : P)
		{
			if (V.Z >= Z && V.Z < Z + 50.f && FVector2f(V.X, V.Y).Size() > Far)
			{
				++N;
			}
		}
		if (N >= Need)
		{
			S.CrownZ = Z;
			break;
		}
	}
	S.CrownZ = FMath::Clamp(S.CrownZ, Lo + 150.f, FMath::Max(Lo + 150.f, Hi - 50.f));
	S.Crown = FBox(ForceInit);
	for (const FVector3f& V : P)
	{
		if (V.Z >= S.CrownZ)
		{
			S.Crown += FVector(V);
		}
	}
	return S;
}

TArray<FVector> FrontiersChop::CylinderHull(const FFrontiersTrunkShape& Shape, float Z0, float Z1, float Scale)
{
	TArray<FVector> Out;
	constexpr int32 Sides = 12;
	for (const float Z : { Z0, Z1 })
	{
		const float Rad = Shape.RadiusAt(Z) * Scale;
		for (int32 i = 0; i < Sides; ++i)
		{
			const float A = 2.f * PI * i / Sides;
			Out.Add(FVector(FMath::Cos(A) * Rad, FMath::Sin(A) * Rad, Z));
		}
	}
	return Out;
}

void FrontiersChop::CopySections(const UProceduralMeshComponent* From, UProceduralMeshComponent* To)
{
	if (!From || !To)
	{
		return;
	}
	UProceduralMeshComponent* Src = const_cast<UProceduralMeshComponent*>(From);
	To->ClearAllMeshSections();
	for (int32 i = 0; i < From->GetNumSections(); ++i)
	{
		if (const FProcMeshSection* Sec = Src->GetProcMeshSection(i))
		{
			To->SetProcMeshSection(i, *Sec);
			To->SetMaterial(i, From->GetMaterial(i));
		}
	}
}

static void SetHull(UProceduralMeshComponent* C, const TArray<TArray<FVector>>& Hulls)
{
	C->bUseComplexAsSimpleCollision = false;
	C->ClearCollisionConvexMeshes();
	for (const TArray<FVector>& H : Hulls)
	{
		C->AddCollisionConvexMesh(H);
	}
}

static float LogMassKg(const FFrontiersTrunkShape& S, float Z0, float Z1, float Scale)
{
	const float Rm = 0.01f * Scale * 0.5f * (S.RadiusAt(Z0) + S.RadiusAt(Z1));
	const float Lm = 0.01f * Scale * FMath::Abs(Z1 - Z0);
	return FMath::Clamp(FrontiersChop::WoodDensity * PI * Rm * Rm * Lm, 2.f, 6000.f);
}

static bool IsAxe(const AActor* Causer)
{
	return Causer && Causer->ActorHasTag(FrontiersTags::Axe);
}

static void HitOf(FDamageEvent const& E, const AActor* Self, FVector& Loc, FVector& Normal, FVector& Dir)
{
	Loc = Self->GetActorLocation();
	Normal = FVector::UpVector;
	Dir = FVector::ForwardVector;
	if (E.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& P = static_cast<const FPointDamageEvent&>(E);
		Loc = P.HitInfo.ImpactPoint.IsNearlyZero() ? FVector(P.HitInfo.Location) : FVector(P.HitInfo.ImpactPoint);
		Normal = P.HitInfo.ImpactNormal.IsNearlyZero() ? -P.ShotDirection : FVector(P.HitInfo.ImpactNormal);
		Dir = P.ShotDirection;
	}
}

// ---------------------------------------------------------------------------------------------
// AFrontiersTree
// ---------------------------------------------------------------------------------------------

AFrontiersTree::AFrontiersTree()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	Standing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Standing"));
	SetRootComponent(Standing);
	Standing->SetCollisionProfileName(TEXT("BlockAll"));
	Standing->SetGenerateOverlapEvents(true);
	Standing->SetMobility(EComponentMobility::Movable);
	PickupClass = AFrontiersPickup::StaticClass();
	LogPieceClass = AFrontiersLogPiece::StaticClass();
}

void AFrontiersTree::InitFromInstance(UStaticMesh* InMesh, float InHardness, UStaticMesh* InBranch, UStaticMesh* InTwig,
	TSubclassOf<AFrontiersPickup> InPickupClass)
{
	TreeMesh = InMesh;
	Hardness = InHardness > 0.f ? InHardness : Hardness;
	if (InBranch) BranchMesh = InBranch;
	if (InTwig) TwigMesh = InTwig;
	if (InPickupClass) PickupClass = InPickupClass;
	Tags.AddUnique(FrontiersTags::Dynamic);
	ApplyMesh();
}

void AFrontiersTree::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMesh();
}

void AFrontiersTree::BeginPlay()
{
	Super::BeginPlay();
	ApplyMesh();
	if (bFelled)
	{
		CutAtNotch(/*bKeepTrunk*/ false);
	}
}

void AFrontiersTree::ApplyMesh()
{
	if (TreeMesh && Standing->GetStaticMesh() != TreeMesh)
	{
		Standing->SetStaticMesh(TreeMesh);
	}
}

void AFrontiersTree::EnsureShape()
{
	if (bShapeKnown)
	{
		return;
	}
	bShapeKnown = true;
	if (!Trunk)
	{
		Trunk = NewObject<UProceduralMeshComponent>(this, MakeUniqueObjectName(this, UProceduralMeshComponent::StaticClass(), TEXT("Trunk")));
		Trunk->SetupAttachment(Standing);
		Trunk->RegisterComponent();
		Trunk->SetVisibility(false);
		Trunk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Trunk->bUseAsyncCooking = true;
		UKismetProceduralMeshLibrary::CopyProceduralMeshFromStaticMeshComponent(Standing, 0, Trunk, /*bCreateCollision*/ false);
	}
	Shape = FrontiersChop::MeasureTrunk(Trunk);
	if (!Shape.IsValid())
	{
		// No CPU access to the mesh (cooked build without Allow CPU Access): estimate from the bounds; the tree still
		// falls, but as a whole mesh, without slicing.
		const FBox B = TreeMesh ? TreeMesh->GetBoundingBox() : FBox(FVector(-50, -50, 0), FVector(50, 50, 1000));
		Shape.BaseZ = B.Min.Z;
		Shape.TopZ = B.Max.Z;
		Shape.Radius = FMath::Clamp(0.035f * FMath::Max(B.GetExtent().X, B.GetExtent().Y) * 2.f, 8.f, 60.f);
		Shape.CrownZ = B.Min.Z + 0.45f * (B.Max.Z - B.Min.Z);
		Shape.Crown = FBox(FVector(B.Min.X, B.Min.Y, Shape.CrownZ), B.Max);
	}
}

float AFrontiersTree::FellHealth() const
{
	const float Scale = GetActorScale3D().X;
	return (HealthBase + HealthPerSize * FMath::Pow(Shape.Radius * Scale / 15.f, 1.5f)) * Hardness;
}

float AFrontiersTree::GetChopProgress() const
{
	return bFelled ? 1.f : (bShapeKnown ? FMath::Clamp(ChopDamage / FMath::Max(FellHealth(), 1.f), 0.f, 1.f) : 0.f);
}

void AFrontiersTree::PlayAt(USoundBase* Sound, const FVector& At, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, FMath::FRandRange(0.94f, 1.06f));
	}
}

void AFrontiersTree::FxAt(UNiagaraSystem* Fx, const FVector& At, const FVector& Normal) const
{
	if (Fx)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), Fx, At, Normal.Rotation());
	}
}

float AFrontiersTree::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (!IsAxe(DamageCauser) || DamageAmount <= 0.f || bFalling)
	{
		return 0.f;
	}
	FVector Loc, Normal, Dir;
	HitOf(DamageEvent, this, Loc, Normal, Dir);
	EnsureShape();
	if (bFelled)
	{
		ChopFelled(Loc, DamageAmount);
		return DamageAmount;
	}
	const FVector L = Standing->GetComponentTransform().InverseTransformPosition(Loc);
	const float R = FVector2D(L.X, L.Y).Size();
	if (R > Shape.RadiusAt(L.Z) + 35.f || L.Z > Shape.CrownZ)
	{
		// Swinging into the leaves or a branch: a rustle, no progress.
		FxAt(LeavesFX, Loc, Normal);
		OnChopHit(Loc, Normal, GetChopProgress(), false);
		return 0.f;
	}
	if (NotchZ < 0.f)
	{
		NotchZ = FMath::Clamp(L.Z, Shape.BaseZ + 25.f, Shape.BaseZ + 140.f);
	}
	const float Off = FMath::Abs(L.Z - NotchZ);
	const float Eff = Off < 30.f ? 1.f : (Off < 60.f ? 0.4f : 0.15f);
	ChopDamage += DamageAmount * Eff;
	if (ChopSounds.Num() > 0)
	{
		PlayAt(ChopSounds[FMath::RandRange(0, ChopSounds.Num() - 1)], Loc);
	}
	FxAt(ChipsFX, Loc, Normal);
	const float Progress = GetChopProgress();
	if (!bCreaked && Progress > 0.7f)
	{
		bCreaked = true;
		PlayAt(CreakSound, Standing->GetComponentTransform().TransformPosition(FVector(0, 0, NotchZ + 200.f)));
	}
	OnChopHit(Loc, Normal, Progress, false);
	if (Progress >= 1.f)
	{
		BeginFall(DamageCauser ? DamageCauser->GetActorLocation() : Loc - Dir * 100.f);
	}
	return DamageAmount * Eff;
}

bool AFrontiersTree::CutAtNotch(bool bKeepTrunk)
{
	EnsureShape();
	if (NotchZ < 0.f)
	{
		NotchZ = Shape.BaseZ + 60.f;
	}
	if (!Trunk || Trunk->GetNumSections() == 0)
	{
		return false;
	}
	const FTransform& Xf = Trunk->GetComponentTransform();
	const FVector PlanePos = Xf.TransformPosition(FVector(0.f, 0.f, NotchZ));
	const FVector Up = Xf.TransformVectorNoScale(FVector::UpVector);
	UProceduralMeshComponent* Other = nullptr;
	UKismetProceduralMeshLibrary::SliceProceduralMesh(Trunk, PlanePos, Up, /*bCreateOtherHalf*/ true, Other,
		EProcMeshSliceCapOption::CreateNewSectionForCap, CutMaterial ? CutMaterial.Get() : Trunk->GetMaterial(0));
	if (!Other)
	{
		return false;
	}
	// The kept half is on the side the normal points to (above); make sure, whatever the engine version does.
	if (Other->Bounds.Origin.Z > Trunk->Bounds.Origin.Z)
	{
		UProceduralMeshComponent* Upper = Other;
		Other = Trunk.Get();
		Trunk = Upper;
	}
	Stump = Other;
	Stump->SetVisibility(true);
	SetHull(Stump, { FrontiersChop::CylinderHull(Shape, Shape.BaseZ - 15.f, NotchZ, 1.05f) });
	Stump->SetCollisionProfileName(TEXT("BlockAll"));
	Stump->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Standing->SetVisibility(false);
	Standing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (!bKeepTrunk)
	{
		Trunk->DestroyComponent();
		Trunk = nullptr;
		return true;
	}
	Trunk->SetVisibility(true);
	TArray<TArray<FVector>> Hulls;
	Hulls.Add(FrontiersChop::CylinderHull(Shape, NotchZ, FMath::Lerp(Shape.CrownZ, Shape.TopZ, 0.5f)));
	if (Shape.Crown.IsValid)
	{
		// The crown as a squashed box: enough for it to rest on the ground instead of sinking in.
		const FVector C = Shape.Crown.GetCenter();
		const FVector E = Shape.Crown.GetExtent() * FVector(0.6f, 0.6f, 0.8f);
		Hulls.Add(TArray<FVector>{ C + FVector(-E.X, -E.Y, -E.Z), C + FVector(E.X, -E.Y, -E.Z), C + FVector(-E.X, E.Y, -E.Z), C + FVector(E.X, E.Y, -E.Z),
			C + FVector(-E.X, -E.Y, E.Z), C + FVector(E.X, -E.Y, E.Z), C + FVector(-E.X, E.Y, E.Z), C + FVector(E.X, E.Y, E.Z) });
	}
	SetHull(Trunk, Hulls);
	Trunk->SetCollisionProfileName(TEXT("PhysicsActor"));
	Trunk->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	return true;
}

void AFrontiersTree::BeginFall(const FVector& AwayFrom)
{
	const FVector Base = Standing->GetComponentTransform().TransformPosition(FVector(0.f, 0.f, NotchZ));
	FVector Dir = Base - AwayFrom;
	Dir.Z = 0.f;
	Dir = Dir.GetSafeNormal();
	if (Dir.IsNearlyZero()) Dir = FVector::ForwardVector;
	// A little randomness, like a real cut that isn't perfectly square.
	Dir = Dir.RotateAngleAxis(FMath::FRandRange(-18.f, 18.f), FVector::UpVector);
	FallDir = Dir;
	bFelled = true;
	if (!CutAtNotch(/*bKeepTrunk*/ true))
	{
		// No CPU access to the mesh: topple the whole tree instead (no stump, no limbing).
		Trunk = nullptr;
	}
	PlayAt(FallSound, Base + FVector(0, 0, 300.f));
	OnFelled(FallDir);
	const float Scale = GetActorScale3D().X;
	Pivot = Base + FallDir * Shape.Radius * Scale;
	FallAxis = FVector::CrossProduct(FVector::UpVector, FallDir).GetSafeNormal();
	FallAngle = FMath::DegreesToRadians(2.f);
	FallRate = 0.f;
	if (Trunk)
	{
		TrunkStart = Trunk->GetComponentTransform();
		Trunk->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore); // never knock the player around mid-fall
		Trunk->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	}
	else
	{
		TrunkStart = Standing->GetComponentTransform();
		Standing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	bFalling = true;
	SetActorTickEnabled(true);
}

void AFrontiersTree::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bFalling)
	{
		SetActorTickEnabled(false);
		return;
	}
	USceneComponent* Moving = Trunk ? static_cast<USceneComponent*>(Trunk.Get()) : static_cast<USceneComponent*>(Standing.Get());
	const float Scale = GetActorScale3D().X;
	// A pole pivoting at its base: angular acceleration 3g/(2L) sin(theta).
	const float Len = FMath::Max((Shape.TopZ - NotchZ) * Scale, 200.f);
	const float Dt = FMath::Min(DeltaSeconds, 1.f / 30.f);
	FallRate += 1.5f * 980.f / Len * FMath::Sin(FallAngle) * Dt;
	const float PrevAngle = FallAngle;
	FallAngle = FMath::Min(FallAngle + FallRate * Dt, FMath::DegreesToRadians(89.f));
	auto Pose = [this](float A)
	{
		const FQuat Q(FallAxis, A);
		return FTransform(Q * TrunkStart.GetRotation(), Pivot + Q.RotateVector(TrunkStart.GetLocation() - Pivot), TrunkStart.GetScale3D());
	};
	const FTransform Prev = Pose(PrevAngle);
	const FTransform Now = Pose(FallAngle);
	Moving->SetWorldTransform(Now, false, nullptr, ETeleportType::TeleportPhysics);

	// Contact: sweep the mid-trunk and the tip from the last pose to this one.
	FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersTreeFall), false, this);
	FHitResult Hit;
	bool bHit = false;
	FVector Tip = Now.TransformPosition(FVector(0.f, 0.f, Shape.TopZ * 0.9f));
	for (const float F : { 0.5f, 0.9f })
	{
		const FVector Local(0.f, 0.f, FMath::Lerp(NotchZ, Shape.TopZ, F));
		if (GetWorld()->LineTraceSingleByChannel(Hit, Prev.TransformPosition(Local), Now.TransformPosition(Local), ECC_WorldStatic, Q))
		{
			bHit = true;
			Tip = Hit.ImpactPoint;
			break;
		}
	}
	if (bHit || FallAngle >= FMath::DegreesToRadians(88.9f))
	{
		Land(Tip);
	}
}

void AFrontiersTree::Land(const FVector& Tip)
{
	bFalling = false;
	SetActorTickEnabled(false);
	PlayAt(ImpactSound, Tip, 1.f);
	FxAt(LeavesFX, Shape.Crown.IsValid && Trunk ? Trunk->GetComponentTransform().TransformPosition(Shape.Crown.GetCenter()) : Tip, FVector::UpVector);
	OnLanded(Tip);
	if (!Trunk)
	{
		return; // whole-mesh fallback: stays where it fell
	}
	const float Scale = GetActorScale3D().X;
	Trunk->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Trunk->SetSimulatePhysics(true);
	Trunk->SetMassOverrideInKg(NAME_None, LogMassKg(Shape, NotchZ, Shape.TopZ, Scale) * 0.8f, true);
	Trunk->SetAngularDamping(2.5f);
	Trunk->SetLinearDamping(0.6f);
	Trunk->SetPhysicsAngularVelocityInRadians(FallAxis * FallRate * 0.25f);
	Trunk->SetPhysicsLinearVelocity(FVector::ZeroVector);
}

void AFrontiersTree::SpawnBranch(const FVector& At, bool bTwig)
{
	UStaticMesh* M = bTwig ? TwigMesh.Get() : BranchMesh.Get();
	UWorld* World = GetWorld();
	if (!M || !World || !PickupClass)
	{
		return;
	}
	// Drop it on the ground below where it was cut.
	FVector Ground = At;
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersBranchDrop), false, this);
	if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 50.f), At - FVector(0, 0, 1500.f), ECC_WorldStatic, Q))
	{
		Ground = Hit.ImpactPoint + FVector(0, 0, 4.f);
	}
	const FTransform Xf(FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f), Ground, FVector(FMath::FRandRange(0.8f, 1.2f)));
	AFrontiersPickup* P = World->SpawnActorDeferred<AFrontiersPickup>(PickupClass, Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (P)
	{
		P->InitFromInstance(M, bTwig ? 0.f : 22.f);
		P->FinishSpawning(Xf);
	}
}

void AFrontiersTree::ChopFelled(const FVector& HitLoc, float Damage)
{
	if (!Trunk || !IsValid(Trunk))
	{
		return;
	}
	const FTransform Xf = Trunk->GetComponentTransform();
	const FVector L = Xf.InverseTransformPosition(HitLoc);
	const float R = FVector2D(L.X, L.Y).Size();
	const FVector Normal = (HitLoc - Xf.TransformPosition(FVector(0, 0, L.Z))).GetSafeNormal();
	if (!bLimbed && (L.Z > Shape.CrownZ - 20.f || R > Shape.RadiusAt(L.Z) * 2.5f + 25.f))
	{
		// Lopping branches off the crown, one at a time.
		++Lops;
		PlayAt(LopSound ? LopSound.Get() : (ChopSounds.Num() ? ChopSounds[0].Get() : nullptr), HitLoc, 0.8f);
		FxAt(LeavesFX, HitLoc, Normal);
		SpawnBranch(HitLoc, Lops % 3 == 0);
		OnChopHit(HitLoc, Normal, float(Lops) / LopsToClearCrown, true);
		if (Lops >= LopsToClearCrown)
		{
			ClearCrown();
		}
		return;
	}
	// Bucking: damage builds up at a spot along the trunk; enough there and the trunk is cut through.
	const float Lo = NotchZ + 40.f;
	const float Hi = Shape.CrownZ - 40.f; // limbed or not, the trunk proper ends where the crown begins
	if (L.Z < Lo || L.Z > Hi)
	{
		OnChopHit(HitLoc, Normal, 0.f, true);
		return;
	}
	if (ChopSounds.Num() > 0)
	{
		PlayAt(ChopSounds[FMath::RandRange(0, ChopSounds.Num() - 1)], HitLoc);
	}
	FxAt(ChipsFX, HitLoc, Normal);
	const int32 Key = FMath::RoundToInt(L.Z / 20.f);
	float& D = BuckDamage.FindOrAdd(Key);
	D += Damage;
	BuckDamage.FindOrAdd(Key - 1) += Damage * 0.5f;
	BuckDamage.FindOrAdd(Key + 1) += Damage * 0.5f;
	const float Scale = GetActorScale3D().X;
	const float Need = (HealthBase + HealthPerSize * FMath::Pow(Shape.RadiusAt(L.Z) * Scale / 15.f, 1.5f)) * Hardness * BuckFraction;
	OnChopHit(HitLoc, Normal, FMath::Clamp(D / Need, 0.f, 1.f), true);
	if (D < Need)
	{
		return;
	}
	BuckDamage.Reset();
	const float CutZ = Key * 20.f;
	UProceduralMeshComponent* Lower = nullptr;
	UKismetProceduralMeshLibrary::SliceProceduralMesh(Trunk, Xf.TransformPosition(FVector(0, 0, CutZ)), Xf.TransformVectorNoScale(FVector::UpVector),
		true, Lower, EProcMeshSliceCapOption::CreateNewSectionForCap, CutMaterial ? CutMaterial.Get() : Trunk->GetMaterial(0));
	if (!Lower)
	{
		return;
	}
	// The butt end becomes its own log; the tree keeps the part with the crown.
	if (LogPieceClass)
	{
		AFrontiersLogPiece* Log = GetWorld()->SpawnActorDeferred<AFrontiersLogPiece>(LogPieceClass, Lower->GetComponentTransform(), nullptr, nullptr,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (Log)
		{
			Log->CutMaterial = CutMaterial;
			Log->ChopSounds = ChopSounds;
			Log->ChipsFX = ChipsFX;
			Log->Hardness = Hardness;
			Log->FinishSpawning(Lower->GetComponentTransform());
			Log->InitFrom(Lower, Shape, NotchZ, CutZ);
		}
	}
	Lower->DestroyComponent();
	NotchZ = CutZ;
	TArray<TArray<FVector>> Hulls;
	Hulls.Add(FrontiersChop::CylinderHull(Shape, NotchZ, bLimbed ? Shape.CrownZ : FMath::Lerp(Shape.CrownZ, Shape.TopZ, 0.5f)));
	SetHull(Trunk, Hulls);
	Trunk->SetMassOverrideInKg(NAME_None, LogMassKg(Shape, NotchZ, bLimbed ? Shape.CrownZ : Shape.TopZ, Scale), true);
}

void AFrontiersTree::ClearCrown()
{
	if (!Trunk || bLimbed)
	{
		return;
	}
	const FTransform Xf = Trunk->GetComponentTransform();
	UProceduralMeshComponent* Crown = nullptr;
	// Normal pointing down the trunk: the trunk (below the crown) is the kept side.
	UKismetProceduralMeshLibrary::SliceProceduralMesh(Trunk, Xf.TransformPosition(FVector(0, 0, Shape.CrownZ)), -Xf.TransformVectorNoScale(FVector::UpVector),
		true, Crown, EProcMeshSliceCapOption::CreateNewSectionForCap, CutMaterial ? CutMaterial.Get() : Trunk->GetMaterial(0));
	bLimbed = true;
	if (Crown)
	{
		const FBox B = Crown->Bounds.GetBox();
		const int32 N = FMath::Clamp(FMath::RoundToInt(B.GetVolume() / 2.0e7f), 4, 8);
		for (int32 i = 0; i < N; ++i)
		{
			SpawnBranch(FMath::RandPointInBox(B), false);
		}
		for (int32 i = 0; i < 3; ++i)
		{
			SpawnBranch(FMath::RandPointInBox(B), true);
		}
		FxAt(LeavesFX, B.GetCenter(), FVector::UpVector);
		Crown->DestroyComponent();
	}
	const float Scale = GetActorScale3D().X;
	SetHull(Trunk, { FrontiersChop::CylinderHull(Shape, NotchZ, Shape.CrownZ) });
	Trunk->SetMassOverrideInKg(NAME_None, LogMassKg(Shape, NotchZ, Shape.CrownZ, Scale), true);
	Trunk->WakeAllRigidBodies();
}

void AFrontiersTree::PostRestoreFromSave()
{
	ApplyMesh();
	if (bFelled && !Stump)
	{
		CutAtNotch(/*bKeepTrunk*/ false);
	}
}

// ---------------------------------------------------------------------------------------------
// AFrontiersLogPiece
// ---------------------------------------------------------------------------------------------

AFrontiersLogPiece::AFrontiersLogPiece()
{
	PrimaryActorTick.bCanEverTick = false;
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetGenerateOverlapEvents(true);
	Grip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Grip"));
	Grip->SetupAttachment(Mesh);
	Grip->GripMode = EFrontiersGripMode::Free;
	Grip->bSurfaceDistance = true;
	Grip->GrabRadius = 40.f;
	Grip->FollowSpeed = 10.f;
	Grip->HandPose = EFrontiersHandPose::Fist;
}

void AFrontiersLogPiece::InitFrom(const UProceduralMeshComponent* Source, const FFrontiersTrunkShape& InShape, float Z0, float Z1)
{
	Shape = InShape;
	ZMin = FMath::Min(Z0, Z1);
	ZMax = FMath::Max(Z0, Z1);
	FrontiersChop::CopySections(Source, Mesh);
	SetActorTransform(Source->GetComponentTransform());
	RefreshPhysics();
}

void AFrontiersLogPiece::RefreshPhysics()
{
	SetHull(Mesh, { FrontiersChop::CylinderHull(Shape, ZMin, ZMax) });
	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Mesh->SetSimulatePhysics(true);
	const float Kg = LogMassKg(Shape, ZMin, ZMax, GetActorScale3D().X);
	Mesh->SetMassOverrideInKg(NAME_None, Kg, true);
	Mesh->SetAngularDamping(1.5f);
	Grip->SetRelativeLocation(FVector(0.f, 0.f, 0.5f * (ZMin + ZMax)));
	Grip->bEnabled = Kg <= MaxCarryKg;
	// Heavier logs lag behind the hand more.
	Grip->FollowSpeed = FMath::GetMappedRangeValueClamped(FVector2D(5.f, 45.f), FVector2D(18.f, 5.f), Kg);
	Mesh->WakeAllRigidBodies();
}

float AFrontiersLogPiece::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (!IsAxe(DamageCauser) || DamageAmount <= 0.f || UGrabbableComponent::IsActorHeld(this))
	{
		return 0.f;
	}
	FVector Loc, Normal, Dir;
	HitOf(DamageEvent, this, Loc, Normal, Dir);
	const FTransform Xf = Mesh->GetComponentTransform();
	const FVector L = Xf.InverseTransformPosition(Loc);
	if (L.Z < ZMin + 30.f || L.Z > ZMax - 30.f)
	{
		return 0.f;
	}
	if (ChopSounds.Num() > 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ChopSounds[FMath::RandRange(0, ChopSounds.Num() - 1)], Loc, FRotator::ZeroRotator, 1.f, FMath::FRandRange(0.94f, 1.06f));
	}
	if (ChipsFX)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), ChipsFX, Loc, Normal.Rotation());
	}
	const int32 Key = FMath::RoundToInt(L.Z / 20.f);
	float& D = BuckDamage.FindOrAdd(Key);
	D += DamageAmount;
	const float Need = (30.f + 110.f * FMath::Pow(Shape.RadiusAt(L.Z) * GetActorScale3D().X / 15.f, 1.5f)) * Hardness * 0.55f;
	if (D < Need)
	{
		return DamageAmount;
	}
	BuckDamage.Reset();
	const float CutZ = Key * 20.f;
	UProceduralMeshComponent* Lower = nullptr;
	UKismetProceduralMeshLibrary::SliceProceduralMesh(Mesh, Xf.TransformPosition(FVector(0, 0, CutZ)), Xf.TransformVectorNoScale(FVector::UpVector),
		true, Lower, EProcMeshSliceCapOption::CreateNewSectionForCap, CutMaterial ? CutMaterial.Get() : Mesh->GetMaterial(0));
	if (Lower)
	{
		AFrontiersLogPiece* Piece = GetWorld()->SpawnActorDeferred<AFrontiersLogPiece>(GetClass(), Lower->GetComponentTransform(), nullptr, nullptr,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (Piece)
		{
			Piece->CutMaterial = CutMaterial;
			Piece->ChopSounds = ChopSounds;
			Piece->ChipsFX = ChipsFX;
			Piece->Hardness = Hardness;
			Piece->FinishSpawning(Lower->GetComponentTransform());
			Piece->InitFrom(Lower, Shape, ZMin, CutZ);
		}
		Lower->DestroyComponent();
		ZMin = CutZ;
		RefreshPhysics();
	}
	return DamageAmount;
}
