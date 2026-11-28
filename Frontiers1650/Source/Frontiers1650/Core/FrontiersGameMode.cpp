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

void AFrontiersGameMode::BeginPlay()
{
	Super::BeginPlay();
	// Wait one tick so the pawn is possessed and every level actor has begun play.
	GetWorldTimerManager().SetTimerForNextTick(this, &AFrontiersGameMode::StartNewGameOrLoad);
	if (AutosaveInterval > 0.f)
	{
		GetWorldTimerManager().SetTimer(AutosaveTimer, this, &AFrontiersGameMode::Autosave, AutosaveInterval, true);
	}
}

void AFrontiersGameMode::StartNewGameOrLoad()
{
	UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this);
	if (bLoadAutosaveOnStart && Save && Save->HasSave(UFrontiersSaveSubsystem::AutoSlot) && Save->LoadFromSlot(UFrontiersSaveSubsystem::AutoSlot))
	{
		return;
	}
	if (AFrontiersVRCharacter* Player = Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)))
	{
		for (const FResourceCost& C : StartingKit)
		{
			Player->Inventory->AddItem(C.ItemId, C.Count);
		}
	}
}

void AFrontiersGameMode::Autosave()
{
	if (UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this))
	{
		Save->SaveToSlot(UFrontiersSaveSubsystem::AutoSlot);
	}
}
