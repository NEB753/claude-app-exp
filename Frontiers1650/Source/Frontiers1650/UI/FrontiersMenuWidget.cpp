#include "UI/FrontiersMenuWidget.h"
#include "Core/FrontiersVRCharacter.h"
#include "UI/FrontiersSettings.h"

#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/Button.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

#define LOCTEXT_NAMESPACE "FrontiersMenu"

namespace
{
	// Walnut board, parchment text, brass accents. Kept to a few flat colours: cheap to draw, readable in a headset.
	const FLinearColor BoardColor(0.035f, 0.022f, 0.014f, 0.94f);
	const FLinearColor EdgeColor(0.36f, 0.26f, 0.12f, 1.f);
	const FLinearColor ParchmentColor(0.93f, 0.86f, 0.70f, 1.f);
	const FLinearColor DimParchmentColor(0.70f, 0.63f, 0.50f, 1.f);
	const FLinearColor ButtonColor(0.11f, 0.07f, 0.045f, 1.f);
	const FLinearColor ButtonHoverColor(0.42f, 0.29f, 0.11f, 1.f);
	const FLinearColor ButtonPressColor(0.62f, 0.44f, 0.18f, 1.f);
}

void UFrontiersMenuButtonProxy::HandleClicked()
{
	if (UFrontiersMenuWidget* M = Menu.Get()) M->NotifyButtonClicked(Command);
}

void UFrontiersMenuButtonProxy::HandleHovered()
{
	if (UFrontiersMenuWidget* M = Menu.Get()) M->NotifyButtonHovered();
}

TSharedRef<SWidget> UFrontiersMenuWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildTree();
	}
	return Super::RebuildWidget();
}

UTextBlock* UFrontiersMenuWidget::MakeText(const FText& Text, int32 Size, const FLinearColor& Color)
{
	UTextBlock* T = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass());
	T->SetText(Text);
	FSlateFontInfo Font = T->GetFont();
	Font.Size = Size;
	T->SetFont(Font);
	T->SetColorAndOpacity(FSlateColor(Color));
	T->SetJustification(ETextJustify::Center);
	T->SetAutoWrapText(true);
	return T;
}

UButton* UFrontiersMenuWidget::AddButton(UVerticalBox* Box, FName Command, const FText& Label, bool bCompact)
{
	UButton* B = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass());
	FButtonStyle Style = B->GetStyle();
	Style.SetNormal(FSlateRoundedBoxBrush(ButtonColor, 14.f, EdgeColor, 2.f));
	Style.SetHovered(FSlateRoundedBoxBrush(ButtonHoverColor, 14.f, ParchmentColor, 3.f));
	Style.SetPressed(FSlateRoundedBoxBrush(ButtonPressColor, 14.f, ParchmentColor, 3.f));
	Style.SetNormalPadding(bCompact ? FMargin(12.f, 6.f) : FMargin(12.f, 10.f));
	Style.SetPressedPadding(bCompact ? FMargin(12.f, 8.f, 12.f, 4.f) : FMargin(12.f, 12.f, 12.f, 8.f));
	B->SetStyle(Style);

	UTextBlock* T = MakeText(Label, bCompact ? 32 : 40, ParchmentColor);
	B->SetContent(T);
	ButtonLabels.Add(Command, T);

	UFrontiersMenuButtonProxy* P = NewObject<UFrontiersMenuButtonProxy>(this);
	P->Command = Command;
	P->Menu = this;
	Proxies.Add(P);
	B->OnClicked.AddDynamic(P, &UFrontiersMenuButtonProxy::HandleClicked);
	B->OnHovered.AddDynamic(P, &UFrontiersMenuButtonProxy::HandleHovered);

	UVerticalBoxSlot* S = Box->AddChildToVerticalBox(B);
	S->SetPadding(bCompact ? FMargin(40.f, 5.f) : FMargin(40.f, 9.f));
	S->SetHorizontalAlignment(HAlign_Fill);
	return B;
}

