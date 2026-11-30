#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "FrontiersMenuWidget.generated.h"

class UButton;
class UTextBlock;
class UVerticalBox;
class UFrontiersMenuWidget;
class AFrontiersVRCharacter;

/** Which set of entries the menu shows. */
UENUM(BlueprintType)
enum class EFrontiersMenuPage : uint8
{
	/** Title screen when the level starts: Continue / New Game / Settings / Quit. */
	Start,
	/** In-game pause menu. */
	Pause,
	/** Comfort and accessibility options. */
	Settings,
	/** Graphics quality (UFrontiersSettingsSubsystem, EFrontiersSettingPage::Graphics). */
	Graphics,
	/** World and sound options, plus travel to the level's waypoints. */
	World,
	/** A title and a line of text, no buttons (intro card, death notice). */
	Message
};

/** Commands the menu sends to its owner. */
namespace FrontiersMenuCommands
{
	static const FName Continue(TEXT("Continue"));
	static const FName NewGame(TEXT("NewGame"));
	static const FName Settings(TEXT("Settings"));
	static const FName Quit(TEXT("Quit"));
	static const FName Resume(TEXT("Resume"));
	static const FName Save(TEXT("Save"));
	static const FName Load(TEXT("Load"));
	static const FName Back(TEXT("Back"));
	static const FName TurnMode(TEXT("TurnMode"));
	static const FName SnapAngle(TEXT("SnapAngle"));
	static const FName MoveDirection(TEXT("MoveDirection"));
	static const FName Teleport(TEXT("Teleport"));
	static const FName RunMode(TEXT("RunMode"));
	static const FName Handedness(TEXT("Handedness"));
	static const FName Graphics(TEXT("Graphics"));
	static const FName World(TEXT("World"));
	static const FName RespawnAtCamp(TEXT("RespawnAtCamp"));
	/** Prefixes: "Opt.<SettingId>" cycles a setting, "Go.<Waypoint>" travels to a waypoint. */
	static const FString OptionPrefix(TEXT("Opt."));
	static const FString TravelPrefix(TEXT("Go."));
}

/** One per button: UButton::OnClicked has no parameters, so each button gets a tiny forwarder that knows its command. */
UCLASS()
class UFrontiersMenuButtonProxy : public UObject
{
	GENERATED_BODY()
public:
	FName Command;
	TWeakObjectPtr<UFrontiersMenuWidget> Menu;

	UFUNCTION()
	void HandleClicked();
	UFUNCTION()
	void HandleHovered();
};

DECLARE_DELEGATE_OneParam(FFrontiersMenuCommandEvent, FName /*Command*/);

/**
 * The in-VR menu, built entirely in C++ (no widget blueprint needed) and shown on a world-space
 * UWidgetComponent (see AFrontiersMenuActor). Styled as a dark walnut board with parchment text.
 * Settings rows are buttons that cycle their value; labels are refreshed from the player each time the page opens.
 */
UCLASS()
class FRONTIERS1650_API UFrontiersMenuWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Raised for every button press. Owner (the player) decides what each command does. */
	FFrontiersMenuCommandEvent OnCommand;
	/** Raised when the pointer moves onto a button (the owner plays a light haptic tick). */
	FSimpleDelegate OnHover;

	void ShowPage(EFrontiersMenuPage Page);
	EFrontiersMenuPage GetPage() const { return CurrentPage; }

	/** Start page: whether Continue is offered. */
	void SetCanContinue(bool bCan);
	/** Message page contents. */
	void SetMessage(const FText& Title, const FText& Body);
	/** Settings labels are read from this player. */
	void SetPlayer(AFrontiersVRCharacter* InPlayer);
	void RefreshSettingsLabels();

	/** Called by the button proxies. */
	void NotifyButtonClicked(FName Command);
	void NotifyButtonHovered();

	/** Pixel size the widget component should render at. */
	static FVector2D GetDesiredDrawSize() { return FVector2D(900.f, 1100.f); }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

private:
	void BuildTree();
	/** bCompact: smaller text and spacing, for the long option pages. */
	UButton* AddButton(UVerticalBox* Box, FName Command, const FText& Label, bool bCompact = false);
	UTextBlock* MakeText(const FText& Text, int32 Size, const FLinearColor& Color);
	void SetButtonLabel(FName Command, const FText& Label);
	/** Fill the Graphics / World boxes from the settings subsystem (once, the first time they are shown). */
	void BuildOptionPages();
	bool bOptionPagesBuilt = false;
	TArray<FName> GraphicsRows;
	TArray<FName> WorldRows;

	UPROPERTY() TObjectPtr<UTextBlock> TitleText;
	UPROPERTY() TObjectPtr<UTextBlock> SubtitleText;
	UPROPERTY() TObjectPtr<UVerticalBox> StartBox;
	UPROPERTY() TObjectPtr<UVerticalBox> PauseBox;
	UPROPERTY() TObjectPtr<UVerticalBox> SettingsBox;
	UPROPERTY() TObjectPtr<UVerticalBox> GraphicsBox;
	UPROPERTY() TObjectPtr<UVerticalBox> WorldBox;
	UPROPERTY() TObjectPtr<UTextBlock> MessageText;
	UPROPERTY() TObjectPtr<UButton> ContinueButton;
	UPROPERTY() TArray<TObjectPtr<UFrontiersMenuButtonProxy>> Proxies;
	UPROPERTY() TMap<FName, TObjectPtr<UTextBlock>> ButtonLabels;

	TWeakObjectPtr<AFrontiersVRCharacter> Player;
	EFrontiersMenuPage CurrentPage = EFrontiersMenuPage::Start;
	bool bCanContinue = false;
	FText MessageTitle;
	FText MessageBody;
};
