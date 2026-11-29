#include "Core/FrontiersGameMode.h"
#include "Core/FrontiersVRCharacter.h"
#include "Inventory/InventoryComponent.h"
#include "Save/FrontiersSaveSubsystem.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"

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
		// Test/screenshot aid: ?DebugSpawn=X_Y_Yaw[_Z] (cm, cm, degrees[, cm]) puts the player on the ground there.
		// With Z the ground trace starts at Z instead of high above (to spawn under a roof, e.g. inside a house).
		const FString Spawn = UGameplayStatics::ParseOption(OptionsString, TEXT("DebugSpawn"));
		TArray<FString> P;
		const int32 NumP = Spawn.ParseIntoArray(P, TEXT("_"));
		if (NumP == 3 || NumP == 4)
		{
			const float X = FCString::Atof(*P[0]), Y = FCString::Atof(*P[1]), Yaw = FCString::Atof(*P[2]);
			const float Top = NumP == 4 ? FCString::Atof(*P[3]) : 50000.f;
			FHitResult Hit;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(DebugSpawn), true, Player);
			const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, FVector(X, Y, Top), FVector(X, Y, -50000.f), ECC_WorldStatic, Q);
			Player->TeleportPlayerTo(FVector(X, Y, bHit ? Hit.ImpactPoint.Z : 0.f), Yaw, true);
		}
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
