#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Inventory/FrontiersItemTypes.h"
#include "FrontiersGameMode.generated.h"

UCLASS()
class FRONTIERS1650_API AFrontiersGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AFrontiersGameMode();

	/** Seconds between autosaves; 0 disables. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	float AutosaveInterval = 180.f;

	/** Load the autosave (if any) when the level starts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	bool bLoadAutosaveOnStart = true;

	/** Satchel contents for a new game. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	TArray<FResourceCost> StartingKit;

protected:
	virtual void BeginPlay() override;

private:
	void Autosave();
	void StartNewGameOrLoad();
	FTimerHandle AutosaveTimer;
};