void UFrontiersMenuWidget::BuildTree()
{
	USizeBox* Root = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass());
	const FVector2D Size = GetDesiredDrawSize();
	Root->SetWidthOverride(Size.X);
	Root->SetHeightOverride(Size.Y);
	WidgetTree->RootWidget = Root;

	UBorder* Board = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass());
	Board->SetBrush(FSlateRoundedBoxBrush(BoardColor, 28.f, EdgeColor, 6.f));
	Board->SetPadding(FMargin(30.f, 40.f));
	Root->SetContent(Board);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Board->SetContent(Column);

	TitleText = MakeText(LOCTEXT("Title", "FRONTIERS: 1650"), 64, ParchmentColor);
	Column->AddChildToVerticalBox(TitleText)->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f));
	SubtitleText = MakeText(FText::GetEmpty(), 30, DimParchmentColor);
	Column->AddChildToVerticalBox(SubtitleText)->SetPadding(FMargin(0.f, 0.f, 0.f, 26.f));

	StartBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Column->AddChildToVerticalBox(StartBox);
	ContinueButton = AddButton(StartBox, FrontiersMenuCommands::Continue, LOCTEXT("Continue", "Continue"));
	AddButton(StartBox, FrontiersMenuCommands::NewGame, LOCTEXT("NewGame", "New Game"));
	AddButton(StartBox, FrontiersMenuCommands::Settings, LOCTEXT("Settings", "Settings"));
	AddButton(StartBox, FrontiersMenuCommands::Quit, LOCTEXT("Quit", "Quit"));

	PauseBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Column->AddChildToVerticalBox(PauseBox);
	AddButton(PauseBox, FrontiersMenuCommands::Resume, LOCTEXT("Resume", "Resume"));
	AddButton(PauseBox, FrontiersMenuCommands::Save, LOCTEXT("Save", "Save Game"));
	AddButton(PauseBox, FrontiersMenuCommands::Load, LOCTEXT("Load", "Load Last Save"));
	AddButton(PauseBox, FrontiersMenuCommands::Graphics, LOCTEXT("Graphics", "Graphics"));
	AddButton(PauseBox, FrontiersMenuCommands::World, LOCTEXT("WorldSound", "World & Sound"));
	AddButton(PauseBox, FrontiersMenuCommands::Settings, LOCTEXT("Settings2", "Comfort & Controls"));
	// Same command as the start page: restarts the level as a fresh game.
	AddButton(PauseBox, FrontiersMenuCommands::NewGame, LOCTEXT("Restart", "New Game"));
	AddButton(PauseBox, FrontiersMenuCommands::Quit, LOCTEXT("Quit2", "Quit"));

	SettingsBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Column->AddChildToVerticalBox(SettingsBox);
	AddButton(SettingsBox, FrontiersMenuCommands::TurnMode, FText::GetEmpty());
	AddButton(SettingsBox, FrontiersMenuCommands::SnapAngle, FText::GetEmpty());
	AddButton(SettingsBox, FrontiersMenuCommands::MoveDirection, FText::GetEmpty());
	AddButton(SettingsBox, FrontiersMenuCommands::Teleport, FText::GetEmpty());
	AddButton(SettingsBox, FrontiersMenuCommands::RunMode, FText::GetEmpty());
	AddButton(SettingsBox, FrontiersMenuCommands::Handedness, FText::GetEmpty());
	USpacer* Gap = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass());
	Gap->SetSize(FVector2D(1.f, 18.f));
	SettingsBox->AddChildToVerticalBox(Gap);
	AddButton(SettingsBox, FrontiersMenuCommands::Back, LOCTEXT("Back", "Back"));

	GraphicsBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Column->AddChildToVerticalBox(GraphicsBox);
	WorldBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Column->AddChildToVerticalBox(WorldBox);

	MessageText = MakeText(FText::GetEmpty(), 38, ParchmentColor);
	Column->AddChildToVerticalBox(MessageText)->SetPadding(FMargin(30.f, 40.f));

	ShowPage(CurrentPage);
}

