#include "Core/FrontiersGameMode.h"
#include "EngineUtils.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Core/FrontiersVRCharacter.h"
#include "Inventory/InventoryComponent.h"
#include "Save/FrontiersSaveSubsystem.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "ShaderPipelineCache.h"
#include "HAL/PlatformTime.h"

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
	// 0.3.35 (neb could not walk: CharacterMovement sat in Falling with zero velocity everywhere): huge enclosing
	// meshes such as the SkyDome (an Engine sphere scaled to kilometres, with a solid simple collision) put the
	// capsule inside a blocking body, so every sweep failed. Nothing that big is ever meant to be walked on or into.
	int32 Cleared = 0;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		TArray<UStaticMeshComponent*> Meshes;
		It->GetComponents(Meshes);
		for (UStaticMeshComponent* M : Meshes)
		{
			if (M && M->GetCollisionEnabled() != ECollisionEnabled::NoCollision && M->Bounds.SphereRadius > 200000.f
				&& !M->IsA<UInstancedStaticMeshComponent>())
			{
				UE_LOG(LogTemp, Log, TEXT("Collision off on %s.%s (bounds radius %.0f m): it enclosed the play area"),
					*It->GetName(), *M->GetName(), M->Bounds.SphereRadius / 100.f);
				M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				++Cleared;
				// the HDRI sky dome: let its photo clouds drift (0.25 deg/s yaw), Quest-safe, no new art (0.3.38)
				UMaterialInterface* Mat = M->GetMaterial(0);
				if (Mat && Mat->GetName().Contains(TEXT("Sky")) && !SkyDome.IsValid())
				{
					SkyDome = M;
					M->SetMobility(EComponentMobility::Movable);
					GetWorldTimerManager().SetTimer(SkyDriftTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
					{
						if (UStaticMeshComponent* D = SkyDome.Get())
						{
							D->AddWorldRotation(FRotator(0.f, 0.25f * 0.05f, 0.f));
						}
					}), 0.05f, true);
				}
			}
		}
	}
	// Freeze the pawn now, before its first movement tick: in a packaged build the first frames after the map load are
	// long, and a pawn left falling there drops several metres under the not-yet-collidable terrain before the hold
	// below even starts (seen 2026-11-30: "ground NOT ready" for the whole 20 s hold).
	if (MaxStartupHoldSeconds > 0.f)
	{
		if (AFrontiersVRCharacter* Player = GetPlayer())
		{
			if (UCharacterMovementComponent* Move = Player->GetCharacterMovement()) Move->DisableMovement();
		}
	}
	// Wait one tick so the pawn is possessed and every level actor has begun play, then hold until the world is ready.
	GetWorldTimerManager().SetTimerForNextTick(this, &AFrontiersGameMode::WaitForWorldReady);
}

