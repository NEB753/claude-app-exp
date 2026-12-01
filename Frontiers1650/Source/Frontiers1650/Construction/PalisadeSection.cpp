#include "Construction/PalisadeSection.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Core/FrontiersTypes.h"
#include "Inventory/FrontiersItemTypes.h"
#include "UObject/ConstructorHelpers.h"

APalisadeSection::APalisadeSection()
{
	DisplayName = FText::FromString(TEXT("Palisade section"));
	FResourceCost LogCost;
	LogCost.ItemId = FrontiersItems::Log;
	LogCost.Count = 6;
	Cost.Add(LogCost);
	MaxHealth = 360.f;
	RepairPerItem = 70.f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	const float Width = LogCount * LogDiameter;
	Footprint->SetBoxExtent(FVector(Width * 0.5f, LogDiameter * 0.6f, LogHeight * 0.5f));

	Logs = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Logs"));
	Logs->SetupAttachment(Footprint);
	if (Cyl.Succeeded()) Logs->SetStaticMesh(Cyl.Object);
	// bark, not the engine's grey grid
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Bark(TEXT("/Game/Materials/Props/MI_Prop_Bark.MI_Prop_Bark"));
	if (Bark.Succeeded()) Logs->SetMaterial(0, Bark.Object);
	Logs->SetCollisionProfileName(TEXT("BlockAll"));
	Logs->SetMobility(EComponentMobility::Movable);
	Logs->SetCullDistances(0, 9000);
	Logs->NumCustomDataFloats = 0;

	SnapLeft = CreateDefaultSubobject<USceneComponent>(TEXT("SnapLeft"));
	SnapLeft->SetupAttachment(Footprint);
	SnapLeft->SetRelativeLocation(FVector(-Width * 0.5f, 0.f, -LogHeight * 0.5f));
	SnapLeft->ComponentTags.Add(FrontiersTags::Snap);

	SnapRight = CreateDefaultSubobject<USceneComponent>(TEXT("SnapRight"));
	SnapRight->SetupAttachment(Footprint);
	SnapRight->SetRelativeLocation(FVector(Width * 0.5f, 0.f, -LogHeight * 0.5f));
	SnapRight->ComponentTags.Add(FrontiersTags::Snap);
}

void APalisadeSection::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	RefreshVisuals();
}

FTransform APalisadeSection::LogTransform(int32 Index, float LeanDeg, bool bVisible) const
{
	// Footprint origin is the box centre; logs stand on the bottom face.
	const float Width = LogCount * LogDiameter;
	const float X = -Width * 0.5f + LogDiameter * (Index + 0.5f);
	const float BaseZ = -LogHeight * 0.5f;
	// Basic cylinder: 100 cm tall, 100 cm diameter, pivot at centre.
	const FVector Scale = bVisible ? FVector(LogDiameter / 100.f, LogDiameter / 100.f, LogHeight / 100.f) : FVector(0.001f);
	const FRotator Rot(0.f, 0.f, LeanDeg);
	const FVector Centre = FVector(X, 0.f, BaseZ) + Rot.RotateVector(FVector(0.f, 0.f, LogHeight * 0.5f));
	return FTransform(Rot, Centre, Scale);
}

void APalisadeSection::RefreshVisuals()
{
	if (!Logs) return;
	Logs->ClearInstances();

	const bool bBuilt = BuildState == EStructureState::Built;
	const int32 Stage = GetDamageStage();
	// While a Blueprint, logs appear as they are delivered (and as a full set for the preview ghost).
	const int32 Shown = bIsPreview ? LogCount : (bBuilt ? LogCount : FMath::RoundToInt(GetBuildProgress() * LogCount));

	// Predefined damage pattern: which logs lean / are missing per stage.
	static const int32 Lean1[] = { 1, 4 };
	static const int32 Missing2[] = { 2, 3, 5 };

	for (int32 i = 0; i < LogCount; ++i)
	{
		bool bVisible = i < Shown;
		float Lean = 0.f;
		if (bBuilt && Stage >= 1)
		{
			for (int32 L : Lean1) if (L == i) Lean = (i % 2 ? 14.f : -11.f);
		}
		if (bBuilt && Stage >= 2)
		{
			for (int32 M : Missing2) if (M == i) bVisible = false;
			if (i == 0) Lean = 18.f;
		}
		Logs->AddInstance(LogTransform(i, Lean, bVisible));
	}
	// Collision only once built; an unfinished outline must not block the player.
	Logs->SetCollisionEnabled(bBuilt && !bIsPreview ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);

	Super::RefreshVisuals();
}
