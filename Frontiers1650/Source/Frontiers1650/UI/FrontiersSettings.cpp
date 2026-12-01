#include "UI/FrontiersSettings.h"
#include "Core/FrontiersVRCharacter.h"
#include "Audio/FrontiersAmbience.h"
#include "Survival/SurvivalComponent.h"

#include "AudioDevice.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Scalability.h"

#define LOCTEXT_NAMESPACE "FrontiersSettings"

namespace
{
	const TCHAR* SettingsSlot = TEXT("Settings");
	constexpr bool bQuest = PLATFORM_ANDROID != 0;

	void SetCVarFloat(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			V->Set(Value, ECVF_SetByCode);
		}
	}

	void SetCVarInt(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			V->Set(Value, ECVF_SetByCode);
		}
	}

	TArray<FText> Texts(std::initializer_list<FText> L) { return TArray<FText>(L); }

	// Option values, parallel to the option labels built in BuildDefs.
	const float ResolutionsQuest[] = { 0.8f, 0.9f, 1.0f, 1.1f, 1.2f };
	const float ResolutionsPC[] = { 0.8f, 0.9f, 1.0f, 1.1f, 1.2f, 1.35f, 1.5f };
	const int32 MSAA[] = { 1, 2, 4, 8 };
	const float ViewDist[] = { 0.6f, 0.8f, 1.0f, 1.4f };
	// Quest: trees (HISM instance cull distances scale with this) end sooner. Medium (the Quest default) = 0.5,
	// i.e. canopy trees fade out by ~150-170 m instead of ~300 m. Measured in the ES3.1 preview, 2026-11-29.
	const float ViewDistQuest[] = { 0.35f, 0.5f, 0.65f, 0.8f };
	const float Volumes[] = { 0.f, 0.25f, 0.5f, 0.75f, 1.f };
}

const FName UFrontiersSettingsSubsystem::Quality(TEXT("Quality"));
const FName UFrontiersSettingsSubsystem::Resolution(TEXT("Resolution"));
const FName UFrontiersSettingsSubsystem::AntiAliasing(TEXT("AntiAliasing"));
const FName UFrontiersSettingsSubsystem::Shadows(TEXT("Shadows"));
const FName UFrontiersSettingsSubsystem::ViewDistance(TEXT("ViewDistance"));
const FName UFrontiersSettingsSubsystem::Detail(TEXT("Detail"));
const FName UFrontiersSettingsSubsystem::Textures(TEXT("Textures"));
const FName UFrontiersSettingsSubsystem::ShowFPS(TEXT("ShowFPS"));
const FName UFrontiersSettingsSubsystem::Survival(TEXT("Survival"));
const FName UFrontiersSettingsSubsystem::Fog(TEXT("Fog"));
const FName UFrontiersSettingsSubsystem::MasterVolume(TEXT("MasterVolume"));
const FName UFrontiersSettingsSubsystem::AmbienceVolume(TEXT("AmbienceVolume"));
const FName UFrontiersSettingsSubsystem::HandAngle(TEXT("HandAngle"));

UFrontiersSettingsSubsystem* UFrontiersSettingsSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<UFrontiersSettingsSubsystem>() : nullptr;
}

void UFrontiersSettingsSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	BuildDefs();
	if (UFrontiersSettingsSave* S = Cast<UFrontiersSettingsSave>(UGameplayStatics::LoadGameFromSlot(SettingsSlot, 0)))
	{
		Values = S->Values;
	}
}

