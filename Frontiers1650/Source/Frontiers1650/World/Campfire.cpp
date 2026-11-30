#include "World/Campfire.h"
#include "Inventory/FrontiersItemActor.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/GrabbableComponent.h"
#include "Survival/SurvivalComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/PointLightComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FName TagFlame(TEXT("Fire.Flame"));
	const FName TagLogs(TEXT("Fire.Logs"));
	const FName TagEmbers(TEXT("Fire.Embers"));
	const FName TagSmoke(TEXT("Fire.Smoke"));
	const FName PIntensity(TEXT("Intensity"));
	const FName PChar(TEXT("Char"));
	const FName PGlow(TEXT("Glow"));
	const FName PAsh(TEXT("Ash"));
	const FName PRadius(TEXT("Radius"));

	constexpr float RingZScale = 0.15f;     // StoneRing (root) is a cylinder squashed to a 15 cm disc
	constexpr float LookInterval = 0.12f;   // ~8 Hz while anything is warm
	constexpr float FlameRiseRate = 1.f / 20.f;   // flames take ~20 s to rise on new wood
	constexpr float FlameFallRate = 1.f / 30.f;   // and ~30 s to die when it is gone
	constexpr float FullWoodSeconds = 900.f;      // wood at which logs are full size
	constexpr float FullAshSeconds = 3600.f;      // wood burned for a full heap of ash
	constexpr float KindlingSeconds = 300.f;

	// Each log: yaw around the fire (deg), roll about its own axis (deg), a little length variety.
	struct FLogSlot { float Yaw; float Roll; float Len; };
	const FLogSlot LogSlots[3] = { { 15.f, 0.f, 1.f }, { 138.f, 70.f, 0.92f }, { 251.f, 155.f, 1.05f } };
}

ACampfire::ACampfire()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	StoneRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StoneRing"));
	SetRootComponent(StoneRing);
	if (Cyl.Succeeded()) StoneRing->SetStaticMesh(Cyl.Object);
	StoneRing->SetRelativeScale3D(FVector(1.f, 1.f, RingZScale));
	StoneRing->SetCollisionProfileName(TEXT("BlockAll"));

	// The cone was a greybox flame: kept only so older Blueprints and saves still find the component. Never shown.
	FlameMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlameMesh"));
	FlameMesh->SetupAttachment(StoneRing);
	FlameMesh->SetUsingAbsoluteScale(true);
	if (Cone.Succeeded()) FlameMesh->SetStaticMesh(Cone.Object);
	FlameMesh->SetWorldScale3D(FVector(0.45f, 0.45f, 0.6f));
	FlameMesh->SetRelativeLocation(FVector(0.f, 0.f, 250.f));
	FlameMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FlameMesh->CastShadow = false;
	FlameMesh->SetVisibility(false);
	FlameMesh->SetHiddenInGame(true);

	// Flame: three crossed vertical cards (Engine plane) with the additive, flickering M_FlameCard. Cheap on Quest:
	// 3 quads, no lights or particles of their own. Height follows the flame size.
	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* Card = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("FlameCard%d"), i));
		Card->SetupAttachment(StoneRing);
		Card->SetUsingAbsoluteScale(true);
		if (Plane.Succeeded()) Card->SetStaticMesh(Plane.Object);
		Card->SetWorldScale3D(FVector(0.42f, 0.62f, 1.f));            // plane is 100 x 100 cm
		Card->SetRelativeLocation(FVector(0.f, 0.f, 210.f));          // ring-scaled space: ~31 cm up (card centre)
		Card->SetRelativeRotation(FRotator(0.f, 60.f * i, 90.f));      // stand the plane up, three ways round
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->CastShadow = false;
		Card->SetVisibility(false);
		Card->ComponentTags.Add(TagFlame);
		FlameCards.Add(Card);
	}

	// Split logs leaned together (mesh set by LogMesh; laid out by LayoutLogs).
	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* L = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("FireLog%d"), i));
		L->SetupAttachment(StoneRing);
		L->SetUsingAbsoluteScale(true);
		L->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		L->CastShadow = true;
		L->bCastDynamicShadow = true;
		Logs.Add(L);
	}

	// Ash and coal mound: a flattened sphere, half sunk.
	CoalBed = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoalBed"));
	CoalBed->SetupAttachment(StoneRing);
	CoalBed->SetUsingAbsoluteScale(true);
	if (Sphere.Succeeded()) CoalBed->SetStaticMesh(Sphere.Object);
	CoalBed->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CoalBed->CastShadow = false;
	CoalBed->SetVisibility(false);

	FireZone = CreateDefaultSubobject<USphereComponent>(TEXT("FireZone"));
	FireZone->SetupAttachment(StoneRing);
	FireZone->SetUsingAbsoluteScale(true);
	FireZone->SetRelativeLocation(FVector(0.f, 0.f, 200.f));
	FireZone->InitSphereRadius(35.f);
	FireZone->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	FireZone->SetCollisionObjectType(ECC_WorldDynamic);
	FireZone->SetGenerateOverlapEvents(true);

	CookZone = CreateDefaultSubobject<USphereComponent>(TEXT("CookZone"));
	CookZone->SetupAttachment(StoneRing);
	CookZone->SetUsingAbsoluteScale(true);
	CookZone->SetRelativeLocation(FVector(0.f, 0.f, 500.f)); // ~75 cm up: held over the flames
	CookZone->InitSphereRadius(40.f);
	CookZone->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	CookZone->SetGenerateOverlapEvents(true);

	Light = CreateDefaultSubobject<UPointLightComponent>(TEXT("Light"));
	Light->SetupAttachment(StoneRing);
	Light->SetRelativeLocation(FVector(0.f, 0.f, 680.f));   // ring-scaled space: ~1 m up (at ~60 cm it blew the log ends and ash out to white, 2026-11-30)
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetCastShadows(false);
	Light->SetAttenuationRadius(900.f);
	Light->SetLightColor(FLinearColor(1.f, 0.55f, 0.25f));
	Light->SetIntensity(LightIntensity);

	// Smoke (assign a Niagara system on the Blueprint): driven like any "Fire.Smoke" component.
	FireFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("FireFX"));
	FireFX->SetupAttachment(StoneRing);
	FireFX->SetUsingAbsoluteScale(true);
	FireFX->SetRelativeLocation(FVector(0.f, 0.f, 150.f));
	FireFX->bAutoActivate = false;
	FireFX->ComponentTags.Add(TagSmoke);
}

