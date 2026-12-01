#include "UI/FrontiersMenuWidget.h"
#include "Core/FrontiersVRCharacter.h"
#include "UI/FrontiersSettings.h"

#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Engine/Font.h"
#include "Engine/FontFace.h"
#include "Fonts/CompositeFont.h"
#include "Engine/Texture2D.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Styling/SlateBrush.h"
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
	// A printed leaf in a walnut frame. Iron-gall ink on laid paper, the title rubricated in red as English printers did,
	// a faint ink wash under the line being pointed at. Flat colours stand in for the paper texture until it is imported.
	const FLinearColor FrameColor(0.045f, 0.028f, 0.016f, 1.f);
	const FLinearColor FrameEdgeColor(0.20f, 0.13f, 0.06f, 1.f);
	const FLinearColor PaperColor(0.78f, 0.69f, 0.52f, 1.f);
	const FLinearColor PaperEdgeColor(0.42f, 0.30f, 0.16f, 1.f);
	const FLinearColor InkColor(0.055f, 0.042f, 0.032f, 1.f);
	const FLinearColor FadedInkColor(0.24f, 0.19f, 0.13f, 1.f);
	const FLinearColor RubricColor(0.43f, 0.075f, 0.04f, 1.f);
	const FLinearColor HoverWash(0.20f, 0.12f, 0.05f, 0.16f);
	const FLinearColor PressWash(0.20f, 0.12f, 0.05f, 0.30f);
	const FLinearColor Clear(0.f, 0.f, 0.f, 0.f);

	template <typename T>
	T* LoadOptional(const TCHAR* Path)
	{
		return Cast<T>(StaticLoadObject(T::StaticClass(), nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
}

void UFrontiersMenuButtonProxy::HandleClicked()
{
	if (UFrontiersMenuWidget* M = Menu.Get()) M->NotifyButtonClicked(Command);
}

void UFrontiersMenuButtonProxy::HandleHovered()
{
	if (UFrontiersMenuWidget* M = Menu.Get()) M->NotifyButtonHovered(Command);
}

void UFrontiersMenuButtonProxy::HandleUnhovered()
{
	if (UFrontiersMenuWidget* M = Menu.Get()) M->NotifyButtonUnhovered(Command);
}

void UFrontiersMenuWidget::LoadStyleAssets()
{
	FellFont = LoadOptional<UFont>(TEXT("/Game/UI/Fonts/Font_Fell.Font_Fell"));
	if (!FellFont)
	{
		// UE 5.7's Python can't fill a UFont's composite font (FontData / TypefaceEntry aren't exposed), so setup_ui
		// only imports the two font faces; build the composite font from them here.
		UFontFace* Regular = LoadOptional<UFontFace>(TEXT("/Game/UI/Fonts/FF_Fell_Regular.FF_Fell_Regular"));
		UFontFace* Italic = LoadOptional<UFontFace>(TEXT("/Game/UI/Fonts/FF_Fell_Italic.FF_Fell_Italic"));
		if (Regular)
		{
			TSharedRef<FCompositeFont> Composite = MakeShared<FCompositeFont>();
			FTypefaceEntry& R = Composite->DefaultTypeface.Fonts.Add_GetRef(FTypefaceEntry(TEXT("Regular")));
			R.Font = FFontData(Regular);
			FTypefaceEntry& I = Composite->DefaultTypeface.Fonts.Add_GetRef(FTypefaceEntry(TEXT("Italic")));
			I.Font = FFontData(Italic ? Italic : Regular);
			FellFaces = { Regular, Italic };
			FellComposite = Composite;
		}
	}
	PaperTexture = LoadOptional<UTexture2D>(TEXT("/Game/UI/T_Paper.T_Paper"));
	PageSound = LoadOptional<USoundBase>(TEXT("/Game/Audio/UI/SW_UI_Page.SW_UI_Page"));
	ClickSound = LoadOptional<USoundBase>(TEXT("/Game/Audio/UI/SW_UI_Click.SW_UI_Click"));
	HoverSound = LoadOptional<USoundBase>(TEXT("/Game/Audio/UI/SW_UI_Hover.SW_UI_Hover"));
}

void UFrontiersMenuWidget::PlayUISound(USoundBase* Sound, float Volume) const
{
	if (Sound && GetWorld())
	{
		UGameplayStatics::PlaySound2D(this, Sound, Volume); // UI sound: plays while the game is paused
	}
}

void UFrontiersMenuWidget::AddRule(UVerticalBox* Box, float Top, float Bottom)
{
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass());
	auto Line = [this, Row]()
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass());
		SB->SetHeightOverride(2.f);
		UBorder* B = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass());
		B->SetBrushColor(FadedInkColor);
		SB->SetContent(B);
		UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(SB);
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	};
	Line();
	USizeBox* Lozenge = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass());
	Lozenge->SetWidthOverride(11.f);
	Lozenge->SetHeightOverride(11.f);
	UBorder* L = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass());
	L->SetBrushColor(RubricColor);
	Lozenge->SetContent(L);
	Lozenge->SetRenderTransformAngle(45.f);
	UHorizontalBoxSlot* LS = Row->AddChildToHorizontalBox(Lozenge);
	LS->SetPadding(FMargin(14.f, 0.f));
	LS->SetVerticalAlignment(VAlign_Center);
	Line();
	UVerticalBoxSlot* RS = Box->AddChildToVerticalBox(Row);
	RS->SetPadding(FMargin(70.f, Top, 70.f, Bottom));
}

