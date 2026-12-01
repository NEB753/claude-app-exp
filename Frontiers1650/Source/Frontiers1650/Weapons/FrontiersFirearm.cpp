#include "Weapons/FrontiersFirearm.h"
#include "Weapons/ReloadTool.h"
#include "Weapons/BallisticsSubsystem.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Core/FrontiersTypes.h"
#include "Frontiers1650.h"

#include "Components/BoxComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraFunctionLibrary.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Actor space: +X along the barrel, +Z up, lock on the +Y (right) side.
	// Constructor defaults only; ApplyArt moves everything to the per-gun Layout properties.
	const FVector MuzzleLocal(128.f, 0.f, 3.f);
	const FVector PanLocal(14.5f, 2.7f, 3.4f);              // matches SourceArt/Weapons/FBX/guns_meta.json "pan"
	const FVector SerpentinePivotLocal(8.f, 2.7f, 0.6f);    // and "pivot" (on the lock plate)
}

AFrontiersFirearm::AFrontiersFirearm()
{
	PrimaryActorTick.bCanEverTick = false;
	Tags.Add(FName(TEXT("LongGun")));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sph(TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	Body = CreateDefaultSubobject<UBoxComponent>(TEXT("Body"));
	SetRootComponent(Body);
	Body->SetBoxExtent(FVector(84.f, 2.5f, 6.f));
	Body->SetRelativeLocation(FVector::ZeroVector);
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetSimulatePhysics(true);
	Body->BodyInstance.SetMassOverride(4.8f, true); // ~4.5-5.5 kg; see HISTORICAL_REFERENCES.md
	Body->SetAngularDamping(1.f);
	Body->SetLinearDamping(0.1f);

	auto MakeVisual = [this](const TCHAR* Name, UStaticMesh* M, FVector Loc, FRotator Rot, FVector Scale) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Body);
		if (M) C->SetStaticMesh(M);
		C->SetRelativeLocation(Loc);
		C->SetRelativeRotation(Rot);
		C->SetRelativeScale3D(Scale);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	UStaticMesh* CubeM = Cube.Succeeded() ? Cube.Object : nullptr;
	UStaticMesh* CylM = Cyl.Succeeded() ? Cyl.Object : nullptr;
	UStaticMesh* SphM = Sph.Succeeded() ? Sph.Object : nullptr;

	// Stock from butt (-40) to the forestock (+70), barrel from +10 to +128.
	StockMesh = MakeVisual(TEXT("StockMesh"), CubeM, FVector(5.f, 0.f, -1.f), FRotator::ZeroRotator, FVector(1.10f, 0.045f, 0.09f));
	BarrelMesh = MakeVisual(TEXT("BarrelMesh"), CylM, FVector(69.f, 0.f, 3.f), FRotator(-90.f, 0.f, 0.f), FVector(0.028f, 0.028f, 1.18f));
	SerpentineMesh = MakeVisual(TEXT("SerpentineMesh"), CubeM, SerpentinePivotLocal, FRotator(-35.f, 0.f, 0.f), FVector(0.01f, 0.01f, 0.09f));
	PanCoverMesh = MakeVisual(TEXT("PanCoverMesh"), CubeM, PanLocal + FVector(0.f, 0.f, 0.6f), FRotator::ZeroRotator, FVector(0.03f, 0.02f, 0.004f));
	MatchGlowMesh = MakeVisual(TEXT("MatchGlowMesh"), SphM, MatchTipLocal, FRotator::ZeroRotator, FVector(0.008f));
	MatchGlowMesh->SetupAttachment(SerpentineMesh); // the burning end moves with the serpentine
	MatchGlowMesh->SetVisibility(false);
	PanPowderMesh = MakeVisual(TEXT("PanPowderMesh"), SphM, PanLocal + FVector(0.f, 0.f, 0.25f), FRotator::ZeroRotator, FVector(0.011f, 0.011f, 0.004f));
	PanPowderMesh->SetVisibility(false);
	PanPowderMesh->SetCastShadow(false);
	{
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> Grain(TEXT("/Game/Frontiers/FX/M_PowderGrain.M_PowderGrain"));
		if (Grain.Succeeded()) PanPowderMesh->SetMaterial(0, Grain.Object);
	}

	Muzzle = CreateDefaultSubobject<USceneComponent>(TEXT("Muzzle"));
	Muzzle->SetupAttachment(Body);
	Muzzle->SetRelativeLocation(MuzzleLocal);

	auto MakeZone = [this](const TCHAR* Name, FVector Loc, float Radius) -> USphereComponent*
	{
		USphereComponent* Z = CreateDefaultSubobject<USphereComponent>(Name);
		Z->SetupAttachment(Body);
		Z->SetRelativeLocation(Loc);
		Z->InitSphereRadius(Radius);
		Z->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
		Z->SetGenerateOverlapEvents(true);
		Z->SetCanEverAffectNavigation(false);
		return Z;
	};
	MuzzleZone = MakeZone(TEXT("MuzzleZone"), MuzzleLocal + FVector(2.f, 0.f, 0.f), 3.5f);
	PanZone = MakeZone(TEXT("PanZone"), PanLocal, 3.f);
	MatchZone = MakeZone(TEXT("MatchZone"), MatchTipLocal, 4.f);
	MatchZone->SetupAttachment(SerpentineMesh);

	WristGrip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("WristGrip"));
	WristGrip->SetupAttachment(Body);
	WristGrip->SetRelativeLocation(FVector(-2.f, 0.f, -3.f));
	WristGrip->GripMode = EFrontiersGripMode::Snap;
	WristGrip->Role = EFrontiersGripRole::Primary;
	WristGrip->HandPose = EFrontiersHandPose::MusketWrist;
	WristGrip->GrabRadius = 14.f;
	WristGrip->Priority = 10;
	WristGrip->FollowSpeed = 16.f;
	WristGrip->RotationFollowSpeed = 12.f;

	ForeGrip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("ForeGrip"));
	ForeGrip->SetupAttachment(Body);
	ForeGrip->SetRelativeLocation(FVector(50.f, 0.f, -2.f));
	ForeGrip->GripMode = EFrontiersGripMode::Free;
	ForeGrip->Role = EFrontiersGripRole::Secondary;
	ForeGrip->HandPose = EFrontiersHandPose::MusketFore;
	ForeGrip->GrabRadius = 35.f; // anywhere along the forestock
	ForeGrip->Priority = 5;
}