void UFrontiersSettingsSubsystem::BuildDefs()
{
	Defs.Reset();
	auto Add = [this](FName Id, const FText& Label, TArray<FText> Options, int32 Default, EFrontiersSettingPage Page)
	{
		FDef D;
		D.Id = Id;
		D.Label = Label;
		D.Options = MoveTemp(Options);
		D.Default = FMath::Clamp(Default, 0, D.Options.Num() - 1);
		D.Page = Page;
		Defs.Add(MoveTemp(D));
	};
	const FText Off = LOCTEXT("Off", "Off");
	const FText Low = LOCTEXT("Low", "Low");
	const FText Med = LOCTEXT("Medium", "Medium");
	const FText High = LOCTEXT("High", "High");
	const EFrontiersSettingPage G = EFrontiersSettingPage::Graphics;
	const EFrontiersSettingPage W = EFrontiersSettingPage::World;

	// ---- Graphics ----
	if (bQuest)
	{
		Add(Quality, LOCTEXT("Quality", "Quality"), Texts({ Low, Med, High }), 1, G);
	}
	else
	{
		Add(Quality, LOCTEXT("Quality", "Quality"), Texts({ Low, Med, High, LOCTEXT("Ultra", "Ultra") }), 2, G);
	}
	{
		TArray<FText> Res;
		const int32 N = bQuest ? UE_ARRAY_COUNT(ResolutionsQuest) : UE_ARRAY_COUNT(ResolutionsPC);
		for (int32 i = 0; i < N; ++i)
		{
			const float R = bQuest ? ResolutionsQuest[i] : ResolutionsPC[i];
			Res.Add(FText::Format(LOCTEXT("PctFmt", "{0}%"), FText::AsNumber(FMath::RoundToInt(R * 100.f))));
		}
		Add(Resolution, LOCTEXT("Resolution", "Render resolution"), Res, 2, G);
	}
	if (bQuest)
	{
		Add(AntiAliasing, LOCTEXT("AA", "Anti-aliasing"), Texts({ Off, LOCTEXT("MSAA2", "MSAA 2x"), LOCTEXT("MSAA4", "MSAA 4x") }), 2, G);
	}
	else
	{
		Add(AntiAliasing, LOCTEXT("AA", "Anti-aliasing"),
			Texts({ Off, LOCTEXT("MSAA2", "MSAA 2x"), LOCTEXT("MSAA4", "MSAA 4x"), LOCTEXT("MSAA8", "MSAA 8x") }), 2, G);
	}
	if (bQuest)
	{
		Add(Shadows, LOCTEXT("Shadows", "Shadows"), Texts({ Off, Low, Med, High }), 2, G);
	}
	else
	{
		Add(Shadows, LOCTEXT("Shadows", "Shadows"), Texts({ Off, Low, Med, High, LOCTEXT("Ultra4KShadow", "Ultra") }), 3, G);
	}
	Add(ViewDistance, LOCTEXT("ViewDistance", "View distance"),
		Texts({ LOCTEXT("Near", "Near"), Med, LOCTEXT("Far", "Far"), LOCTEXT("Max", "Max") }), bQuest ? 1 : 2, G);
	Add(Detail, LOCTEXT("Detail", "Plant and mesh detail"), Texts({ Low, Med, High }), bQuest ? 1 : 2, G);
	if (bQuest)
	{
		Add(Textures, LOCTEXT("Textures", "Textures"), Texts({ Low, Med, LOCTEXT("High2K", "High (2K)") }), 2, G);
	}
	else
	{
		Add(Textures, LOCTEXT("Textures", "Textures"), Texts({ Low, Med, LOCTEXT("High2K", "High (2K)"), LOCTEXT("Ultra4K", "Ultra (4K)") }), 3, G);
	}
	Add(ShowFPS, LOCTEXT("ShowFPS", "Frame rate counter"), Texts({ Off, LOCTEXT("On", "On") }), 0, G);

	// ---- World & sound ----
	Add(Survival, LOCTEXT("Survival", "Hunger and thirst"), Texts({ LOCTEXT("Normal", "Normal"), LOCTEXT("Relaxed", "Relaxed"), Off }), 0, W);
	Add(Fog, LOCTEXT("Fog", "Mist"), Texts({ LOCTEXT("Light", "Light"), LOCTEXT("Normal", "Normal"), LOCTEXT("Heavy", "Heavy") }), 1, W);
	TArray<FText> Vol;
	for (const float V : Volumes)
	{
		Vol.Add(FText::Format(LOCTEXT("PctFmt", "{0}%"), FText::AsNumber(FMath::RoundToInt(V * 100.f))));
	}
	Add(MasterVolume, LOCTEXT("MasterVolume", "Volume"), Vol, 4, W);
	Add(AmbienceVolume, LOCTEXT("AmbienceVolume", "Nature sounds"), Vol, 4, W);
	// 0.3.34: correct the hand meshes' roll in the headset (neb: "oriented 90 degrees the other way")
	Add(HandAngle, LOCTEXT("HandAngle", "Hand angle"), Texts({ LOCTEXT("HA0", "0°"), LOCTEXT("HA90", "90°"), LOCTEXT("HA180", "180°"), LOCTEXT("HA270", "270°") }), 0, W);
}

const UFrontiersSettingsSubsystem::FDef* UFrontiersSettingsSubsystem::FindDef(FName Id) const
{
	return Defs.FindByPredicate([Id](const FDef& D) { return D.Id == Id; });
}

TArray<FName> UFrontiersSettingsSubsystem::GetRows(EFrontiersSettingPage Page) const
{
	TArray<FName> Out;
	for (const FDef& D : Defs)
	{
		if (D.Page == Page) Out.Add(D.Id);
	}
	return Out;
}

int32 UFrontiersSettingsSubsystem::GetIndex(FName Id) const
{
	const FDef* D = FindDef(Id);
	if (!D) return 0;
	const int32* V = Values.Find(Id);
	return V ? FMath::Clamp(*V, 0, D->Options.Num() - 1) : D->Default;
}

