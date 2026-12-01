#include "Inventory/FrontiersItemActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Inventory/FrontiersItemRegistry.h"
#include "Interaction/GrabbableComponent.h"
#include "Survival/SurvivalComponent.h"
#include "Save/FrontiersSaveSubsystem.h"
#include "Core/FrontiersTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

AFrontiersItemActor::AFrontiersItemActor()
{
	PrimaryActorTick.bCanEverTick = false;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetSimulatePhysics(true);
	Mesh->SetGenerateOverlapEvents(true);
	Mesh->BodyInstance.SetMassOverride(1.f, false);
	Mesh->SetLinearDamping(0.2f);
	Mesh->SetAngularDamping(0.8f);
	// Cheap: let bodies sleep fast once dropped.
	Mesh->BodyInstance.SleepFamily = ESleepFamily::Sensitive;

	Grip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Grip"));
	Grip->SetupAttachment(Mesh);
	Grip->GripMode = EFrontiersGripMode::Free;
	// 0.3.41: taken wherever the palm touches it (reach measured to its surface; the hand also needs to touch its
	// collision), and the fingers wrap to its thickness (Fist = procedural). Tiny things get the pinch.
	Grip->HandPose = EFrontiersHandPose::Fist;
	Grip->bSurfaceDistance = true;
	Grip->GrabRadius = 8.f;
}

void AFrontiersItemActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyRegistryVisual();
}

void AFrontiersItemActor::BeginPlay()
{
	Super::BeginPlay();
	ApplyRegistryVisual();
	if (Grip && Grip->HandPose == EFrontiersHandPose::Fist && Mesh->Bounds.SphereRadius < 3.5f)
	{
		Grip->HandPose = EFrontiersHandPose::Pinch;	// a ball, a flint: thumb and two fingers
	}
}

void AFrontiersItemActor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// A level-placed item that the player used up must stay gone after a reload.
	if (EndPlayReason == EEndPlayReason::Destroyed && !Tags.Contains(FrontiersTags::Dynamic))
	{
		if (UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this))
		{
			Save->NotifyPlacedActorDestroyed(this);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AFrontiersItemActor::ApplyRegistryVisual()
{
	if (!bUseRegistryMesh || ItemId.IsNone()) return;
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	if (!Info) return;

	if (UStaticMesh* M = Info->Mesh.LoadSynchronous())
	{
		Mesh->SetStaticMesh(M);
		// 0.3.36 (neb: grey world-grid spheres when picking things up): items still on an Engine basic shape get a
		// plain material in a colour that suits what they are, instead of the shape's default grid look.
		if (M->GetPathName().StartsWith(TEXT("/Engine/BasicShapes")))
		{
			static UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
			if (Base)
			{
				UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Base, this);
				FLinearColor C(0.30f, 0.20f, 0.12f);                                                   // wood
				if (Info->Category == EFrontiersItemCategory::Ammunition) C = FLinearColor(0.035f, 0.035f, 0.04f);   // iron
				else if (Info->Category == EFrontiersItemCategory::Food) C = FLinearColor(0.32f, 0.22f, 0.12f);
				MID->SetVectorParameterValue(TEXT("Color"), C);
				Mesh->SetMaterial(0, MID);
			}
		}
	}
	Mesh->SetWorldScale3D(Info->MeshScale);
	Mesh->BodyInstance.SetMassOverride(FMath::Max(0.05f, Info->UnitWeightKg * Count), true);
}

void AFrontiersItemActor::SetItem(FName NewItemId, int32 NewCount)
{
	ItemId = NewItemId;
	Count = FMath::Max(1, NewCount);
	CookProgress = 0.f;
	ApplyRegistryVisual();
}

bool AFrontiersItemActor::AddCookHeat(float Seconds)
{
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	if (!Info || Info->CookedItemId.IsNone()) return false;
	CookProgress += Seconds;
	if (CookProgress >= Info->CookSeconds)
	{
		SetItem(Info->CookedItemId, Count);
		return true;
	}
	return false;
}

bool AFrontiersItemActor::CanConsume() const
{
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	return Info && Info->IsFood();
}

bool AFrontiersItemActor::Consume(USurvivalComponent* Survival)
{
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	if (!Survival || !Info || !Info->IsFood()) return false;

	Survival->Eat(Info->Nutrition, Info->Hydration, Info->HealthEffect);
	--Count;
	return Count <= 0;
}

FString AFrontiersItemActor::GetInteractionHint_Implementation() const
{
	const FFrontiersItemInfo* Info = UFrontiersItemRegistry::FindAny(this, ItemId);
	const FString Name = Info ? Info->DisplayName.ToString() : ItemId.ToString();
	return Count > 1 ? FString::Printf(TEXT("%s x%d"), *Name, Count) : Name;
}