void AFrontiersFirearm::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyArt();
	UpdateLockVisuals();
}

void AFrontiersFirearm::ApplyArt()
{
	// Layout: muzzle, pan, lock pivot, grips and body from the per-gun properties (muskets keep the defaults).
	Muzzle->SetRelativeLocation(MuzzleLocation);
	MuzzleZone->SetRelativeLocation(MuzzleLocation + FVector(2.f, 0.f, 0.f));
	PanZone->SetRelativeLocation(PanLocation);
	PanPowderMesh->SetRelativeLocation(PanLocation + FVector(0.f, 0.f, 0.25f));
	WristGrip->SetRelativeLocation(WristGripLocation);
	ForeGrip->bEnabled = bHasForeGrip;
	Body->SetBoxExtent(BodyExtent);
	Body->BodyInstance.SetMassOverride(MassKg, true);
	SerpentineMesh->SetRelativeLocation(LockPivotLocation);
	PanCoverMesh->SetRelativeLocation(PanLocation + (PanCoverArt ? PanCoverHinge : FVector(0.f, 0.f, 0.6f)));
	// The modelled parts carry the atlas material on the mesh asset; a Blueprint's old per-component material
	// (the placeholder walnut / iron instances) would paint over it, so clear overrides whenever art is set.
	if (StockArt)
	{
		StockMesh->SetStaticMesh(StockArt);
		StockMesh->SetRelativeTransform(FTransform::Identity);
		StockMesh->EmptyOverrideMaterials();
		BarrelMesh->SetVisibility(false);
	}
	if (SerpentineArt)
	{
		SerpentineMesh->SetStaticMesh(SerpentineArt);
		SerpentineMesh->SetRelativeScale3D(FVector::OneVector);
		SerpentineMesh->EmptyOverrideMaterials();
	}
	if (PanCoverArt)
	{
		PanCoverMesh->SetStaticMesh(PanCoverArt);
		PanCoverMesh->SetRelativeScale3D(FVector::OneVector);
		PanCoverMesh->EmptyOverrideMaterials();
	}
	MatchGlowMesh->SetRelativeLocation(MatchTipLocal);
	MatchZone->SetRelativeLocation(MatchTipLocal);
	// the serpentine is scaled when it is the placeholder cube; keep the glow and zone in real cm either way
	MatchGlowMesh->SetUsingAbsoluteScale(true);
	MatchGlowMesh->SetWorldScale3D(FVector(0.008f));
	MatchZone->SetUsingAbsoluteScale(true);
}