FText UFrontiersSettingsSubsystem::GetRowText(FName Id) const
{
	const FDef* D = FindDef(Id);
	if (!D) return FText::FromName(Id);
	return FText::Format(LOCTEXT("RowFmt", "{0}: {1}"), D->Label, D->Options[GetIndex(Id)]);
}

float UFrontiersSettingsSubsystem::GetAmbienceVolume() const
{
	return Volumes[FMath::Clamp(GetIndex(AmbienceVolume), 0, (int32)UE_ARRAY_COUNT(Volumes) - 1)];
}

void UFrontiersSettingsSubsystem::Cycle(FName Id, UWorld* World)
{
	const FDef* D = FindDef(Id);
	if (!D) return;
	Values.Add(Id, (GetIndex(Id) + 1) % D->Options.Num());
	if (Id == Quality)
	{
		// A preset resets every scalability group; re-apply the individual choices on top of it.
		ApplyAll(World);
	}
	else
	{
		Apply(Id, World);
	}
	SaveSettings();
}

void UFrontiersSettingsSubsystem::ApplyAll(UWorld* World)
{
	Apply(Quality, World);       // first: the others refine it
	for (const FDef& D : Defs)
	{
		if (D.Id != Quality) Apply(D.Id, World);
	}
}

void UFrontiersSettingsSubsystem::Apply(FName Id, UWorld* World)
{
	const int32 I = GetIndex(Id);

	if (Id == Quality)
	{
		// The preset must not touch render scale: that comes only from our Resolution setting (vr.PixelDensity).
		// (Ultra's ResolutionQuality 100 raised desktop -game from 72.9 % to 100 %: 7.0 -> 12.1 ms at the spawn.)
		Scalability::FQualityLevels Q = Scalability::GetQualityLevels();
		const float KeepResolution = Q.ResolutionQuality;
		Q.SetFromSingleQualityLevel(I);
		Q.ResolutionQuality = KeepResolution;
		Scalability::SetQualityLevels(Q);
	}
	else if (Id == Resolution)
	{
		const float R = bQuest ? ResolutionsQuest[FMath::Min(I, (int32)UE_ARRAY_COUNT(ResolutionsQuest) - 1)]
			: ResolutionsPC[FMath::Min(I, (int32)UE_ARRAY_COUNT(ResolutionsPC) - 1)];
		SetCVarFloat(TEXT("vr.PixelDensity"), R);
	}
	else if (Id == AntiAliasing)
	{
		SetCVarInt(TEXT("r.MSAACount"), MSAA[FMath::Min(I, 3)]);
	}
	else if (Id == Shadows)
	{
		// Off / Low / Medium / High (/ Ultra on PC). Quest keeps one 1K-2K cascade; PC High is 2048 with more range,
		// and only PC Ultra uses a 4096 map.
		const int32 ShadowQuality[] = { 0, 2, 3, 4, 5 };
		// Quest: tree shadows only close to the player (sun CSM is 100 m; Medium 0.4 = 40 m, High 0.6 = 60 m).
		const float Distance[] = { 0.f, bQuest ? 0.25f : 0.6f, bQuest ? 0.4f : 1.0f, bQuest ? 0.6f : 1.4f, 1.6f };
		const int32 Res[] = { 512, 1024, 2048, 2048, 4096 };
		SetCVarInt(TEXT("r.ShadowQuality"), ShadowQuality[I]);
		SetCVarFloat(TEXT("r.Shadow.DistanceScale"), Distance[I]);
		SetCVarInt(TEXT("r.Shadow.MaxCSMResolution"), Res[I]);
		SetCVarInt(TEXT("r.Shadow.MaxResolution"), Res[I]);
	}
	else if (Id == ViewDistance)
	{
		SetCVarFloat(TEXT("r.ViewDistanceScale"), (bQuest ? ViewDistQuest : ViewDist)[FMath::Min(I, 3)]);
	}
	else if (Id == Detail)
	{
		const float LodScale[] = { 1.6f, 1.2f, 0.8f };
		const float Density[] = { 0.5f, 0.75f, 1.f };
		SetCVarFloat(TEXT("r.StaticMeshLODDistanceScale"), LodScale[I]);
		SetCVarFloat(TEXT("foliage.DensityScale"), Density[I]);
		SetCVarFloat(TEXT("grass.DensityScale"), Density[I]);
	}
	else if (Id == Textures)
	{
		// The cooked size cap comes from the device profile (Quest 2048, PC 4096); this picks how close to it we go.
		const int32 Aniso[] = { 2, 4, 8, 16 };
		SetCVarInt(TEXT("sg.TextureQuality"), I);
		SetCVarInt(TEXT("r.MaxAnisotropy"), Aniso[FMath::Min(I, 3)]);
	}
	else if (Id == ShowFPS)
	{
		const bool bWant = I == 1;
		if (bWant != bStatFpsOn && GEngine && World)
		{
			GEngine->Exec(World, TEXT("stat fps"));   // toggles; development builds only
			bStatFpsOn = bWant;
		}
	}
	else if (Id == Survival)
	{
		const float Scale[] = { 1.f, 0.5f, 0.f };
		if (APawn* P = World ? UGameplayStatics::GetPlayerPawn(World, 0) : nullptr)
		{
			if (USurvivalComponent* S = P->FindComponentByClass<USurvivalComponent>())
			{
				S->NeedsRateScale = Scale[I];
			}
		}
	}
	else if (Id == Fog)
	{
		const float Scale[] = { 0.5f, 1.f, 2.f };
		if (World)
		{
			for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
			{
				UExponentialHeightFogComponent* C = It->GetComponent();
				if (!C) continue;
				const float* Base = BaseFog.Find(C);
				const float B = Base ? *Base : BaseFog.Add(C, C->FogDensity);
				C->SetFogDensity(B * Scale[I]);
			}
		}
	}
	else if (Id == MasterVolume)
	{
		if (World)
		{
			FAudioDeviceHandle Device = World->GetAudioDevice();
			if (Device.IsValid())
			{
				Device->SetTransientPrimaryVolume(Volumes[I]);
			}
		}
	}
	else if (Id == HandAngle)
	{
		if (World)
		{
			if (AFrontiersVRCharacter* P = Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(World, 0)))
			{
				P->SetHandRollOffset(90.f * I);
			}
		}
	}
	else if (Id == AmbienceVolume)
	{
		if (World)
		{
			for (TActorIterator<AFrontiersAmbience> It(World); It; ++It)
			{
				It->SetUserVolume(Volumes[I]);
			}
		}
	}
}

