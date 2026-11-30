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

	/** Show the title menu (Continue / New Game / Settings / Quit) when the level starts. Off: start straight away. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	bool bShowStartMenu = true;

	/** Only used when the start menu is off: load the newest save (if any) instead of starting fresh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	bool bLoadAutosaveOnStart = true;

	/** Seconds the screen takes to come up from black when play begins. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	float SpawnFadeSeconds = 2.5f;

	/** Satchel contents for a new game. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Frontiers")
	TArray<FResourceCost> StartingKit;

	/** Start page "New Game": starting kit, intro card, fade in at the camp. */
	UFUNCTION(BlueprintCallable, Category = "Frontiers")
	void BeginNewGame();

	/** Start page "Continue": load the newest save. Falls back to a new game if it cannot be loaded. */
	UFUNCTION(BlueprintCallable, Category = "Frontiers")
	void ContinueGame();

	/** Pause menu "New Game": reload the level and skip the title menu. */
	UFUNCTION(BlueprintCallable, Category = "Frontiers")
	void RestartAsNewGame();

	/** Reload the newest save mid-game. */
	UFUNCTION(BlueprintCallable, Category = "Frontiers")
	bool LoadLatestSave();

	/** URL option that RestartAsNewGame passes; also usable from the command line (Map?NewGame). */
	static const TCHAR* NewGameOption;

protected:
	virtual void BeginPlay() override;

private:
	void Autosave();
	void StartFlow();
	/** New game without DebugSpawn: stand the player on the ground under the PlayerStart once its collision exists. */
	void SnapToGroundAtStart(class AFrontiersVRCharacter* Player, int32 Attempt);
	void StartAutosave();
	class AFrontiersVRCharacter* GetPlayer() const;
	FTimerHandle AutosaveTimer;
	bool bPlayStarted = false;
};