void UFrontiersMenuWidget::ShowPage(EFrontiersMenuPage Page)
{
	CurrentPage = Page;
	if (!TitleText) return; // tree not built yet; applied in BuildTree

	auto Show = [](UWidget* W, bool bShow) { if (W) W->SetVisibility(bShow ? ESlateVisibility::Visible : ESlateVisibility::Collapsed); };
	Show(StartBox, Page == EFrontiersMenuPage::Start);
	Show(PauseBox, Page == EFrontiersMenuPage::Pause);
	Show(SettingsBox, Page == EFrontiersMenuPage::Settings);
	if (Page == EFrontiersMenuPage::Graphics || Page == EFrontiersMenuPage::World) BuildOptionPages();
	Show(GraphicsBox, Page == EFrontiersMenuPage::Graphics);
	Show(WorldBox, Page == EFrontiersMenuPage::World);
	Show(MessageText, Page == EFrontiersMenuPage::Message);
	Show(ContinueButton, bCanContinue);

	switch (Page)
	{
	case EFrontiersMenuPage::Start:
		TitleText->SetText(LOCTEXT("Title", "FRONTIERS: 1650"));
		SubtitleText->SetText(LOCTEXT("StartSub", "The northern woods, autumn"));
		break;
	case EFrontiersMenuPage::Pause:
		TitleText->SetText(LOCTEXT("Paused", "Paused"));
		SubtitleText->SetText(LOCTEXT("PauseSub", "The fire will keep"));
		break;
	case EFrontiersMenuPage::Settings:
		TitleText->SetText(LOCTEXT("SettingsTitle", "Settings"));
		SubtitleText->SetText(LOCTEXT("SettingsSub", "Comfort and controls"));
		RefreshSettingsLabels();
		break;
	case EFrontiersMenuPage::Graphics:
		TitleText->SetText(LOCTEXT("GraphicsTitle", "Graphics"));
		SubtitleText->SetText(LOCTEXT("GraphicsSub", "Click a line to change it"));
		RefreshSettingsLabels();
		break;
	case EFrontiersMenuPage::World:
		TitleText->SetText(LOCTEXT("WorldTitle", "World & Sound"));
		SubtitleText->SetText(LOCTEXT("WorldSub", "Roanoke Island"));
		RefreshSettingsLabels();
		break;
	case EFrontiersMenuPage::Message:
		TitleText->SetText(MessageTitle);
		SubtitleText->SetText(FText::GetEmpty());
		MessageText->SetText(MessageBody);
		break;
	}
}

void UFrontiersMenuWidget::SetCanContinue(bool bCan)
{
	bCanContinue = bCan;
	if (ContinueButton) ContinueButton->SetVisibility(bCan ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
}

void UFrontiersMenuWidget::SetMessage(const FText& Title, const FText& Body)
{
	MessageTitle = Title;
	MessageBody = Body;
	if (CurrentPage == EFrontiersMenuPage::Message) ShowPage(CurrentPage);
}

void UFrontiersMenuWidget::SetPlayer(AFrontiersVRCharacter* InPlayer)
{
	Player = InPlayer;
}

void UFrontiersMenuWidget::SetButtonLabel(FName Command, const FText& Label)
{
	if (TObjectPtr<UTextBlock>* T = ButtonLabels.Find(Command))
	{
		(*T)->SetText(Label);
	}
}

void UFrontiersMenuWidget::BuildOptionPages()
{
	if (bOptionPagesBuilt || !GraphicsBox || !WorldBox) return;
	UFrontiersSettingsSubsystem* S = UFrontiersSettingsSubsystem::Get(this);
	if (!S) return;
	bOptionPagesBuilt = true;
	namespace C = FrontiersMenuCommands;
	auto Gap = [this](UVerticalBox* Box)
	{
		USpacer* G = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass());
		G->SetSize(FVector2D(1.f, 14.f));
		Box->AddChildToVerticalBox(G);
	};

	GraphicsRows = S->GetRows(EFrontiersSettingPage::Graphics);
	for (const FName& Id : GraphicsRows)
	{
		AddButton(GraphicsBox, FName(*(C::OptionPrefix + Id.ToString())), S->GetRowText(Id), true);
	}
	Gap(GraphicsBox);
	AddButton(GraphicsBox, C::Back, LOCTEXT("Back", "Back"), true);

	WorldRows = S->GetRows(EFrontiersSettingPage::World);
	for (const FName& Id : WorldRows)
	{
		AddButton(WorldBox, FName(*(C::OptionPrefix + Id.ToString())), S->GetRowText(Id), true);
	}
	Gap(WorldBox);
	TArray<FName> Waypoints = UFrontiersSettingsSubsystem::FindWaypoints(GetWorld());
	Waypoints.SetNum(FMath::Min(Waypoints.Num(), 5));    // the board fits five
	for (const FName& W : Waypoints)
	{
		AddButton(WorldBox, FName(*(C::TravelPrefix + W.ToString())),
			FText::Format(LOCTEXT("GoFmt", "Go to {0}"), FText::FromName(W)), true);
	}
	AddButton(WorldBox, C::RespawnAtCamp, LOCTEXT("ToCamp", "Return to camp"), true);
	Gap(WorldBox);
	AddButton(WorldBox, C::Back, LOCTEXT("Back", "Back"), true);
}

