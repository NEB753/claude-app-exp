#include "Weapons/ReloadTool.h"
#include "Weapons/PowderStream.h"
#include "Weapons/FrontiersFirearm.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Inventory/FrontiersItemTypes.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

AReloadTool::AReloadTool()
{
	Tip = CreateDefaultSubobject<USphereComponent>(TEXT("Tip"));
	Tip->SetupAttachment(Mesh);
	Tip->SetUsingAbsoluteScale(true); // the root mesh is scaled; keep the sensor radius in real cm
	Tip->InitSphereRadius(2.f);
	Tip->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	Tip->SetGenerateOverlapEvents(true);
	Tip->SetCanEverAffectNavigation(false);

	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;	// only while held
	Stream = CreateDefaultSubobject<UPowderStreamComponent>(TEXT("Stream"));
	Stream->SetupAttachment(Mesh);
	CapMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CapMesh"));
	CapMesh->SetupAttachment(Mesh);
	CapMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CapMesh->SetCastShadow(false);
	CapMesh->SetVisibility(false);
}

void AReloadTool::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyArt();
}

void AReloadTool::BeginPlay()
{
	Super::BeginPlay();
	ApplyArt();
}

void AReloadTool::ApplyArt()
{
	if (!ArtMesh)
	{
		return;
	}
	bUseRegistryMesh = false;
	if (Mesh->GetStaticMesh() != ArtMesh)
	{
		Mesh->SetStaticMesh(ArtMesh);
	}
	Mesh->SetRelativeScale3D(FVector::OneVector);
	Mesh->EmptyOverrideMaterials(); // the art mesh carries the atlas material
	Tip->SetRelativeLocation(ArtTipLocal);
	// Charger with a separate cap: the capless body plus the cap on top (a Blueprint may still name the one-piece art).
	if (CapMesh->GetStaticMesh() && BodyArt)
	{
		if (Mesh->GetStaticMesh() != BodyArt) Mesh->SetStaticMesh(BodyArt);
		CapMesh->SetVisibility(true);
		CapAnim = bCapOpen ? 1.f : 0.f;
		CapMesh->SetRelativeLocationAndRotation(CapClosedLocal + FVector(1.6f, 0.f, 2.6f) * CapAnim, FRotator(-70.f * CapAnim, 0.f, 0.f));
	}
}

void AReloadTool::SetCapOpen(bool bOpen)
{
	if (bCapOpen == bOpen) return;
	bCapOpen = bOpen;
	if (UFrontiersHandComponent* H = UGrabbableComponent::GetPrimaryHand(this)) H->PlayHaptic(0.25f, 0.03f);
	SetActorTickEnabled(true);	// animate the cap even if dropped
}

void AReloadTool::OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip)
{
	if (bPours) SetActorTickEnabled(true);
}

void AReloadTool::OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip)
{
	bPouringNow = false;
}

void AReloadTool::OnTriggerPressed_Implementation(UFrontiersHandComponent* Hand)
{
	if (ToolType == EReloadToolType::PowderCharge) SetCapOpen(!bCapOpen);
}

void AReloadTool::OnPrimaryButton_Implementation(UFrontiersHandComponent* Hand)
{
	if (ToolType == EReloadToolType::PowderCharge) SetCapOpen(!bCapOpen);
}

AFrontiersFirearm* AReloadTool::FindTarget() const
{
	// An explicit query (only while pouring), so it doesn't depend on overlap events having been refreshed.
	UWorld* World = GetWorld();
	if (!World) return nullptr;
	TArray<FOverlapResult> Hits;
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	Obj.AddObjectTypesToQuery(ECC_PhysicsBody);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersPour), false, this);
	World->OverlapMultiByObjectType(Hits, Tip->GetComponentLocation(), FQuat::Identity, Obj, FCollisionShape::MakeSphere(Tip->GetScaledSphereRadius() + 1.f), Q);
	for (const FOverlapResult& H : Hits)
	{
		UPrimitiveComponent* C = H.GetComponent();
		AFrontiersFirearm* Gun = C ? Cast<AFrontiersFirearm>(C->GetOwner()) : nullptr;
		if (!Gun) continue;
		if (ToolType == EReloadToolType::PowderCharge && C == Gun->MuzzleZone) return Gun;
		if (ToolType == EReloadToolType::PrimingFlask && C == Gun->PanZone) return Gun;
	}
	return nullptr;
}