void UFrontiersSettingsSubsystem::SaveSettings()
{
	UFrontiersSettingsSave* S = Cast<UFrontiersSettingsSave>(UGameplayStatics::CreateSaveGameObject(UFrontiersSettingsSave::StaticClass()));
	if (!S) return;
	S->Values = Values;
	UGameplayStatics::SaveGameToSlot(S, SettingsSlot, 0);
}

TArray<FName> UFrontiersSettingsSubsystem::FindWaypoints(UWorld* World)
{
	TArray<FName> Out;
	if (!World) return Out;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		for (const FName& Tag : It->Tags)
		{
			FString S = Tag.ToString();
			if (S.RemoveFromStart(TEXT("Waypoint.")) && !S.IsEmpty())
			{
				Out.AddUnique(FName(*S));
			}
		}
	}
	Out.Sort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	return Out;
}

AActor* UFrontiersSettingsSubsystem::FindWaypoint(UWorld* World, FName Name)
{
	if (!World) return nullptr;
	const FName Tag(*(FString(TEXT("Waypoint.")) + Name.ToString()));
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (It->ActorHasTag(Tag)) return *It;
	}
	return nullptr;
}

#if !UE_BUILD_SHIPPING
// Test aids (desktop -game has no motion controllers to click the VR menu with):
//   f1650.Menu.Open Graphics|World|Pause|Settings     open the in-VR menu on a page
//   f1650.Settings.Cycle <Id>                          click a row once (e.g. Quality, Shadows)
//   f1650.Settings.TestGraphics                        click every Graphics row through all its options and back,
//                                                      logging each value; ends where it started
#include "Core/FrontiersVRCharacter.h"
#include "TimerManager.h"
#include "UI/FrontiersMenuWidget.h"