// ------------------------------------------------------------------ setup

void ACampfire::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyLookAssets();
	FlameAlpha = TargetFlame();
	UpdateVisuals(true);   // editor: show the fire as it will start
}

void ACampfire::BeginPlay()
{
	Super::BeginPlay();
	ApplyLookAssets();
	CacheTagged();
	FlameAlpha = TargetFlame();
	bLit = bLit && FuelSeconds > 0.f;
	UpdateVisuals(true);
	GetWorldTimerManager().SetTimer(HeatTimer, this, &ACampfire::HeatTick, 1.f, true);
	StartLookTimer();
}

void ACampfire::PostRestoreFromSave()
{
	bLit = bLit && FuelSeconds > 0.f;
	FlameAlpha = TargetFlame();
	bPhaseKnown = false;
	UpdateVisuals(true);
	StartLookTimer();
}

void ACampfire::ApplyLookAssets()
{
	if (!FlameMaterial)
	{
		FlameMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/FX/M_FlameCard.M_FlameCard"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	for (UStaticMeshComponent* Card : FlameCards)
	{
		if (Card && FlameMaterial) Card->SetMaterial(0, FlameMaterial);
	}

	LogMeshLength = 100.f;
	LogLongAxis = 0;
	LogBoundsCentre = FVector::ZeroVector;
	if (LogMesh)
	{
		const FBox B = LogMesh->GetBoundingBox();
		const FVector Size = B.GetSize();
		LogLongAxis = Size.X >= Size.Y && Size.X >= Size.Z ? 0 : (Size.Y >= Size.Z ? 1 : 2);
		LogMeshLength = FMath::Max(1.f, (float)Size[LogLongAxis]);
		LogBoundsCentre = B.GetCenter();
	}
	for (UStaticMeshComponent* L : Logs)
	{
		if (!L) continue;
		L->SetStaticMesh(LogMesh);
		if (LogMaterial)
		{
			for (int32 m = 0; m < FMath::Max(1, L->GetNumMaterials()); ++m) L->SetMaterial(m, LogMaterial);
		}
	}

	if (CoalMaterial) CoalBed->SetMaterial(0, CoalMaterial);
}

void ACampfire::CacheTagged()
{
	FlameMIDs.Reset();
	LogMIDs.Reset();
	OwnLogMIDs.Reset();
	EmberMIDs.Reset();
	LogComps.Reset();
	LogBaseScale.Reset();
	SmokeComps.Reset();
	CoalMID = nullptr;

	auto MakeMIDs = [](UPrimitiveComponent* P, TArray<TObjectPtr<UMaterialInstanceDynamic>>& Out)
	{
		for (int32 m = 0; m < P->GetNumMaterials(); ++m)
		{
			if (P->GetMaterial(m)) Out.Add(P->CreateAndSetMaterialInstanceDynamic(m));
		}
	};

	if (!FlameMaterial)
	{
		// No flame material cooked: keep the cards hidden rather than show grey planes.
		for (UStaticMeshComponent* Card : FlameCards) if (Card) Card->SetVisibility(false);
		FlameCards.Reset();
	}
	for (UStaticMeshComponent* Card : FlameCards) if (Card) MakeMIDs(Card, FlameMIDs);
	for (UStaticMeshComponent* L : Logs) if (L && L->GetStaticMesh()) MakeMIDs(L, OwnLogMIDs);
	if (CoalMaterial)
	{
		CoalMID = CoalBed->CreateAndSetMaterialInstanceDynamic(0);
	}

	TArray<UActorComponent*> Comps;
	GetComponents(Comps);
	for (UActorComponent* C : Comps)
	{
		const bool bOwn = C == CoalBed || Logs.Contains(C) || FlameCards.Contains(C);
		if (bOwn) continue;
		UPrimitiveComponent* P = Cast<UPrimitiveComponent>(C);
		if (C->ComponentHasTag(TagFlame) && P)
		{
			if (UStaticMeshComponent* S = Cast<UStaticMeshComponent>(P)) FlameCards.Add(S);
			MakeMIDs(P, FlameMIDs);
		}
		if (C->ComponentHasTag(TagLogs) && P)
		{
			MakeMIDs(P, LogMIDs);
			LogComps.Add(P);
			LogBaseScale.Add(P->GetRelativeScale3D());
		}
		if (C->ComponentHasTag(TagEmbers) && P) MakeMIDs(P, EmberMIDs);
		if (C->ComponentHasTag(TagSmoke))
		{
			if (UNiagaraComponent* N = Cast<UNiagaraComponent>(C)) SmokeComps.Add(N);
		}
	}
}

// ------------------------------------------------------------------ state

float ACampfire::TargetFlame() const
{
	if (!bLit || FuelSeconds <= 0.f) return 0.f;
	return FMath::Clamp(FMath::Sqrt(FuelSeconds / FullFlameFuelSeconds), 0.25f, 1.f);
}

EFirePhase ACampfire::GetPhase() const
{
	if (bLit || FlameAlpha > 0.05f) return EFirePhase::Flames;
	if (EmberHeat > 0.03f) return EFirePhase::Embers;
	return EFirePhase::Cold;
}

void ACampfire::SetLit(bool bNewLit)
{
	if (bNewLit)
	{
		if (FuelSeconds <= 0.f)
		{
			FuelSeconds = KindlingSeconds;   // a handful of kindling and split sticks
			WoodChar = 0.f;
		}
		bLit = true;
	}
	else
	{
		// Doused: wood and coals out, wet charcoal left.
		bLit = false;
		FuelSeconds = 0.f;
		EmberHeat = 0.f;
		FlameAlpha = 0.f;
		WoodChar = 1.f;
	}
	UpdateVisuals(true);
	StartLookTimer();
}

bool ACampfire::AddFuel(float Seconds)
{
	if (Seconds <= 0.f || FuelSeconds >= MaxFuelSeconds) return false;
	const float Old = FuelSeconds;
	FuelSeconds = FMath::Min(MaxFuelSeconds, FuelSeconds + Seconds);
	// Fresh wood thins the char of what is in the fire.
	WoodChar = FuelSeconds > 0.f ? WoodChar * Old / FuelSeconds : 0.f;
	// Hot coals catch new wood by themselves; cold ash does not.
	if (!bLit && EmberHeat >= CatchEmberHeat) bLit = true;
	UpdateVisuals(true);
	StartLookTimer();
	return true;
}

bool ACampfire::AcceptReleased(AActor* Released, UFrontiersHandComponent* Hand)
{
	AFrontiersItemActor* Item = Cast<AFrontiersItemActor>(Released);
	if (!Item) return false;
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, Item->ItemId);
	if (!Info || Info->FuelSeconds <= 0.f) return false;
	if (!AddFuel(Info->FuelSeconds * Item->Count)) return false;
	UGrabbableComponent::ReleaseAll(Item);
	Item->Destroy();
	return true;
}