void AFrontiersFirearm::BeginPlay()
{
	Super::BeginPlay();
	ApplyArt();
	MuzzleZone->OnComponentBeginOverlap.AddDynamic(this, &AFrontiersFirearm::OnMuzzleOverlap);
	PanZone->OnComponentBeginOverlap.AddDynamic(this, &AFrontiersFirearm::OnPanOverlap);
	MatchZone->OnComponentBeginOverlap.AddDynamic(this, &AFrontiersFirearm::OnMatchOverlap);
	if (Lock == EFirearmLock::Flintlock)
	{
		SerpentineMesh->SetVisibility(true); // reads as the cock
		MatchGlowMesh->SetVisibility(false);
	}
	UpdateLockVisuals();
	UpdateSlowTimer();
}

void AFrontiersFirearm::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearAllTimersForObject(this);
	}
	Super::EndPlay(EndPlayReason);
}

// ---------------------------------------------------------------------------------------------
// State helpers
// ---------------------------------------------------------------------------------------------

float AFrontiersFirearm::MuzzleUp() const
{
	return FVector::DotProduct(GetActorForwardVector(), FVector::UpVector);
}

bool AFrontiersFirearm::IsReadyToFire() const
{
	if (State.Condition <= 0.f || !State.bPowder || !State.bPanPrimed) return false;
	return Lock == EFirearmLock::Matchlock ? (State.bMatchLit && State.bPanCoverOpen) : (State.bCocked && !State.bPanCoverOpen);
}

void AFrontiersFirearm::Step(EReloadStep S, bool bHaptic)
{
	OnReloadStep.Broadcast(this, S);
	ReceiveReloadStep(S);
	UE_LOG(LogTemp, Verbose, TEXT("%s step %s"), *GetName(), *StaticEnum<EReloadStep>()->GetNameStringByValue(static_cast<int64>(S)));
	if (S == EReloadStep::Fired || S == EReloadStep::Click)
	{
		UE_LOG(LogTemp, Log, TEXT("%s: %s"), *GetName(), S == EReloadStep::Fired ? TEXT("FIRED") : TEXT("click (no shot)"));
	}
	UpdatePanPowder();
	if (bHaptic) PulseHeldHands(0.25f, 0.03f);
	if (LoadStepSound && S != EReloadStep::Fired)
	{
		UGameplayStatics::PlaySoundAtLocation(this, LoadStepSound, PanZone->GetComponentLocation(), 0.6f, FMath::FRandRange(0.9f, 1.1f));
	}
}

bool AFrontiersFirearm::ReceivePowder(bool bPan, float Amount, AReloadTool* From)
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	auto Reject = [&](EReloadStep S)
	{
		if (Now - LastPourRejectTime > 1.5f) { LastPourRejectTime = Now; Step(S); }
		return false;
	};
	if (!bPan)
	{
		// The tail of a charge that already did its job still goes down the barrel.
		if (State.bPowder && Now - PowderLoadedTime < 1.5f) return true;
		if (MuzzleUp() < Tuning.MuzzleUpDot || State.bPowder || State.bBall) return Reject(EReloadStep::PowderRejected);
		PourAccum += Amount;
		PulseHeldHands(0.05f, 0.02f);	// a faint trickle in the musket hand
		if (PourAccum >= 0.75f)
		{
			State.bPowder = true;
			PourAccum = 0.f;
			PowderLoadedTime = Now;
			Step(EReloadStep::PowderPoured);
		}
		return true;
	}
	if (!State.bPanCoverOpen || State.bPanPrimed) return Reject(EReloadStep::PanRejected);
	PanAccum = FMath::Min(1.f, PanAccum + Amount);
	UpdatePanPowder();
	if (PanAccum >= 1.f)
	{
		State.bPanPrimed = true;
		PanAccum = 0.f;
		Step(EReloadStep::PanPrimed);
		return true;
	}
	return false;	// the flask spends a use only when the pan is full
}