TSharedRef<SWidget> UFrontiersMenuWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildTree();
	}
	return Super::RebuildWidget();
}

UTextBlock* UFrontiersMenuWidget::MakeText(const FText& Text, int32 Size, const FLinearColor& Color, bool bItalic, int32 LetterSpacing)
{
	UTextBlock* T = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass());
	T->SetText(Text);
	FSlateFontInfo Font = T->GetFont();
	if (FellFont)
	{
		Font.FontObject = FellFont;
		Font.TypefaceFontName = bItalic ? FName(TEXT("Italic")) : FName(TEXT("Regular"));
	}
	else if (FellComposite.IsValid())
	{
		Font.FontObject = nullptr;
		Font.CompositeFont = FellComposite;
		Font.TypefaceFontName = bItalic ? FName(TEXT("Italic")) : FName(TEXT("Regular"));
	}
	Font.Size = Size;
	Font.LetterSpacing = LetterSpacing;
	T->SetFont(Font);
	T->SetColorAndOpacity(FSlateColor(Color));
	T->SetJustification(ETextJustify::Center);
	T->SetAutoWrapText(true);
	return T;
}

UButton* UFrontiersMenuWidget::AddButton(UVerticalBox* Box, FName Command, const FText& Label, bool bCompact)
{
	UButton* B = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass());
	// A line of print, not a modern button: no fill until pointed at, then a faint ink wash and the text turns red.
	FButtonStyle Style = B->GetStyle();
	Style.SetNormal(FSlateRoundedBoxBrush(Clear, 4.f));
	Style.SetHovered(FSlateRoundedBoxBrush(HoverWash, 4.f));
	Style.SetPressed(FSlateRoundedBoxBrush(PressWash, 4.f));
	Style.SetNormalPadding(bCompact ? FMargin(12.f, 4.f) : FMargin(12.f, 7.f));
	Style.SetPressedPadding(bCompact ? FMargin(12.f, 6.f, 12.f, 2.f) : FMargin(12.f, 9.f, 12.f, 5.f));
	B->SetStyle(Style);
	B->SetBackgroundColor(FLinearColor::White);

	UTextBlock* T = MakeText(Label, bCompact ? 32 : 42, InkColor);
	B->SetContent(T);
	ButtonLabels.Add(Command, T);
	ButtonCommands.Add(B, Command);

	UFrontiersMenuButtonProxy* P = NewObject<UFrontiersMenuButtonProxy>(this);
	P->Command = Command;
	P->Menu = this;
	Proxies.Add(P);
	B->OnClicked.AddDynamic(P, &UFrontiersMenuButtonProxy::HandleClicked);
	B->OnHovered.AddDynamic(P, &UFrontiersMenuButtonProxy::HandleHovered);
	B->OnUnhovered.AddDynamic(P, &UFrontiersMenuButtonProxy::HandleUnhovered);

	UVerticalBoxSlot* S = Box->AddChildToVerticalBox(B);
	S->SetPadding(bCompact ? FMargin(60.f, 2.f) : FMargin(60.f, 4.f));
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

	LoadStyleAssets();

	// Walnut frame around the leaf.
	UBorder* Frame = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass());
	Frame->SetBrush(FSlateRoundedBoxBrush(FrameColor, 10.f, FrameEdgeColor, 4.f));
	Frame->SetPadding(FMargin(20.f));
	Root->SetContent(Frame);

	// The paper: the laid-paper texture if imported, else a flat paper tone with a browned edge.
	UBorder* Board = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass());
	if (PaperTexture)
	{
		FSlateBrush Paper;
		Paper.SetResourceObject(PaperTexture);
		Paper.ImageSize = GetDesiredDrawSize();
		Paper.DrawAs = ESlateBrushDrawType::Image;
		Paper.Tiling = ESlateBrushTileType::NoTile;
		Board->SetBrush(Paper);
	}
	else
	{
		Board->SetBrush(FSlateRoundedBoxBrush(PaperColor, 3.f, PaperEdgeColor, 3.f));
	}
	Board->SetPadding(FMargin(36.f, 44.f, 36.f, 40.f));
	Frame->SetContent(Board);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass());
	Board->SetContent(Column);
	// Short pages (the title page) sit in the middle of the leaf instead of leaving the lower half blank.
	Board->SetVerticalAlignment(VAlign_Center);
	Board->SetHorizontalAlignment(HAlign_Fill);

	TitleText = MakeText(LOCTEXT("Title", "FRONTIERS: 1650"), 62, RubricColor, false, 90);
	Column->AddChildToVerticalBox(TitleText)->SetPadding(FMargin(0.f, 0.f, 0.f, 2.f));
	AddRule(Column, 6.f, 8.f);
	SubtitleText = MakeText(FText::GetEmpty(), 30, FadedInkColor, true);
	Column->AddChildToVerticalBox(SubtitleText)->SetPadding(FMargin(0.f, 0.f, 0.f, 22.f));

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

	MessageText = MakeText(FText::GetEmpty(), 36, InkColor, true);
	Column->AddChildToVerticalBox(MessageText)->SetPadding(FMargin(30.f, 30.f));
	AddRule(Column, 22.f, 0.f);

	bTreeBuilt = true;
	ShowPage(CurrentPage);
}

