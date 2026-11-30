#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "FrontiersSettings.generated.h"

class UExponentialHeightFogComponent;

/** Which menu page a setting row lives on. */
UENUM(BlueprintType)
enum class EFrontiersSettingPage : uint8
{
	Graphics,
	World
};

/** Player settings on disk (slot "Settings"), separate from game saves so New Game never resets them. */
UCLASS()
class FRONTIERS1650_API UFrontiersSettingsSave : public USaveGame
{
	GENERATED_BODY()
public:
	UPROPERTY()
	int32 Version = 1;

	/** Setting id -> chosen option index. Missing ids use the platform default. */
	UPROPERTY()
	TMap<FName, int32> Values;
};

/**
 * Graphics, sound and world settings for the in-VR menu (left controller menu button > Graphics / World & Sound).
 *
 * Each setting is a short list of options the menu cycles through with one click. Options and defaults differ by
 * platform: Quest standalone tops out at its budget (2K textures, 4x MSAA, 120% resolution), PC / Link offers more
 * (4K textures, 8x MSAA, 150% resolution, longer shadows). Choices are applied as console variables at "set by code"
 * priority, so they win over the device profile, and are saved to their own slot.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersSettingsSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	static UFrontiersSettingsSubsystem* Get(const UObject* WorldContext);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** Setting ids on a page, in display order. */
	TArray<FName> GetRows(EFrontiersSettingPage Page) const;

	/** "Label: Value" for a menu button. */
	FText GetRowText(FName Id) const;

	int32 GetIndex(FName Id) const;

	/** Next option (wraps), apply it, save. */
	void Cycle(FName Id, UWorld* World);

	/** Apply every setting to this world (call once the player exists, e.g. from the player's BeginPlay). */
	void ApplyAll(UWorld* World);

	/** 0..1, for AFrontiersAmbience. */
	float GetAmbienceVolume() const;

	/** Named places the World page offers to travel to: actors tagged "Waypoint.<Name>" (e.g. Waypoint.Wharf). */
	static TArray<FName> FindWaypoints(UWorld* World);
	static AActor* FindWaypoint(UWorld* World, FName Name);

	/** Setting ids. */
	// one per line: MSVC rejects several static members in one declaration of a DLL-exported class (C2487)
	static const FName Quality;
	static const FName Resolution;
	static const FName AntiAliasing;
	static const FName Shadows;
	static const FName ViewDistance;
	static const FName Detail;
	static const FName Textures;
	static const FName ShowFPS;
	static const FName Survival;
	static const FName Fog;
	static const FName MasterVolume;
	static const FName AmbienceVolume;
	static const FName HandAngle;

private:
	struct FDef
	{
		FName Id;
		FText Label;
		TArray<FText> Options;
		int32 Default = 0;
		EFrontiersSettingPage Page = EFrontiersSettingPage::Graphics;
	};

	void BuildDefs();
	const FDef* FindDef(FName Id) const;
	void Apply(FName Id, UWorld* World);
	void SaveSettings();

	TArray<FDef> Defs;
	TMap<FName, int32> Values;
	bool bStatFpsOn = false;

	/** Fog density as authored, per fog component, so Light/Heavy scale from the level's own value. */
	TMap<TWeakObjectPtr<UExponentialHeightFogComponent>, float> BaseFog;
};