void AFrontiersFirearm::UpdatePanPowder()
{
	if (!PanPowderMesh) return;
	const float A = State.bPanPrimed ? 1.f : PanAccum;
	PanPowderMesh->SetVisibility(A > 0.02f);
	PanPowderMesh->SetRelativeScale3D(FVector(0.011f, 0.011f, 0.004f) * FMath::Max(A, 0.05f));
}

FString AFrontiersFirearm::GetNextStepHint() const
{
	const bool bFlint = Lock == EFirearmLock::Flintlock;
	const FFirearmState& S = State;
	FString Next;
	if (S.bWet) Next = TEXT("Powder is WET: it will not fire until dry");
	else if (S.Condition <= 0.f) Next = TEXT("Broken: the lock needs repair");
	else if (!S.bPowder) Next = TEXT("1. POWDER: muzzle up. Take a charger from your chest,\npull the trigger to uncap it, tip it over the muzzle");
	else if (!S.bBall) Next = TEXT("2. BALL: take one from the shot bag (right hip)\nand drop it down the muzzle");
	else if (S.RamStrokes < Tuning.RamStrokesRequired)
		Next = FString::Printf(TEXT("3. RAM: push the scouring stick down the muzzle\nand back out (%d more)"), Tuning.RamStrokesRequired - S.RamStrokes);
	else if (!S.bPanPrimed)
	{
		if (bFlint && !S.bCocked) Next = TEXT("4. COCK: press A / X");
		else if (!S.bPanCoverOpen) Next = bFlint ? TEXT("4. OPEN the frizzen: press A / X") : TEXT("4. OPEN the pan: press A / X");
		else Next = TEXT("4. PRIME: tip the priming flask over the open pan");
	}
	else if (bFlint && S.bPanCoverOpen) Next = TEXT("5. CLOSE the frizzen: press A / X");
	else if (bFlint && !S.bCocked) Next = TEXT("5. COCK: press A / X");
	else if (!bFlint && !S.bMatchLit) Next = TEXT("5. MATCH: touch the match cord to a fire");
	else if (!bFlint && !S.bPanCoverOpen) Next = TEXT("5. OPEN the pan: press A / X");
	else Next = TEXT("READY: hold the wrist, aim, squeeze the trigger");
	auto Box = [](bool b) { return b ? TEXT("[x]") : TEXT("[ ]"); };
	const FString Progress = FString::Printf(TEXT("%s powder  %s ball  %s rammed  %s primed%s"),
		Box(S.bPowder), Box(S.bBall), Box(S.RamStrokes >= Tuning.RamStrokesRequired), Box(S.bPanPrimed),
		bFlint ? *FString::Printf(TEXT("  %s cocked"), Box(S.bCocked)) : *FString::Printf(TEXT("  %s match"), Box(S.bMatchLit)));
	return Next + TEXT("\n") + Progress;
}

void AFrontiersFirearm::PulseHeldHands(float Amplitude, float Seconds)
{
	TInlineComponentArray<UGrabbableComponent*> Grips(this);
	for (UGrabbableComponent* G : Grips)
	{
		if (UFrontiersHandComponent* H = G->GetHoldingHand())
		{
			H->PlayHaptic(Amplitude, Seconds);
		}
	}
}

void AFrontiersFirearm::ConsumeTool(AReloadTool* Tool)
{
	if (!Tool) return;
	if (Tool->UsesRemaining > 0)
	{
		--Tool->UsesRemaining;
		return;
	}
	if (Tool->UsesRemaining < 0) return; // unlimited
	UGrabbableComponent::ReleaseAll(Tool);
	Tool->Destroy();
}

void AFrontiersFirearm::SetPanCover(bool bOpen)
{
	if (State.bPanCoverOpen == bOpen) return;
	State.bPanCoverOpen = bOpen;
	Step(bOpen ? EReloadStep::PanCoverOpened : EReloadStep::PanCoverClosed);
	UpdateLockVisuals();
}