static FAutoConsoleCommandWithWorldAndArgs GF1650MenuOpen(TEXT("f1650.Menu.Open"), TEXT("Open the VR menu on a page"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		AFrontiersVRCharacter* P = World ? Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(World, 0)) : nullptr;
		if (!P) return;
		const UEnum* E = StaticEnum<EFrontiersMenuPage>();
		const int64 V = E->GetValueByNameString(Args.Num() ? Args[0] : TEXT("Graphics"));
		const EFrontiersMenuPage Page = V == INDEX_NONE ? EFrontiersMenuPage::Graphics : static_cast<EFrontiersMenuPage>(V);
		const float Delay = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 0.f;   // optional: wait out the spawn fade
		TWeakObjectPtr<AFrontiersVRCharacter> WeakP(P);
		auto Open = [WeakP, Page]()
		{
			if (AFrontiersVRCharacter* PP = WeakP.Get())
			{
				PP->OpenMenu(Page);
				UE_LOG(LogTemp, Log, TEXT("f1650.Menu.Open page %d"), static_cast<int32>(Page));
			}
		};
		if (Delay > 0.f)
		{
			FTimerHandle H;
			World->GetTimerManager().SetTimer(H, FTimerDelegate::CreateLambda(Open), Delay, false);
		}
		else
		{
			Open();
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GF1650SettingsCycle(TEXT("f1650.Settings.Cycle"), TEXT("Cycle one setting"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		UFrontiersSettingsSubsystem* S = UFrontiersSettingsSubsystem::Get(World);
		if (!S || Args.Num() == 0) return;
		S->Cycle(FName(*Args[0]), World);
		UE_LOG(LogTemp, Log, TEXT("f1650.Settings %s"), *S->GetRowText(FName(*Args[0])).ToString());
	}));

static FAutoConsoleCommandWithWorldAndArgs GF1650SettingsTest(TEXT("f1650.Settings.TestGraphics"), TEXT("Cycle every Graphics option"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* World)
	{
		UFrontiersSettingsSubsystem* S = UFrontiersSettingsSubsystem::Get(World);
		if (!S) return;
		int32 Steps = 0;
		for (const FName Id : S->GetRows(EFrontiersSettingPage::Graphics))
		{
			const int32 Start = S->GetIndex(Id);
			do
			{
				S->Cycle(Id, World);
				++Steps;
				static const TCHAR* Watch[] = { TEXT("r.ScreenPercentage"), TEXT("r.MSAACount"), TEXT("r.ShadowQuality"),
					TEXT("r.ViewDistanceScale"), TEXT("sg.TextureQuality"), TEXT("foliage.DensityScale") };
				FString CVars;
				for (const TCHAR* N : Watch)
				{
					if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(N))
					{
						CVars += FString::Printf(TEXT(" %s=%s"), N, *C->GetString());
					}
				}
				UE_LOG(LogTemp, Log, TEXT("f1650.TestGraphics %s |%s"), *S->GetRowText(Id).ToString(), *CVars);
			} while (S->GetIndex(Id) != Start && Steps < 200);
		}
		UE_LOG(LogTemp, Log, TEXT("f1650.TestGraphics done: %d clicks, settings back where they started"), Steps);
	}));
// f1650.Delay <seconds> <command ...>   run a console command later (e.g. ProfileGPU after streaming settles)
static FAutoConsoleCommandWithWorldAndArgs GF1650Delay(TEXT("f1650.Delay"), TEXT("Run a console command after a delay"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (!World || Args.Num() < 2) return;
		const float Delay = FCString::Atof(*Args[0]);
		FString Cmd;
		for (int32 i = 1; i < Args.Num(); ++i) { Cmd += (i > 1 ? TEXT(" ") : TEXT("")) + Args[i]; }
		TWeakObjectPtr<UWorld> WeakW(World);
		FTimerHandle H;
		World->GetTimerManager().SetTimer(H, FTimerDelegate::CreateLambda([WeakW, Cmd]()
		{
			if (UWorld* W = WeakW.Get())
			{
				UE_LOG(LogTemp, Log, TEXT("f1650.Delay running: %s"), *Cmd);
				GEngine->Exec(W, *Cmd);
			}
		}), FMath::Max(Delay, 0.01f), false);
	}));
// f1650.Fly X Y Z Yaw [Pitch]   put the player's camera at an exact point (no ground trace), flying, for inspection shots
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/CameraComponent.h"
#include "HeadMountedDisplayFunctionLibrary.h"
static FAutoConsoleCommandWithWorldAndArgs GF1650Fly(TEXT("f1650.Fly"), TEXT("Place the player at X Y Z (cm) facing Yaw [Pitch], flying"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (!World || Args.Num() < 4) return;
		ACharacter* C = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(World, 0));
		APlayerController* PC = UGameplayStatics::GetPlayerController(World, 0);
		if (!C || !PC) return;
		const FVector L(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2]));
		const float Yaw = FCString::Atof(*Args[3]);
		const float Pitch = Args.Num() > 4 ? FCString::Atof(*Args[4]) : 0.f;
		if (UCharacterMovementComponent* M = C->GetCharacterMovement())
		{
			M->SetMovementMode(MOVE_Flying);
			M->StopMovementImmediately();
		}
		C->SetActorEnableCollision(false);
		C->SetActorLocation(L, false, nullptr, ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(Pitch, Yaw, 0.f));
		// Desktop (no headset): the VR camera ignores control pitch, so tilt the camera itself for inspection shots.
		if (!UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled())
		{
			if (UCameraComponent* Cam = C->FindComponentByClass<UCameraComponent>())
			{
				Cam->SetRelativeRotation(FRotator(Pitch, 0.f, 0.f));
			}
		}
		C->SetActorRotation(FRotator(0.f, Yaw, 0.f));
		UE_LOG(LogTemp, Log, TEXT("f1650.Fly %s yaw %.0f pitch %.0f"), *L.ToCompactString(), Yaw, Pitch);
	}));

