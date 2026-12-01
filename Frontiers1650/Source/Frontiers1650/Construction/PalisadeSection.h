#pragma once

#include "CoreMinimal.h"
#include "Construction/BuildableStructure.h"
#include "PalisadeSection.generated.h"

class UInstancedStaticMeshComponent;

/**
 * A 1.6 m section of palisade: pointed logs set upright in a trench, the standard quick defence of
 * 17th-century English, Dutch and French posts in the Northeast. One instanced draw for all logs.
 * Damage stages: 0 intact, 1 two logs leaning, 2 three logs knocked out and more leaning.
 * Snap points at both ends chain sections into a wall.
 */
UCLASS()
class FRONTIERS1650_API APalisadeSection : public ABuildableStructure
{
	GENERATED_BODY()

public:
	APalisadeSection();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Palisade")
	TObjectPtr<UInstancedStaticMeshComponent> Logs;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Palisade")
	TObjectPtr<USceneComponent> SnapLeft;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Palisade")
	TObjectPtr<USceneComponent> SnapRight;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Palisade")
	int32 LogCount = 6;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Palisade")
	float LogHeight = 260.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Palisade")
	float LogDiameter = 26.f;

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void RefreshVisuals() override;

private:
	FTransform LogTransform(int32 Index, float LeanDeg, bool bVisible) const;
};