void AFrontiersFirearm::UpdateLockVisuals()
{
	PanCoverMesh->SetRelativeRotation(State.bPanCoverOpen ? PanCoverOpenRotation : FRotator::ZeroRotator);
	const bool bLock = Lock == EFirearmLock::Matchlock;
	MatchGlowMesh->SetVisibility(bLock && State.bMatchLit);
	float Pitch = SerpentineRestPitch;
	if (bSerpentineDown) Pitch = SerpentineFirePitch;
	else if (!bLock && State.bCocked) Pitch = SerpentineCockedPitch;
	SerpentineMesh->SetRelativeRotation(FRotator(Pitch, 0.f, 0.f));
}

void AFrontiersFirearm::UpdateSlowTimer()
{
	// The 4 Hz check only runs while it matters: held, burning match, or a loose ball in the barrel.
	const bool bNeeded = UGrabbableComponent::IsActorHeld(this) || State.bMatchLit;
	FTimerManager& TM = GetWorldTimerManager();
	if (bNeeded && !TM.IsTimerActive(SlowTickTimer))
	{
		TM.SetTimer(SlowTickTimer, this, &AFrontiersFirearm::SlowTick, 0.25f, true);
	}
	else if (!bNeeded && TM.IsTimerActive(SlowTickTimer))
	{
		TM.ClearTimer(SlowTickTimer);
	}
}

void AFrontiersFirearm::SlowTick()
{
	const float Dt = 0.25f;
	if (State.bMatchLit)
	{
		State.MatchSecondsLeft -= Dt;
		if (State.MatchSecondsLeft <= 0.f)
		{
			State.bMatchLit = false;
			Step(EReloadStep::MatchOut, false);
			UpdateLockVisuals();
		}
	}

	const float Up = MuzzleUp();
	// A loose (unrammed) ball rolls out if the muzzle points down.
	if (State.bBall && State.RamStrokes < Tuning.RamStrokesRequired && Up < -0.6f)
	{
		State.bBall = false;
		State.RamStrokes = 0;
		if (UFrontiersItemRegistry* Reg = UFrontiersItemRegistry::Get(this))
		{
			Reg->SpawnItemActor(FrontiersItems::MusketBall, 1, FTransform(Muzzle->GetComponentLocation() - FVector(0, 0, 3)));
		}
		Step(EReloadStep::BallRolledOut);
	}

	// Priming falls out of an open pan held on its side or upside down.
	if (State.bPanPrimed && State.bPanCoverOpen && GetActorUpVector().Z < -0.1f)
	{
		State.bPanPrimed = false;
		Step(EReloadStep::PrimingSpilled);
	}

	UpdateSlowTimer();
}

// ---------------------------------------------------------------------------------------------
// Loading
// ---------------------------------------------------------------------------------------------

void AFrontiersFirearm::OnMuzzleOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	AReloadTool* Tool = Cast<AReloadTool>(OtherActor);
	if (Tool && OtherComp == Tool->Tip)
	{
		HandleMuzzleTool(Tool);
	}
}

void AFrontiersFirearm::OnPanOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	AReloadTool* Tool = Cast<AReloadTool>(OtherActor);
	if (Tool && OtherComp == Tool->Tip)
	{
		HandlePanTool(Tool);
	}
}

void AFrontiersFirearm::OnMatchOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (Lock == EFirearmLock::Matchlock && OtherActor && OtherActor->ActorHasTag(FrontiersTags::Fire))
	{
		LightMatch();
	}
}

void AFrontiersFirearm::LightMatch()
{
	if (Lock != EFirearmLock::Matchlock) return;
	const bool bWasLit = State.bMatchLit;
	State.bMatchLit = true;
	State.MatchSecondsLeft = Tuning.MatchBurnSeconds;
	if (!bWasLit) Step(EReloadStep::MatchLit);
	UpdateLockVisuals();
	UpdateSlowTimer();
}

