#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DrillBoard.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;
class AFrontiersFirearm;

/**
 * The musket drill, painted on a board at the shooting range (neb 2026-11-30: "no clear instructions on how to load and
 * fire the muskets ... a dedicated area with widget-controlled instructions"). It watches the nearest musket (a held one
 * first) four times a second and lights the next step of its reload, matchlock or flintlock, so the board walks the
 * player through the drill as they do it. No input needed; no tick.
 */
UCLASS(Blueprintable)
class FRONTIERS1650_API AFrontiersDrillBoard : public AActor
{
	GENERATED_BODY()

public:
	AFrontiersDrillBoard();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Drill")
	TObjectPtr<UStaticMeshComponent> Backing;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Drill")
	TObjectPtr<UTextRenderComponent> Title;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Drill")
	TArray<TObjectPtr<UTextRenderComponent>> Lines;

	/** Muskets further than this from the board are ignored (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Drill")
	float WatchRadius = 1500.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Drill")
	FLinearColor DoneColor = FLinearColor(0.35f, 0.32f, 0.26f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Drill")
	FLinearColor NextColor = FLinearColor(1.f, 0.86f, 0.55f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Drill")
	FLinearColor TodoColor = FLinearColor(0.78f, 0.74f, 0.66f);

protected:
	virtual void BeginPlay() override;

private:
	void Refresh();
	AFrontiersFirearm* FindMusket() const;

	FTimerHandle RefreshTimer;
	static constexpr int32 NumLines = 7;
};