void AReloadTool::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bHeld = UGrabbableComponent::IsActorHeld(this);

	// Cap: slides up its cords and tips back (0.15 s).
	bool bCapMoving = false;
	if (CapMesh->IsVisible())
	{
		const float Want = bCapOpen ? 1.f : 0.f;
		if (!FMath::IsNearlyEqual(CapAnim, Want, 1e-3f))
		{
			CapAnim = FMath::FInterpConstantTo(CapAnim, Want, DeltaSeconds, 1.f / 0.15f);
			CapMesh->SetRelativeLocationAndRotation(CapClosedLocal + FVector(1.6f, 0.f, 2.6f) * CapAnim, FRotator(-70.f * CapAnim, 0.f, 0.f));
			bCapMoving = true;
		}
	}

	// Pour when the spout points down (more than ~20 degrees below level).
	const FVector Spout = (Tip->GetComponentLocation() - Mesh->GetComponentLocation()).GetSafeNormal();
	const bool bHasPowder = ToolType == EReloadToolType::PrimingFlask ? UsesRemaining != 0 : Fill > 0.f;
	bPouringNow = bHeld && bPours && bCapOpen && bHasPowder && Spout.Z < -0.35f;
	if (bPouringNow)
	{
		const float Amount = DeltaSeconds / FMath::Max(PourSeconds, 0.05f);
		Stream->Emit(Tip->GetComponentLocation(), Spout, DeltaSeconds);
		AFrontiersFirearm* Gun = FindTarget();
		if (ToolType == EReloadToolType::PowderCharge)
		{
			Fill = FMath::Max(0.f, Fill - Amount);
			const bool bTaken = Gun && Gun->ReceivePowder(false, Amount, this);
			if (!bTaken) SpilledWhileOpen += Amount;
			if (Fill <= 0.f)
			{
				// Spent: the empty charger is let go and goes (the bandolier hands out a fresh one).
				UGrabbableComponent::ReleaseAll(this);
				SetLifeSpan(0.6f);
				SetActorTickEnabled(true);
			}
		}
		else if (Gun && Gun->ReceivePowder(true, Amount, this))
		{
			if (UsesRemaining > 0) --UsesRemaining;	// one priming taken
		}
	}

	const bool bGrains = Stream->IsComponentTickEnabled();
	if (!bHeld && !bCapMoving && !bGrains && GetLifeSpan() <= 0.f) SetActorTickEnabled(false);
}

FString AReloadTool::GetInteractionHint_Implementation() const
{
	switch (ToolType)
	{
	case EReloadToolType::PowderCharge:
		if (!bCapOpen) return TEXT("Charger: pull the trigger to take the cap off");
		return FString::Printf(TEXT("Charger %d%%: tip it over the muzzle to pour (musket muzzle up)"), FMath::RoundToInt(Fill * 100.f));
	case EReloadToolType::Ball: return TEXT("Ball: drop it into the muzzle");
	case EReloadToolType::Ramrod: return TEXT("Scouring stick: push it down the muzzle and pull it back, twice");
	case EReloadToolType::PrimingFlask: return FString::Printf(TEXT("Priming flask (%d): tip it over the OPEN pan"), UsesRemaining);
	}
	return FString();
}

APowderChargeTool::APowderChargeTool()
{
	ToolType = EReloadToolType::PowderCharge;
	ItemId = FrontiersItems::PowderCharge;
	// Spout at the top of the charger. Mesh scale comes from the registry (cylinder 100 cm tall, scaled).
	Tip->SetRelativeLocation(FVector(0.f, 0.f, 50.f));
	Tags.Add(FName(TEXT("Ammunition")));
	// 0.3.35 (neb: a grey world-grid cylinder appeared in the hand): charges spawned from the bandolier by the item
	// registry are this C++ class, not BP_PowderCharge, so give it the apostle charger art directly.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Charger(TEXT("/Game/Art/Weapons/SM_Kit_ApostleCharge.SM_Kit_ApostleCharge"));
	if (Charger.Succeeded())
	{
		ArtMesh = Charger.Object;
		ArtTipLocal = FVector(0.f, 0.f, 8.f);
	}
	// 0.3.41: capless body + separate cap (gen_guns apostle part=body / cap). Without them the charger opens unseen.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Body(TEXT("/Game/Art/Weapons/SM_Kit_ApostleBody.SM_Kit_ApostleBody"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cap(TEXT("/Game/Art/Weapons/SM_Kit_ApostleCap.SM_Kit_ApostleCap"));
	if (Body.Succeeded() && Cap.Succeeded())
	{
		BodyArt = Body.Object;
		CapMesh->SetStaticMesh(Cap.Object);
	}
	bPours = true;
	bCapOpen = false;
	PourSeconds = 0.8f;
	ArtTipLocal = FVector(0.f, 0.f, 6.2f);	// the spout lip, under the cap
}

AMusketBallTool::AMusketBallTool()
{
	ToolType = EReloadToolType::Ball;
	ItemId = FrontiersItems::MusketBall;
	Tip->SetRelativeLocation(FVector::ZeroVector);
	Tip->SetSphereRadius(1.5f);
	Tags.Add(FName(TEXT("Ammunition")));
}

ARamrodTool::ARamrodTool()
{
	ToolType = EReloadToolType::Ramrod;
	ItemId = NAME_None;
	bUseRegistryMesh = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Cyl.Succeeded()) Mesh->SetStaticMesh(Cyl.Object);
	Mesh->SetRelativeScale3D(FVector(0.012f, 0.012f, 1.1f));
	// Tip at the far end of the 110 cm rod (in unscaled cylinder space +50).
	Tip->SetRelativeLocation(FVector(0.f, 0.f, 48.f));
	Grip->GrabRadius = 40.f;
	Grip->HandPose = EFrontiersHandPose::Fist;
	Tags.Add(FName(TEXT("Ramrod")));
}

APrimingFlaskTool::APrimingFlaskTool()
{
	ToolType = EReloadToolType::PrimingFlask;
	ItemId = NAME_None;
	bUseRegistryMesh = false;
	UsesRemaining = 30;
	bPours = true;
	bCapOpen = true;
	PourSeconds = 0.35f;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	if (Cone.Succeeded()) Mesh->SetStaticMesh(Cone.Object);
	Mesh->SetRelativeScale3D(FVector(0.07f, 0.07f, 0.12f));
	Tip->SetRelativeLocation(FVector(0.f, 0.f, 50.f));
	Tags.Add(FName(TEXT("Flask")));
}