void ACampfire::HeatTick()
{
	if (bLit)
	{
		FuelSeconds -= 1.f;
		BurnedSeconds += 1.f;
		EmberHeat = FMath::Min(1.f, EmberHeat + 1.f / CoalBuildSeconds);
		WoodChar = FMath::Min(1.f, WoodChar + 1.f / CharSeconds);
		if (FuelSeconds <= 0.f)
		{
			FuelSeconds = 0.f;
			bLit = false;   // the flames die down over FlameFallRate; the coals glow on
		}
	}
	else
	{
		EmberHeat = FMath::Max(0.f, EmberHeat - 1.f / EmberLifeSeconds);
	}

	// Heat 0..1+: flames, plus the coals (a bed of coals cooks better than a blaze).
	const float Heat = FlameAlpha + 0.8f * EmberHeat;

	// Ignition (match cord, tinder): flames, or coals still red-hot.
	if (FlameAlpha > 0.2f || EmberHeat > 0.3f) Tags.AddUnique(FrontiersTags::Fire); else Tags.Remove(FrontiersTags::Fire);

	if (Heat > 0.15f)
	{
		// Cook whatever is held over the fire.
		TArray<AActor*> Over;
		CookZone->GetOverlappingActors(Over, AFrontiersItemActor::StaticClass());
		for (AActor* A : Over)
		{
			Cast<AFrontiersItemActor>(A)->AddCookHeat(FMath::Min(1.f, Heat));
		}

		// Warm nearby players. One pawn in the slice; cheap distance test. Coals warm a smaller circle.
		if (APawn* P = UGameplayStatics::GetPlayerPawn(this, 0))
		{
			const float R = WarmthRadius * FMath::Lerp(0.5f, 1.f, FMath::Clamp(FlameAlpha, 0.f, 1.f));
			if (FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) < FMath::Square(R))
			{
				if (USurvivalComponent* S = P->FindComponentByClass<USurvivalComponent>())
				{
					// Never colder than the open air: coals only take the edge off.
					S->AddHeatSource(FMath::Lerp(S->AmbientWarmthTarget, 100.f, FMath::Min(1.f, Heat)));
				}
			}
		}
	}

	if (GetPhase() != EFirePhase::Cold) StartLookTimer();
	UpdateVisuals(false);
}