// f1650.Chop.Test [Hits=14] [Damage=25]   the code path an axe swing takes (ApplyPointDamage with an Axe-tagged causer):
// the nearest choppable tree instance to the player becomes an AFrontiersTree, then one hit every 0.5 s at 80 cm up the
// trunk until it falls; logs every step and where the tree lies 10 s after the last hit.
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Core/FrontiersTypes.h"
#include "World/FrontiersInstanceField.h"
#include "World/FrontiersTree.h"
#include "Engine/DamageEvents.h"
static FAutoConsoleCommandWithWorldAndArgs GF1650ChopTest(TEXT("f1650.Chop.Test"), TEXT("Axe-hit the nearest choppable tree until it falls"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APawn* P = World ? UGameplayStatics::GetPlayerPawn(World, 0) : nullptr;
		if (!P) return;
		const int32 Hits = Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 14;
		const float Damage = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 25.f;
		const FVector L = P->GetActorLocation();
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Axe = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform(L), SP);
		if (!Axe) return;
		Axe->Tags.Add(FrontiersTags::Axe);
		// candidates: every instance within 60 m, nearest first
		struct FCand { AFrontiersInstanceField* F; UHierarchicalInstancedStaticMeshComponent* C; int32 I; FVector At; float D; };
		TArray<FCand> Cands;
		for (TActorIterator<AFrontiersInstanceField> It(World); It; ++It)
		{
			TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
			It->GetComponents(Comps);
			for (UHierarchicalInstancedStaticMeshComponent* C : Comps)
			{
				for (const int32 I : C->GetInstancesOverlappingSphere(L, 6000.f, true))
				{
					FTransform T;
					if (C->GetInstanceTransform(I, T, true))
					{
						Cands.Add({*It, C, I, T.GetLocation(), static_cast<float>(FVector::Dist2D(T.GetLocation(), L))});
					}
				}
			}
		}
		Cands.Sort([](const FCand& A, const FCand& B) { return A.D < B.D; });
		FVector Base = FVector::ZeroVector;
		float Got = 0.f;
		int32 Tried = 0;
		for (const FCand& K : Cands)
		{
			if (++Tried > 400) break;
			FHitResult H;
			H.Component = K.C;
			H.Item = K.I;
			H.ImpactPoint = K.At + FVector(0.f, 0.f, 80.f);
			H.Location = H.ImpactPoint;
			H.ImpactNormal = (L - K.At).GetSafeNormal2D();
			H.HitObjectHandle = FActorInstanceHandle(K.F);
			Got = UGameplayStatics::ApplyPointDamage(K.F, Damage, -H.ImpactNormal, H, nullptr, Axe, UDamageType::StaticClass());
			if (Got > 0.f)
			{
				Base = K.At;
				UE_LOG(LogTemp, Log, TEXT("f1650.Chop.Test: instance %d of %s (%s) at %.0f m became a tree; first hit %.1f"),
					K.I, *K.F->GetName(), *K.C->GetName(), K.D / 100.f, Got);
				break;
			}
		}
		if (Got <= 0.f)
		{
			UE_LOG(LogTemp, Warning, TEXT("f1650.Chop.Test: no choppable instance answered (%d candidates within 60 m, %d tried)"), Cands.Num(), Tried);
			Axe->Destroy();
			return;
		}
		AFrontiersTree* Tree = nullptr;
		float Best = 1e9f;
		for (TActorIterator<AFrontiersTree> It(World); It; ++It)
		{
			const float D = FVector::Dist2D(It->GetActorLocation(), Base);
			if (D < Best) { Best = D; Tree = *It; }
		}
		if (!Tree)
		{
			UE_LOG(LogTemp, Warning, TEXT("f1650.Chop.Test: no AFrontiersTree near the hit"));
			return;
		}
		TWeakObjectPtr<AFrontiersTree> WTree(Tree);
		TWeakObjectPtr<AActor> WAxe(Axe);
		TSharedRef<int32> N = MakeShared<int32>(1);
		TSharedRef<FTimerHandle> Hd = MakeShared<FTimerHandle>();
		World->GetTimerManager().SetTimer(*Hd, FTimerDelegate::CreateLambda([WTree, WAxe, N, Hd, Hits, Damage, Base, L, World]()
		{
			AFrontiersTree* T = WTree.Get();
			if (!T || !WAxe.IsValid() || T->IsFelled() || *N >= Hits)
			{
				World->GetTimerManager().ClearTimer(*Hd);
				UE_LOG(LogTemp, Log, TEXT("f1650.Chop.Test: %d hits, felled %d, progress %.2f"), *N, T ? T->IsFelled() : 0, T ? T->GetChopProgress() : -1.f);
				FTimerHandle After;
				World->GetTimerManager().SetTimer(After, FTimerDelegate::CreateLambda([WTree]()
				{
					if (AFrontiersTree* T2 = WTree.Get())
					{
						FVector O, E;
						T2->GetActorBounds(false, O, E);
						UE_LOG(LogTemp, Log, TEXT("f1650.Chop.Test: 10 s later: felled %d, bounds centre %s extent %s"), T2->IsFelled(), *O.ToCompactString(), *E.ToCompactString());
					}
				}), 10.f, false);
				if (WAxe.IsValid()) WAxe->Destroy();
				return;
			}
			FHitResult H;
			H.ImpactPoint = Base + FVector(0.f, 0.f, 80.f) + (L - Base).GetSafeNormal2D() * 10.f;
			H.Location = H.ImpactPoint;
			H.ImpactNormal = (L - Base).GetSafeNormal2D();
			H.HitObjectHandle = FActorInstanceHandle(T);
			const float D = UGameplayStatics::ApplyPointDamage(T, Damage, -H.ImpactNormal, H, nullptr, WAxe.Get(), UDamageType::StaticClass());
			++*N;
			UE_LOG(LogTemp, Log, TEXT("f1650.Chop.Test: hit %d dealt %.1f, progress %.2f"), *N, D, T->GetChopProgress());
		}), 0.5f, true);
	}));