void AFrontiersFirearm::HandleMuzzleTool(AReloadTool* Tool)
{
	const bool bUp = MuzzleUp() >= Tuning.MuzzleUpDot;
	switch (Tool->ToolType)
	{
	case EReloadToolType::PowderCharge:
		if (Tool->bPours) return;	// 0.3.41: poured grain by grain (AReloadTool::Tick -> ReceivePowder), not by touch
		if (!UGrabbableComponent::IsActorHeld(Tool)) return; // must be poured deliberately
		if (!bUp || State.bPowder || State.bBall)
		{
			Step(EReloadStep::PowderRejected);
			return;
		}
		State.bPowder = true;
		ConsumeTool(Tool);
		Step(EReloadStep::PowderPoured);
		break;

	case EReloadToolType::Ball:
		if (!bUp || State.bBall)
		{
			Step(EReloadStep::BallRejected);
			return;
		}
		// A ball without powder is allowed (a classic mistake); it can be shaken out muzzle-down before ramming.
		State.bBall = true;
		State.RamStrokes = 0;
		ConsumeTool(Tool);
		Step(EReloadStep::BallSeated);
		break;

	case EReloadToolType::Ramrod:
	{
		if (!UGrabbableComponent::IsActorHeld(Tool)) return;
		const float Now = GetWorld()->GetTimeSeconds();
		if (Now - LastRamTime < 0.15f) return;
		LastRamTime = Now;
		if (State.bBall)
		{
			if (State.RamStrokes < Tuning.RamStrokesRequired)
			{
				++State.RamStrokes;
				Step(State.RamStrokes >= Tuning.RamStrokesRequired ? EReloadStep::Rammed : EReloadStep::RamStroke);
			}
		}
		else if (!State.bPowder && State.Fouling > 0.f)
		{
			State.Fouling = FMath::Max(0.f, State.Fouling - Tuning.FoulingCleanedPerStroke);
			Step(EReloadStep::CleaningStroke);
		}
		break;
	}

	default:
		break;
	}
}

void AFrontiersFirearm::HandlePanTool(AReloadTool* Tool)
{
	if (Tool->ToolType != EReloadToolType::PrimingFlask) return;
	if (Tool->bPours) return;	// poured (ReceivePowder)
	if (!UGrabbableComponent::IsActorHeld(Tool)) return;
	if (!State.bPanCoverOpen || State.bPanPrimed || Tool->UsesRemaining == 0)
	{
		Step(EReloadStep::PanRejected);
		return;
	}
	State.bPanPrimed = true;
	ConsumeTool(Tool);
	Step(EReloadStep::PanPrimed);
}

// ---------------------------------------------------------------------------------------------
// Firing
// ---------------------------------------------------------------------------------------------

void AFrontiersFirearm::OnPrimaryButton_Implementation(UFrontiersHandComponent* Hand)
{
	if (Lock == EFirearmLock::Matchlock)
	{
		SetPanCover(!State.bPanCoverOpen);
		return;
	}
	// Flintlock: A/X cocks; if already cocked it opens/closes the frizzen for priming.
	if (!State.bCocked)
	{
		State.bCocked = true;
		Step(EReloadStep::Cocked);
		UpdateLockVisuals();
	}
	else
	{
		SetPanCover(!State.bPanCoverOpen);
	}
}

void AFrontiersFirearm::OnTriggerPressed_Implementation(UFrontiersHandComponent* Hand)
{
	// Only the hand on the wrist works the trigger.
	if (!Hand || WristGrip->GetHoldingHand() != Hand || bIgnitionPending) return;
	PullTrigger();
}

void AFrontiersFirearm::PullTrigger()
{
	if (bIgnitionPending) return;
	if (LockClickSound) UGameplayStatics::PlaySoundAtLocation(this, LockClickSound, PanZone->GetComponentLocation(), 0.5f);

	if (State.Condition <= 0.f)
	{
		Step(EReloadStep::Click);
		return;
	}

	if (Lock == EFirearmLock::Matchlock)
	{
		bSerpentineDown = true;
		UpdateLockVisuals();
		GetWorldTimerManager().SetTimer(SerpentineResetTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			bSerpentineDown = false;
			UpdateLockVisuals();
		}), 0.3f, false);

		if (!State.bMatchLit || !State.bPanCoverOpen || !State.bPanPrimed)
		{
			Step(EReloadStep::Click);
			return;
		}
		IgnitePan();
		return;
	}

	// Flintlock
	if (!State.bCocked)
	{
		Step(EReloadStep::Click);
		return;
	}
	State.bCocked = false;
	const bool bCoverWasClosed = !State.bPanCoverOpen;
	State.bPanCoverOpen = true; // the blow throws the frizzen open
	UpdateLockVisuals();
	if (!bCoverWasClosed || !State.bPanPrimed || FMath::FRand() > Tuning.SparkChance * FMath::Clamp(State.Condition + 0.2f, 0.f, 1.f))
	{
		Step(EReloadStep::Click);
		return;
	}
	IgnitePan();
}

