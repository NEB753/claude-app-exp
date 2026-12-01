#pragma once

#include "CoreMinimal.h"
#include "Construction/BuildableStructure.h"
#include "BuildableMeshStructure.generated.h"

class UStaticMeshComponent;

/**
 * A buildable that is one static mesh (woodpile, drying rack, workbench, sawhorse...). Placed as a see-through
 * blueprint; deliver its logs (trigger with logs in the inventory, or drop logs on it) and it becomes solid.
 * The footprint is sized from the mesh. Subclasses only pick a mesh, a name and a cost.
 */
UCLASS(Abstract, Blueprintable)
class FRONTIERS1650_API ABuildableMeshStructure : public ABuildableStructure
{
	GENERATED_BODY()

public:
	ABuildableMeshStructure();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Structure")
	TObjectPtr<UStaticMeshComponent> Body;

protected:
	/** Called by subclass constructors: mesh, footprint from its bounds, name, log cost. */
	void Setup(UStaticMesh* Mesh, const FText& Name, int32 Logs);

	virtual void RefreshVisuals() override;
};

UCLASS()
class FRONTIERS1650_API ABuildWoodpile : public ABuildableMeshStructure { GENERATED_BODY() public: ABuildWoodpile(); };

UCLASS()
class FRONTIERS1650_API ABuildDryingRack : public ABuildableMeshStructure { GENERATED_BODY() public: ABuildDryingRack(); };

UCLASS()
class FRONTIERS1650_API ABuildWorkbench : public ABuildableMeshStructure { GENERATED_BODY() public: ABuildWorkbench(); };

UCLASS()
class FRONTIERS1650_API ABuildSawhorse : public ABuildableMeshStructure { GENERATED_BODY() public: ABuildSawhorse(); };