// f1650.Gun.Test <matchlock|flintlock> <stage 0..3>   put the nearest gun of that lock 70 cm in front of the camera,
// side-on, and set its lock pose (AFrontiersFirearm::DebugLockStage); stage 3 loads, primes and pulls the trigger.
#include "Weapons/FrontiersFirearm.h"
static FAutoConsoleCommandWithWorldAndArgs GF1650GunTest(TEXT("f1650.Gun.Test"), TEXT("Pose / fire the nearest matchlock or flintlock"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APawn* P = World ? UGameplayStatics::GetPlayerPawn(World, 0) : nullptr;
		if (!P || Args.Num() < 2) return;
		const bool bFlint = Args[0].StartsWith(TEXT("f"));
		const int32 Stage = FCString::Atoi(*Args[1]);
		UCameraComponent* Cam = P->FindComponentByClass<UCameraComponent>();
		const FVector Eye = Cam ? Cam->GetComponentLocation() : P->GetActorLocation();
		const FRotator View = Cam ? Cam->GetComponentRotation() : P->GetActorRotation();
		AFrontiersFirearm* Best = nullptr;
		float BestD = 1e12f;
		for (TActorIterator<AFrontiersFirearm> It(World); It; ++It)
		{
			if ((It->Lock == EFirearmLock::Flintlock) != bFlint) continue;
			const float D = FVector::DistSquared(It->GetActorLocation(), Eye);
			if (D < BestD) { BestD = D; Best = *It; }
		}
		if (!Best)
		{
			// none placed (the slice has no flintlock): spawn the Blueprint
			const TCHAR* Path = bFlint ? TEXT("/Game/Blueprints/Weapons/BP_Firearm_Flintlock.BP_Firearm_Flintlock_C")
			                           : TEXT("/Game/Blueprints/Weapons/BP_Firearm_Matchlock.BP_Firearm_Matchlock_C");
			if (UClass* Cls = LoadClass<AFrontiersFirearm>(nullptr, Path))
			{
				FActorSpawnParameters SP;
				SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				Best = World->SpawnActor<AFrontiersFirearm>(Cls, FTransform(Eye + FVector(0.f, 0.f, 200.f)), SP);
			}
			if (!Best)
			{
				UE_LOG(LogTemp, Warning, TEXT("f1650.Gun.Test: no %s in the level and none could be spawned"), bFlint ? TEXT("flintlock") : TEXT("matchlock"));
				return;
			}
			UE_LOG(LogTemp, Log, TEXT("f1650.Gun.Test: spawned %s"), *Best->GetName());
		}
		if (Stage == 0)
		{
			TArray<UPrimitiveComponent*> Prims;
			Best->GetComponents(Prims);
			for (UPrimitiveComponent* C : Prims) C->SetSimulatePhysics(false);
			// side-on: the barrel across the view, lock (right side of the gun) toward the camera
			const FVector Fwd = View.Vector().GetSafeNormal2D();
			const FRotator Yaw(0.f, View.Yaw + 90.f, 0.f);
			Best->SetActorLocationAndRotation(Eye + Fwd * 70.f + FVector(0.f, 0.f, -15.f), Yaw, false, nullptr, ETeleportType::TeleportPhysics);
			UE_LOG(LogTemp, Log, TEXT("f1650.Gun.Test: %s placed in front of the camera"), *Best->GetName());
		}
		Best->DebugLockStage(Stage);
	}));
