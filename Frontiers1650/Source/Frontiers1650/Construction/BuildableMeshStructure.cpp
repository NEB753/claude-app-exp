#include "Construction/BuildableMeshStructure.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Inventory/FrontiersItemTypes.h"
#include "UObject/ConstructorHelpers.h"

ABuildableMeshStructure::ABuildableMeshStructure()
{
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Footprint);
	Body->SetCollisionProfileName(TEXT("BlockAll"));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ABuildableMeshStructure::Setup(UStaticMesh* Mesh, const FText& Name, int32 Logs)
{
	DisplayName = Name;
	Cost.Reset();
	FResourceCost C;
	C.ItemId = FrontiersItems::Log;
	C.Count = Logs;
	Cost.Add(C);
	if (!Mesh) return;
	Body->SetStaticMesh(Mesh);
	// The footprint box is the actor root and centred: size it to the mesh and sit the mesh's base on its bottom.
	const FBox B = Mesh->GetBoundingBox();
	const FVector Ext = B.GetExtent();
	Footprint->SetBoxExtent(FVector(FMath::Max(Ext.X, 15.f), FMath::Max(Ext.Y, 15.f), FMath::Max(Ext.Z, 15.f)));
	Body->SetRelativeLocation(-B.GetCenter());
}

void ABuildableMeshStructure::RefreshVisuals()
{
	const bool bBuilt = BuildState == EStructureState::Built;
	if (bIsPreview || !bBuilt)
	{
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetCastShadow(false);
		if (!bIsPreview) ApplyGhost(true);	// a placed blueprint waiting for logs stays see-through
	}
	else
	{
		Body->EmptyOverrideMaterials();
		Body->SetCastShadow(true);
		Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Footprint->SetHiddenInGame(true);
	}
	Super::RefreshVisuals();
}

#define F1650_BUILD_MESH(Class, Path, Name, Logs) \
	Class::Class() \
	{ \
		static ConstructorHelpers::FObjectFinder<UStaticMesh> M(TEXT(Path)); \
		Setup(M.Succeeded() ? M.Object : nullptr, NSLOCTEXT("Build", #Class, Name), Logs); \
	}

F1650_BUILD_MESH(ABuildWoodpile, "/Game/Art/Props/Neb/SM_Prop_LogStack.SM_Prop_LogStack", "Woodpile", 4)
F1650_BUILD_MESH(ABuildDryingRack, "/Game/Art/Props/Neb/SM_Prop_TanningRack.SM_Prop_TanningRack", "Drying rack", 3)
F1650_BUILD_MESH(ABuildWorkbench, "/Game/Art/Props/Neb/SM_Prop_Workbench.SM_Prop_Workbench", "Workbench", 4)
F1650_BUILD_MESH(ABuildSawhorse, "/Game/Art/Props/Neb/SM_Prop_Sawhorse.SM_Prop_Sawhorse", "Sawhorse", 2)

#undef F1650_BUILD_MESH