void ACampfire::StartLookTimer()
{
	if (!GetWorld() || !HasActorBegunPlay()) return;
	if (GetPhase() == EFirePhase::Cold) return;
	if (!GetWorldTimerManager().IsTimerActive(FlickerTimer))
	{
		GetWorldTimerManager().SetTimer(FlickerTimer, this, &ACampfire::Flicker, LookInterval, true);
	}
}

void ACampfire::Flicker()
{
	const float Target = TargetFlame();
	const float Rate = (Target > FlameAlpha ? FlameRiseRate : FlameFallRate) * LookInterval;
	FlameAlpha = FMath::Abs(Target - FlameAlpha) <= Rate ? Target : FlameAlpha + FMath::Sign(Target - FlameAlpha) * Rate;
	UpdateVisuals(false);
	if (GetPhase() == EFirePhase::Cold)
	{
		GetWorldTimerManager().ClearTimer(FlickerTimer);
		UpdateVisuals(true);
	}
}

// ------------------------------------------------------------------ look

void ACampfire::SetCompTransform(USceneComponent* C, const FVector& LocalPos, const FQuat& LocalRot, const FVector& WorldScale) const
{
	// Actor space without the root's squash: the StoneRing root is scaled (1, 1, 0.15).
	const FTransform Base(GetActorQuat(), GetActorLocation());
	C->SetWorldLocationAndRotation(Base.TransformPosition(LocalPos), Base.GetRotation() * LocalRot);
	C->SetWorldScale3D(WorldScale);
}

