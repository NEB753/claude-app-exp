#include "Weapons/ReloadTool.h"
#include "Inventory/FrontiersItemTypes.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/SphereComponent.h"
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
}

FString AReloadTool::GetInteractionHint_Implementation() const
{
	switch (ToolType)
	{
	case EReloadToolType::PowderCharge: return TEXT("Powder charge: pour into muzzle (muzzle up)");
	case EReloadToolType::Ball: return TEXT("Ball: drop into muzzle");
	case EReloadToolType::Ramrod: return TEXT("Ramrod: stroke into muzzle");
	case EReloadToolType::PrimingFlask: return FString::Printf(TEXT("Priming flask (%d): touch open pan"), UsesRemaining);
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
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	if (Cone.Succeeded()) Mesh->SetStaticMesh(Cone.Object);
	Mesh->SetRelativeScale3D(FVector(0.07f, 0.07f, 0.12f));
	Tip->SetRelativeLocation(FVector(0.f, 0.f, 50.f));
	Tags.Add(FName(TEXT("Flask")));
}