void AFrontiersFirearm::IgnitePan()
{
	State.bPanPrimed = false;
	if (PanFlashFX)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, PanFlashFX, PanZone->GetComponentLocation(), GetActorRotation(), FVector(1.f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (PanFlashSound) UGameplayStatics::PlaySoundAtLocation(this, PanFlashSound, PanZone->GetComponentLocation());
	PulseHeldHands(0.35f, 0.05f);

	const float FlashChance = State.bWet ? Tuning.WetFlashInPanChance
		: Tuning.FlashInPanBaseChance + State.Fouling * Tuning.FlashInPanPerFouling + (1.f - State.Condition) * 0.2f;

	if (!State.bPowder || FMath::FRand() < FlashChance)
	{
		Step(EReloadStep::FlashInPan);
		return;
	}

	float Delay = FMath::FRandRange(Tuning.IgnitionDelayMin, Tuning.IgnitionDelayMax);
	if (Lock == EFirearmLock::Flintlock) Delay *= 0.6f;
	if (FMath::FRand() < Tuning.HangFireChance) Delay += FMath::FRandRange(0.3f, Tuning.HangFireExtraDelayMax);

	bIgnitionPending = true;
	GetWorldTimerManager().SetTimer(IgnitionTimer, this, &AFrontiersFirearm::Discharge, Delay, false);
}

void AFrontiersFirearm::Discharge()
{
	bIgnitionPending = false;
	if (!State.bPowder) return;

	const FVector MuzzleLoc = Muzzle->GetComponentLocation();
	const FVector Forward = GetActorForwardVector();

	if (State.bBall)
	{
		const float VelScale = State.RamStrokes >= Tuning.RamStrokesRequired ? 1.f : Tuning.UnrammedVelocityScale;
		const FVector Dir = FMath::VRandCone(Forward, FMath::DegreesToRadians(Tuning.SpreadDegrees));
		if (UFrontiersBallisticsSubsystem* Ballistics = GetWorld()->GetSubsystem<UFrontiersBallisticsSubsystem>())
		{
			FBallisticShot Shot;
			Shot.Origin = MuzzleLoc;
			Shot.VelocityCmS = Dir * Tuning.MuzzleVelocityMS * 100.f * VelScale;
			Shot.MassKg = Tuning.BallMassKg;
			Shot.DiameterM = Tuning.BallDiameterM;
			Shot.DragCoefficient = Tuning.DragCoefficient;
			Shot.BaseDamage = Tuning.BaseDamage;
			Shot.Causer = this;
			APawn* HolderPawn = nullptr;
			if (UFrontiersHandComponent* H = WristGrip->GetHoldingHand()) HolderPawn = Cast<APawn>(H->GetOwner());
			Shot.Instigator = HolderPawn;
			Ballistics->FireBall(Shot);
		}
	}

	if (MuzzleSmokeFX)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, MuzzleSmokeFX, MuzzleLoc, Forward.Rotation(), FVector(1.f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (ShotSounds.Num() > 0)
	{
		USoundBase* S = ShotSounds[FMath::RandRange(0, ShotSounds.Num() - 1)];
		if (S) UGameplayStatics::PlaySoundAtLocation(this, S, MuzzleLoc, 1.f, FMath::FRandRange(0.94f, 1.06f));
	}

	// Recoil: kick the weighted grip, rumble both hands.
	WristGrip->AddKick(Tuning.RecoilBackCm, Tuning.RecoilPitchDeg);
	PulseHeldHands(Tuning.FireHapticAmplitude, Tuning.FireHapticSeconds);
	if (!UGrabbableComponent::IsActorHeld(this) && Body->IsSimulatingPhysics())
	{
		Body->AddImpulse(-Forward * Tuning.MuzzleVelocityMS * Tuning.BallMassKg * 100.f);
	}

	State.Fouling = FMath::Clamp(State.Fouling + Tuning.FoulingPerShot, 0.f, 1.f);
	State.Condition = FMath::Clamp(State.Condition - Tuning.WearPerShot, 0.f, 1.f);
	State.bPowder = false;
	State.bBall = false;
	State.RamStrokes = 0;
	Step(EReloadStep::Fired, false);
}

// ---------------------------------------------------------------------------------------------
// Interactable
// ---------------------------------------------------------------------------------------------

void AFrontiersFirearm::OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip)
{
	UpdateSlowTimer();
}

void AFrontiersFirearm::OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* Grip)
{
	// Timer state is re-evaluated on the next slow tick (the hand has not cleared its grip yet).
	GetWorldTimerManager().SetTimerForNextTick(this, &AFrontiersFirearm::UpdateSlowTimer);
}