void ACampfire::LayoutLogs(float Wood)
{
	// Wood 1: three fresh logs leaned into a cone, feet ~26 cm out, tips crossing ~45 cm up.
	// Wood 0: short black stubs lying in the ash, the middle burned through.
	const float Burn = 1.f - Wood;
	const bool bAny = LogMesh && (FuelSeconds > 0.f || BurnedSeconds > 0.f);
	for (int32 i = 0; i < Logs.Num(); ++i)
	{
		UStaticMeshComponent* L = Logs[i];
		if (!L) continue;
		L->SetVisibility(bAny);
		if (!bAny) continue;
		const FLogSlot& S = LogSlots[i % 3];
		const float LenMul = FMath::Lerp(1.f, 0.38f, Burn) * S.Len;     // burns through, shorter
		const float Thick = FMath::Lerp(1.f, 0.72f, Burn);               // and thinner
		const float Pitch = FMath::DegreesToRadians(FMath::Lerp(55.f, 7.f, FMath::Pow(Burn, 1.5f)));   // slumps flat
		const float Yaw = FMath::DegreesToRadians(S.Yaw);
		const float Len = LogLength * LenMul;
		const float FootR = FMath::Lerp(26.f, 30.f, Burn);
		const FVector Foot(FootR * FMath::Cos(Yaw), FootR * FMath::Sin(Yaw), FMath::Lerp(2.f, 1.f, Burn));
		const FVector Dir(-FMath::Cos(Yaw) * FMath::Cos(Pitch), -FMath::Sin(Yaw) * FMath::Cos(Pitch), FMath::Sin(Pitch));
		const FVector Centre = Foot + Dir * (Len * 0.5f);

		// Mesh long axis -> X, then lay X along Dir, rolled a little about itself.
		FQuat Pre = FQuat::Identity;
		if (LogLongAxis == 1) Pre = FQuat(FVector::UpVector, -PI * 0.5f);
		else if (LogLongAxis == 2) Pre = FQuat(FVector::RightVector, PI * 0.5f);
		const FQuat Lay = FRotationMatrix::MakeFromXZ(Dir, FVector::UpVector).ToQuat() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(S.Roll));
		const FQuat Rot = Lay * Pre;

		const float Uniform = LogLength / LogMeshLength;
		FVector Scale(Uniform * Thick);
		Scale[LogLongAxis] = Uniform * LenMul;
		const FVector CentreOffset = Rot.RotateVector(LogBoundsCentre * Scale);
		SetCompTransform(L, Centre - CentreOffset, Rot, Scale);
	}

	for (int32 i = 0; i < LogComps.Num(); ++i)
	{
		if (USceneComponent* C = LogComps[i])
		{
			const FVector B = LogBaseScale.IsValidIndex(i) ? LogBaseScale[i] : FVector::OneVector;
			C->SetRelativeScale3D(FVector(B.X, B.Y, B.Z * FMath::Lerp(0.25f, 1.f, Wood)));
		}
	}
}

void ACampfire::LayoutFlames(float Flame)
{
	const bool bShow = Flame > 0.02f;
	const float H = FMath::Lerp(0.3f, 1.f, Flame);    // card height factor
	const float W = FMath::Lerp(0.55f, 1.f, Flame);   // and width
	for (int32 i = 0; i < FlameCards.Num(); ++i)
	{
		UStaticMeshComponent* Card = FlameCards[i];
		if (!Card) continue;
		Card->SetVisibility(bShow);
		if (i < 3 && bShow)
		{
			// Card plane stood up (roll 90): its Y becomes height. Base stays in the coals.
			const FQuat Q = FRotator(0.f, 60.f * i, 90.f).Quaternion();
			SetCompTransform(Card, FVector(0.f, 0.f, 31.f * H + 3.f), Q, FVector(0.56f * W, 0.62f * H, 1.f));   // 56 cm wide: at 42 the fire read as one candle tongue (2026-11-30)
		}
	}
}