void UFrontiersMenuWidget::RefreshSettingsLabels()
{
	if (const UFrontiersSettingsSubsystem* S = UFrontiersSettingsSubsystem::Get(this))
	{
		for (const FName& Id : GraphicsRows)
		{
			SetButtonLabel(FName(*(FrontiersMenuCommands::OptionPrefix + Id.ToString())), S->GetRowText(Id));
		}
		for (const FName& Id : WorldRows)
		{
			SetButtonLabel(FName(*(FrontiersMenuCommands::OptionPrefix + Id.ToString())), S->GetRowText(Id));
		}
	}
	const AFrontiersVRCharacter* P = Player.Get();
	if (!P) return;
	const bool bSnap = P->TurnMode == EFrontiersTurnMode::Snap;
	SetButtonLabel(FrontiersMenuCommands::TurnMode, bSnap ? LOCTEXT("TurnSnap", "Turning: Snap") : LOCTEXT("TurnSmooth", "Turning: Smooth"));
	SetButtonLabel(FrontiersMenuCommands::SnapAngle, bSnap
		? FText::Format(LOCTEXT("SnapAngleFmt", "Snap angle: {0}°"), FText::AsNumber(FMath::RoundToInt(P->SnapTurnDegrees)))
		: FText::Format(LOCTEXT("SmoothSpeedFmt", "Turn speed: {0}°/s"), FText::AsNumber(FMath::RoundToInt(P->SmoothTurnDegreesPerSecond))));
	SetButtonLabel(FrontiersMenuCommands::MoveDirection, P->MoveOrientation == EFrontiersMoveOrientation::Head
		? LOCTEXT("MoveHead", "Walk where I look") : LOCTEXT("MoveHand", "Walk where I point"));
	SetButtonLabel(FrontiersMenuCommands::Teleport, P->bTeleportEnabled ? LOCTEXT("TeleOn", "Teleport: On") : LOCTEXT("TeleOff", "Teleport: Off"));
	SetButtonLabel(FrontiersMenuCommands::RunMode, P->bSprintToggle ? LOCTEXT("RunToggle", "Run: click left stick to toggle") : LOCTEXT("RunHold", "Run: hold left stick click"));
	SetButtonLabel(FrontiersMenuCommands::Handedness, P->bLeftHanded ? LOCTEXT("LeftHanded", "Hand: Left-handed") : LOCTEXT("RightHanded", "Hand: Right-handed"));
}

void UFrontiersMenuWidget::NotifyButtonClicked(FName Command)
{
	OnCommand.ExecuteIfBound(Command);
}

void UFrontiersMenuWidget::NotifyButtonHovered()
{
	OnHover.ExecuteIfBound();
}

#undef LOCTEXT_NAMESPACE