void AFrontiersGameMode::WaitForWorldReady()
{
	AFrontiersVRCharacter* Player = GetPlayer();
	UCharacterMovementComponent* Move = Player ? Player->GetCharacterMovement() : nullptr;
	const double Now = FPlatformTime::Seconds();
	if (HoldStartSeconds == 0.0)
	{
		HoldStartSeconds = Now;
		if (MaxStartupHoldSeconds > 0.f)
		{
			// Compile the bundled PSO cache as fast as possible while the view is black.
			FShaderPipelineCache::SetBatchMode(FShaderPipelineCache::BatchMode::Precompile);
			if (Player)
			{
				Player->FadeView(1.f, 1.f, 0.f, true);
			}
			if (Move)
			{
				Move->DisableMovement(); // no gravity until the ground's collision exists
			}
		}
	}
	if (Move && Move->MovementMode != MOVE_None)
	{
		Move->DisableMovement();	// possession / restart can reset the mode after BeginPlay: keep the pawn still
	}
	bool bGround = true;
	FHitResult Hit;
	const AActor* Start = nullptr;
	if (Player)
	{
		// Trace at the PlayerStart (where the player should stand), not at the pawn: if it slipped under the terrain
		// before it was frozen, a trace from the pawn starts below the ground and never hits it.
		Start = Player->GetController() ? FindPlayerStart(Player->GetController()) : nullptr;
		const FVector At = Start ? Start->GetActorLocation() : Player->GetActorLocation();
		FCollisionQueryParams Q(SCENE_QUERY_STAT(StartupHold), true, Player);
		bGround = GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 300.f), At - FVector(0.f, 0.f, 3000.f), ECC_WorldStatic, Q);
	}
	const uint32 PsoLeft = FShaderPipelineCache::NumPrecompilesRemaining();
	const double Waited = Now - HoldStartSeconds;
	if ((bGround && PsoLeft == 0) || Waited >= MaxStartupHoldSeconds)
	{
		FShaderPipelineCache::SetBatchMode(FShaderPipelineCache::BatchMode::Background);
		if (Player && bGround && Player->GetActorLocation().Z < Hit.ImpactPoint.Z + 20.f)
		{
			// The pawn is under the ground (it fell before the freeze): stand it back on it at the PlayerStart.
			Player->TeleportPlayerTo(Hit.ImpactPoint, Start ? Start->GetActorRotation().Yaw : 0.f, Start != nullptr);
		}
		if (Move)
		{
			Move->SetMovementMode(MOVE_Walking);
		}
		if (Player && MaxStartupHoldSeconds > 0.f)
		{
			Player->FadeView(1.f, 0.f, 0.5f, false); // the start menu shows straight away; new game / continue fade again
		}
		bHoldDone = true;
		UE_LOG(LogTemp, Log, TEXT("Startup hold: %.2f s (ground %s, %u PSOs still to compile; pawn Z %.0f, ground Z %.0f)"), Waited,
			bGround ? TEXT("ready") : TEXT("NOT ready"), PsoLeft, Player ? Player->GetActorLocation().Z : 0.f, bGround ? Hit.ImpactPoint.Z : 0.f);
		StartFlow();
		return;
	}
	GetWorldTimerManager().SetTimerForNextTick(this, &AFrontiersGameMode::WaitForWorldReady);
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
		else
		{
			// Put the player on the ground at the PlayerStart. The pawn is spawned there before the terrain tiles finish
			// their async mesh build, so for the first frame or two there is no collision under it and it falls
			// through the world (seen 2026-11-30 after the island re-import: a plain New Game fell to Z -23000 in 14 s).
			// Hold the pawn still and re-trace each tick until the ground answers (up to ~5 s), then stand it on it.
			SnapToGroundAtStart(Player, 0);
		}
		for (const FResourceCost& C : StartingKit)
		{
			Player->Inventory->AddItem(C.ItemId, C.Count);
		}
		Player->PlaySpawnSequence(true, SpawnFadeSeconds);
	}
	StartAutosave();
}

void AFrontiersGameMode::SnapToGroundAtStart(AFrontiersVRCharacter* Player, int32 Attempt)
{
	if (!IsValid(Player)) return;
	UCharacterMovementComponent* Move = Player->GetCharacterMovement();
	AController* PC = Player->GetController();
	const AActor* Start = PC ? FindPlayerStart(PC) : nullptr;
	const FVector At = Start ? Start->GetActorLocation() : Player->GetActorLocation();
	const float Yaw = Start ? Start->GetActorRotation().Yaw : Player->GetActorRotation().Yaw;

	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(NewGameSpawn), true, Player);
	const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 300.f), At - FVector(0.f, 0.f, 3000.f),
		ECC_WorldStatic, Q);
	if (bHit)
	{
		if (Move) Move->SetMovementMode(MOVE_Walking);
		Player->TeleportPlayerTo(Hit.ImpactPoint, Yaw, true);
		if (Attempt > 0)
		{
			UE_LOG(LogTemp, Log, TEXT("New game: ground under the PlayerStart answered after %d tick(s)"), Attempt);
		}
		return;
	}
	if (Attempt == 0 && Move)
	{
		Move->DisableMovement();	// no gravity while the terrain collision is still being created
	}
	if (Attempt >= 300)
	{
		UE_LOG(LogTemp, Warning, TEXT("New game: no ground under the PlayerStart after %d ticks; letting the player fall"), Attempt);
		if (Move) Move->SetMovementMode(MOVE_Falling);
		return;
	}
	GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateUObject(this, &AFrontiersGameMode::SnapToGroundAtStart, Player, Attempt + 1));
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