// f1650.Test.Walk [Seconds=3]   push the move stick forward from code for N seconds and log what the pawn does
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
static FAutoConsoleCommandWithWorldAndArgs GF1650TestWalk(TEXT("f1650.Test.Walk"), TEXT("Walk forward from code and log movement"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APawn* P = World ? UGameplayStatics::GetPlayerPawn(World, 0) : nullptr;
		ACharacter* C = Cast<ACharacter>(P);
		if (!C) return;
		const float Secs = Args.Num() ? FCString::Atof(*Args[0]) : 3.f;
		TSharedRef<float> Left = MakeShared<float>(Secs);
		TSharedRef<FTimerHandle> H = MakeShared<FTimerHandle>();
		TWeakObjectPtr<ACharacter> WC(C);
		const FVector Start = C->GetActorLocation();
		{
			UCharacterMovementComponent* M0 = C->GetCharacterMovement();
			UCapsuleComponent* Cap = C->GetCapsuleComponent();
			TArray<FOverlapResult> Ov;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(WalkTest), false, C);
			World->OverlapMultiByChannel(Ov, Cap->GetComponentLocation(), Cap->GetComponentQuat(), ECC_Pawn, Cap->GetCollisionShape(-1.f), Q);
			FString OvS;
			for (const FOverlapResult& O : Ov) { if (O.GetComponent() && O.bBlockingHit) OvS += FString::Printf(TEXT("%s.%s "), O.GetActor() ? *O.GetActor()->GetName() : TEXT("?"), *O.GetComponent()->GetName()); }
			UE_LOG(LogTemp, Log, TEXT("f1650.Test.Walk setup: root %s attach %s updated %s simphys %d gravity %.2f active %d capsule r %.0f hh %.0f coll %d blocking overlaps [%s] basedon %s"),
				*C->GetRootComponent()->GetName(), C->GetRootComponent()->GetAttachParent() ? *C->GetRootComponent()->GetAttachParent()->GetName() : TEXT("none"),
				M0 && M0->UpdatedComponent ? *M0->UpdatedComponent->GetName() : TEXT("none"), Cap->IsSimulatingPhysics(), M0 ? M0->GravityScale : -1.f,
				M0 ? M0->IsActive() : -1, Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight(), (int32)Cap->GetCollisionEnabled(), *OvS,
				C->GetMovementBase() ? *C->GetMovementBase()->GetName() : TEXT("none"));
		}
		World->GetTimerManager().SetTimer(*H, FTimerDelegate::CreateLambda([WC, Left, H, World, Start]()
		{
			ACharacter* Ch = WC.Get();
			if (!Ch) return;
			Ch->AddMovementInput(Ch->GetActorForwardVector(), 1.f);
			*Left -= World->GetDeltaSeconds();
			const UCharacterMovementComponent* M = Ch->GetCharacterMovement();
			static double LastLog = 0.0;
			const double Now = FPlatformTime::Seconds();
			if (*Left <= 0.f || Now - LastLog > 0.75)
			{
				UE_LOG(LogTemp, Log, TEXT("f1650.Test.Walk: mode %d vel %.0f at %s (moved %.0f cm) controller %s tick %d"),
					M ? (int32)M->MovementMode : -1, Ch->GetVelocity().Size(), *Ch->GetActorLocation().ToCompactString(),
					FVector::Dist2D(Start, Ch->GetActorLocation()), Ch->GetController() ? *Ch->GetController()->GetName() : TEXT("none"),
					M ? M->IsComponentTickEnabled() : -1);
				LastLog = Now;
			}
			if (*Left <= 0.f) World->GetTimerManager().ClearTimer(*H);
		}), 0.001f, true);   // every frame, like a held stick
	}));
// f1650.Test.Jump   jump once and log the peak height above the start
static FAutoConsoleCommandWithWorld GF1650TestJump(TEXT("f1650.Test.Jump"), TEXT("Jump and log the peak"),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		ACharacter* C = World ? Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(World, 0)) : nullptr;
		if (!C) return;
		C->Jump();
		const float Z0 = C->GetActorLocation().Z;
		TSharedRef<float> Peak = MakeShared<float>(Z0);
		TSharedRef<int32> N = MakeShared<int32>(0);
		TSharedRef<FTimerHandle> H = MakeShared<FTimerHandle>();
		TWeakObjectPtr<ACharacter> WC(C);
		World->GetTimerManager().SetTimer(*H, FTimerDelegate::CreateLambda([WC, Peak, N, H, World, Z0]()
		{
			ACharacter* Ch = WC.Get();
			if (!Ch) return;
			*Peak = FMath::Max(*Peak, (float)Ch->GetActorLocation().Z);
			if (++*N == 2) Ch->StopJumping();
			if (*N >= 60)
			{
				World->GetTimerManager().ClearTimer(*H);
				UE_LOG(LogTemp, Log, TEXT("f1650.Test.Jump: peak %.0f cm above the start, back at %.0f, mode %d"), *Peak - Z0,
					Ch->GetActorLocation().Z - Z0, (int32)Ch->GetCharacterMovement()->MovementMode);
			}
		}), 0.02f, true);
	}));
#endif

#undef LOCTEXT_NAMESPACE