void ACampfire::LayoutCoalBed()
{
	const float Ash = FMath::Clamp(BurnedSeconds / FullAshSeconds, 0.f, 1.f);
	const bool bShow = CoalMaterial && (BurnedSeconds > 0.f || EmberHeat > 0.f);
	CoalBed->SetVisibility(bShow);
	if (!bShow) return;
	const float R = FMath::Lerp(0.55f, 0.85f, Ash);      // mesh 55..85 cm across; the ragged mask shows ~78 % of it (43..66 cm)
	const float Hgt = FMath::Lerp(0.035f, 0.10f, Ash);   // a low heap, 1.7..5 cm proud of the ground
	SetCompTransform(CoalBed, FVector(0.f, 0.f, 0.f), FQuat::Identity, FVector(R, R, Hgt));
}

void ACampfire::UpdateVisuals(bool bForce)
{
	const float Flame = FMath::Clamp(FlameAlpha, 0.f, 1.f);
	const float Wood = FMath::Clamp(FuelSeconds / FullWoodSeconds, 0.f, 1.f);
	const float Char = FuelSeconds > 0.f ? FMath::Clamp(WoodChar, 0.f, 1.f) : 1.f;
	const float Glow = FMath::Clamp(EmberHeat, 0.f, 1.f);
	const float Ash = FMath::Clamp(BurnedSeconds / FullAshSeconds, 0.f, 1.f);
	const EFirePhase Phase = GetPhase();
	if (!bForce && Phase == EFirePhase::Cold && bPhaseKnown && LastPhase == EFirePhase::Cold) return;

	LayoutFlames(Flame);
	LayoutLogs(Wood);
	LayoutCoalBed();

	// The coals flare and fade under the ash; the flames flicker.
	const float Breath = Phase == EFirePhase::Cold ? 1.f : FMath::FRandRange(0.85f, 1.1f);
	for (UMaterialInstanceDynamic* M : FlameMIDs) if (M) M->SetScalarParameterValue(PIntensity, Flame);
	for (UMaterialInstanceDynamic* M : OwnLogMIDs) if (M) { M->SetScalarParameterValue(PChar, Char); M->SetScalarParameterValue(PGlow, Glow * Breath); }
	for (UMaterialInstanceDynamic* M : LogMIDs) if (M) { M->SetScalarParameterValue(PChar, Char); M->SetScalarParameterValue(PGlow, Glow * Breath); }
	for (UMaterialInstanceDynamic* M : EmberMIDs) if (M) M->SetScalarParameterValue(PGlow, Glow * Breath);
	if (CoalMID)
	{
		CoalMID->SetScalarParameterValue(PGlow, Glow * Breath);
		CoalMID->SetScalarParameterValue(PAsh, Ash);
		CoalMID->SetScalarParameterValue(PRadius, CoalBed->GetComponentScale().X * 50.f);   // Engine sphere: 50 cm radius
	}

	// Light: orange and flickering with flames; a dim deep red from coals alone; off when cold.
	const float FlameLight = 0.9f * Flame * FMath::FRandRange(0.8f, 1.1f);
	const float CoalLight = 0.07f * Glow * Breath;
	const float L = FlameLight + CoalLight;
	Light->SetVisibility(L > 0.005f);
	if (L > 0.005f)
	{
		Light->SetIntensity(LightIntensity * L);
		const float FlameShare = FlameLight / L;
		Light->SetLightColor(FMath::Lerp(FLinearColor(1.f, 0.22f, 0.05f), FLinearColor(1.f, 0.55f, 0.25f), FlameShare));
	}

	// Smoke: a column with flames, a thin thread from coals.
	const float Smoke = Phase == EFirePhase::Cold ? 0.f : FMath::Clamp(Flame + 0.35f * Glow, 0.f, 1.f);
	for (UNiagaraComponent* N : SmokeComps)
	{
		if (!N || !N->GetAsset()) continue;
		N->SetVariableFloat(TEXT("Amount"), Smoke);
		if (Smoke > 0.01f && !N->IsActive()) N->Activate();
		else if (Smoke <= 0.01f && N->IsActive()) N->Deactivate();
	}

	if (!bPhaseKnown || Phase != LastPhase)
	{
		const bool bNotify = bPhaseKnown && HasActorBegunPlay();
		LastPhase = Phase;
		bPhaseKnown = true;
		if (bNotify) OnFirePhaseChanged(Phase);
	}
	if (HasActorBegunPlay()) OnFireUpdated(Flame, Glow, Char);
}
