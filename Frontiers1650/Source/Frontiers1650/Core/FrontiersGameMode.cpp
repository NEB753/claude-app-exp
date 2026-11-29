#include "Core/FrontiersGameMode.h"
#include "Core/FrontiersVRCharacter.h"
#include "Inventory/InventoryComponent.h"
#include "Save/FrontiersSaveSubsystem.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

AFrontiersGameMode::AFrontiersGameMode()
{
	DefaultPawnClass = AFrontiersVRCharacter::StaticClass();

	auto Kit = [this](FName Id, int32 N) { FResourceCost C; C.ItemId = Id; C.Count = N; StartingKit.Add(C); };
	Kit(FrontiersItems::PowderCharge, 12);	// a full bandolier
	Kit(FrontiersItems::MusketBall, 20);
	Kit(FrontiersItems::Groundnut, 3);
}

const TCHAR* AFrontiersGameMode::NewGameOption = TEXT("NewGame");

void AFrontiersGameMode::BeginPlay()
{
	Super::BeginPlay();
	// Wait one tick so the pawn is possessed and every level actor has begun play.
	GetWorldTimerManager().SetTimerForNextTick(this, &AFrontiersGameMode::StartFlow);
}

AFrontiersVRCharacter* AFrontiersGameMode::GetPlayer() const
{
	return Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
}

void AFrontiersGameMode::StartFlow()
{
	UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this);
	AFrontiersVRCharacter* Player = GetPlayer();

	if (UGameplayStatics::HasOption(OptionsString, NewGameOption) || !Player)
	{
		BeginNewGame();
		return;
	}
	if (bShowStartMenu)
	{
		// Title screen in the world: the board floats over the camp, the game waits, paused.
		Player->ShowStartMenu(Save && !Save->GetMostRecentSlot().IsEmpty());
		return;
	}
	if (bLoadAutosaveOnStart && Save && !Save->GetMostRecentSlot().IsEmpty())
	{
		ContinueGame();
		return;
	}
	BeginNewGame();
}

void AFrontiersGameMode::BeginNewGame()
{
	if (bPlayStarted) return;
	bPlayStarted = true;
	if (AFrontiersVRCharacter* Player = GetPlayer())
	{
		Player->CloseMenu();
		for (const FResourceCost& C : StartingKit)
		{
			Player->Inventory->AddItem(C.ItemId, C.Count);
		}
		Player->PlaySpawnSequence(true, SpawnFadeSeconds);
	}
	StartAutosave();
}

void AFrontiersGameMode::ContinueGame()
{
	if (bPlayStarted) return;
	UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this);
	const FString Slot = Save ? Save->GetMostRecentSlot() : FString();
	if (Slot.IsEmpty() || !Save->LoadFromSlot(Slot))
	{
		BeginNewGame();
		return;
	}
	bPlayStarted = true;
	if (AFrontiersVRCharacter* Player = GetPlayer())
	{
		Player->CloseMenu();
		Player->PlaySpawnSequence(false, SpawnFadeSeconds);
	}
	StartAutosave();
}

void AFrontiersGameMode::RestartAsNewGame()
{
	const FString Level = UGameplayStatics::GetCurrentLevelName(this, true);
	UGameplayStatics::OpenLevel(this, FName(*Level), true, NewGameOption);
}

bool AFrontiersGameMode::LoadLatestSave()
{
	UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this);
	const FString Slot = Save ? Save->GetMostRecentSlot() : FString();
	return !Slot.IsEmpty() && Save->LoadFromSlot(Slot);
}

void AFrontiersGameMode::StartAutosave()
{
	if (AutosaveInterval > 0.f && !AutosaveTimer.IsValid())
	{
		GetWorldTimerManager().SetTimer(AutosaveTimer, this, &AFrontiersGameMode::Autosave, AutosaveInterval, true);
	}
}

void AFrontiersGameMode::Autosave()
{
	if (UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this))
	{
		Save->SaveToSlot(UFrontiersSaveSubsystem::AutoSlot);
	}
}