void UFrontiersMenuWidget::ShowPage(EFrontiersMenuPage Page)
{
	const bool bChanged = Page != CurrentPage;
	CurrentPage = Page;
	if (!TitleText) return; // tree not built yet; applied in BuildTree
	if (bChanged && bTreeBuilt && Page != EFrontiersMenuPage::Message)
	{
		PlayUISound(PageSound, 0.6f); // a leaf turned
	}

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
		SubtitleText->SetText(LOCTEXT("StartSub", "Roanoke Island, in the year 1650"));
		break;
	case EFrontiersMenuPage::Pause:
		TitleText->SetText(LOCTEXT("Paused", "Paused"));
		SubtitleText->SetText(LOCTEXT("PauseSub", "The fire will keep"));
		break;
	case EFrontiersMenuPage::Settings:
		TitleText->SetText(LOCTEXT("SettingsTitle", "Of Comfort & Controls"));
		SubtitleText->SetText(LOCTEXT("SettingsSub", "Comfort and controls"));
		RefreshSettingsLabels();
		break;
	case EFrontiersMenuPage::Graphics:
		TitleText->SetText(LOCTEXT("GraphicsTitle", "Of the Picture"));
		SubtitleText->SetText(LOCTEXT("GraphicsSub", "Point at a line and pull the trigger to change it"));
		RefreshSettingsLabels();
		break;
	case EFrontiersMenuPage::World:
		TitleText->SetText(LOCTEXT("WorldTitle", "Of the World & Sound"));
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
	SetButtonLabel(FrontiersMenuCommands::RunMode, P->bSprintToggle ? LOCTEXT("RunToggle", "Run: stick click toggles") : LOCTEXT("RunHold", "Run: hold stick click"));
	SetButtonLabel(FrontiersMenuCommands::Handedness, P->bLeftHanded ? LOCTEXT("LeftHanded", "Hand: Left-handed") : LOCTEXT("RightHanded", "Hand: Right-handed"));
}

void UFrontiersMenuWidget::NotifyButtonClicked(FName Command)
{
	PlayUISound(ClickSound, 0.7f);
	OnCommand.ExecuteIfBound(Command);
}

void UFrontiersMenuWidget::NotifyButtonHovered(FName Command)
{
	if (TObjectPtr<UTextBlock>* T = ButtonLabels.Find(Command))
	{
		(*T)->SetColorAndOpacity(FSlateColor(RubricColor));
	}
	PlayUISound(HoverSound, 0.25f);
	OnHover.ExecuteIfBound();
}

void UFrontiersMenuWidget::NotifyButtonUnhovered(FName Command)
{
	if (TObjectPtr<UTextBlock>* T = ButtonLabels.Find(Command))
	{
		(*T)->SetColorAndOpacity(FSlateColor(InkColor));
	}
}

#undef LOCTEXT_NAMESPACE

void UFrontiersMenuWidget::MoveFocus(int32 Dir)
{
	UVerticalBox* Box = nullptr;
	switch (CurrentPage)
	{
	case EFrontiersMenuPage::Start: Box = StartBox; break;
	case EFrontiersMenuPage::Pause: Box = PauseBox; break;
	case EFrontiersMenuPage::Settings: Box = SettingsBox; break;
	case EFrontiersMenuPage::Graphics: Box = GraphicsBox; break;
	default: Box = WorldBox; break;
	}
	if (!Box) return;
	TArray<FName> Visible;
	for (UWidget* W : Box->GetAllChildren())
	{
		UButton* B = Cast<UButton>(W);
		if (B && B->IsVisible() && B->GetIsEnabled())
		{
			if (const FName* C = ButtonCommands.Find(B)) Visible.Add(*C);
		}
	}
	if (Visible.Num() == 0) return;
	int32 I = Visible.IndexOfByKey(FocusedCommand);
	I = I == INDEX_NONE ? (Dir > 0 ? 0 : Visible.Num() - 1) : (I + Dir + Visible.Num()) % Visible.Num();
	if (!FocusedCommand.IsNone()) NotifyButtonUnhovered(FocusedCommand);
	FocusedCommand = Visible[I];
	NotifyButtonHovered(FocusedCommand);
}

bool UFrontiersMenuWidget::ActivateFocused()
{
	if (FocusedCommand.IsNone()) return false;
	const FName C = FocusedCommand;
	NotifyButtonUnhovered(C);
	FocusedCommand = NAME_None;
	NotifyButtonClicked(C);
	return true;
}