FString AFrontiersFirearm::DescribeState() const
{
	const TCHAR* LockName = Lock == EFirearmLock::Matchlock ? TEXT("Matchlock") : TEXT("Flintlock");
	FString S = FString::Printf(TEXT("%s  pwd:%s ball:%s ram:%d/%d pan:%s %s"),
		LockName,
		State.bPowder ? TEXT("Y") : TEXT("-"),
		State.bBall ? TEXT("Y") : TEXT("-"),
		State.RamStrokes, Tuning.RamStrokesRequired,
		State.bPanPrimed ? TEXT("primed") : TEXT("empty"),
		State.bPanCoverOpen ? TEXT("open") : TEXT("shut"));
	if (Lock == EFirearmLock::Matchlock)
	{
		S += State.bMatchLit ? FString::Printf(TEXT(" match:%.0fs"), State.MatchSecondsLeft) : TEXT(" match:out");
	}
	else
	{
		S += State.bCocked ? TEXT(" cocked") : TEXT(" down");
	}
	S += FString::Printf(TEXT(" foul:%.0f%% cond:%.0f%%"), State.Fouling * 100.f, State.Condition * 100.f);
	return S;
}

void AFrontiersFirearm::PostRestoreFromSave()
{
	bIgnitionPending = false;
	bSerpentineDown = false;
	UpdateLockVisuals();
	UpdateSlowTimer();
}

FString AFrontiersFirearm::GetInteractionHint_Implementation() const
{
	// neb 2026-11-30: "the instructions weren't really clear". Words, not the state dump (DescribeState is for logs).
	return GetNextStepHint();
}

void AFrontiersFirearm::DebugLockStage(int32 Stage)
{
	GetWorldTimerManager().ClearTimer(SerpentineResetTimer);
	bSerpentineDown = false;
	if (Stage == 0)
	{
		State.bPanCoverOpen = false;
		State.bCocked = false;
	}
	else if (Stage == 1)
	{
		State.bPanCoverOpen = true;
	}
	else if (Stage == 2)
	{
		if (Lock == EFirearmLock::Matchlock) bSerpentineDown = true;
		else State.bCocked = true;
	}
	else
	{
		State.bPowder = true;
		State.bBall = true;
		State.RamStrokes = 3;
		State.bPanPrimed = true;
		State.Condition = 1.f;
		if (Lock == EFirearmLock::Matchlock)
		{
			State.bMatchLit = true;
			State.MatchSecondsLeft = 600.f;
			State.bPanCoverOpen = true;
		}
		else
		{
			State.bCocked = true;
			State.bPanCoverOpen = false;
		}
		UpdateLockVisuals();
		PullTrigger();
		GetWorldTimerManager().ClearTimer(SerpentineResetTimer);   // hold the fired pose for the shot
		if (Lock == EFirearmLock::Matchlock) bSerpentineDown = true;
	}
	UpdateLockVisuals();
	const FVector Tip = SerpentineMesh->GetComponentTransform().TransformPosition(MatchTipLocal);
	UE_LOG(LogTemp, Log, TEXT("f1650.Gun.Test %s stage %d: serpentine/cock pitch %.0f, pan cover %s, match tip to pan %.1f cm, cover open %d, cocked %d, %s"),
		Lock == EFirearmLock::Matchlock ? TEXT("matchlock") : TEXT("flintlock"), Stage,
		SerpentineMesh->GetRelativeRotation().Pitch, *PanCoverMesh->GetRelativeRotation().ToCompactString(),
		FVector::Dist(Tip, PanZone->GetComponentLocation()), State.bPanCoverOpen, State.bCocked, *DescribeState());
}
