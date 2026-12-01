#include "World/DrillBoard.h"
#include "Weapons/FrontiersFirearm.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "EngineUtils.h"
#include "TimerManager.h"

AFrontiersDrillBoard::AFrontiersDrillBoard()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	// The backing is scaled to board size on its own; the text hangs off the unscaled root so it isn't stretched.
	Backing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Backing"));
	Backing->SetupAttachment(Root);
	Backing->SetCollisionProfileName(TEXT("BlockAll"));
	Backing->SetCastShadow(true);

	// Text sits just in front of the board's +X face (the backing is 5 cm thick), centred, lines 10.5 cm apart.
	Title = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Title"));
	Title->SetupAttachment(Root);
	Title->SetRelativeLocation(FVector(3.5f, 0.f, 50.f));
	Title->SetHorizontalAlignment(EHTA_Center);
	Title->SetWorldSize(9.f);
	Title->SetText(NSLOCTEXT("Drill", "Title", "THE MUSKET DRILL"));
	Title->SetTextRenderColor(FColor(236, 214, 160));

	for (int32 i = 0; i < NumLines; ++i)
	{
		UTextRenderComponent* L = CreateDefaultSubobject<UTextRenderComponent>(*FString::Printf(TEXT("Line%d"), i));
		L->SetupAttachment(Root);
		L->SetRelativeLocation(FVector(3.5f, 0.f, 34.f - i * 10.5f));
		L->SetHorizontalAlignment(EHTA_Center);
		L->SetWorldSize(4.6f);
		Lines.Add(L);
	}
}

void AFrontiersDrillBoard::BeginPlay()
{
	Super::BeginPlay();
	Refresh();
	GetWorldTimerManager().SetTimer(RefreshTimer, this, &AFrontiersDrillBoard::Refresh, 0.25f, true);
}

AFrontiersFirearm* AFrontiersDrillBoard::FindMusket() const
{
	AFrontiersFirearm* Best = nullptr;
	float BestScore = TNumericLimits<float>::Max();
	const FVector Here = GetActorLocation();
	for (TActorIterator<AFrontiersFirearm> It(GetWorld()); It; ++It)
	{
		const float D = FVector::Dist(Here, It->GetActorLocation());
		if (D > WatchRadius) continue;
		const float Score = UGrabbableComponent::IsActorHeld(*It) ? D - 100000.f : D;	// a musket in hand wins
		if (Score < BestScore) { BestScore = Score; Best = *It; }
	}
	return Best;
}

void AFrontiersDrillBoard::Refresh()
{
	const AFrontiersFirearm* Gun = FindMusket();
	const bool bFlint = Gun && Gun->Lock == EFirearmLock::Flintlock;
	const int32 Strokes = Gun ? FMath::Max(1, Gun->Tuning.RamStrokesRequired) : 2;

	TArray<FText> Steps;
	Steps.Add(NSLOCTEXT("Drill", "S1", "1. Hold the musket muzzle up. Pull a charge from your bandolier and pour it in."));
	Steps.Add(NSLOCTEXT("Drill", "S2", "2. Take a ball from the shot bag and drop it down the muzzle."));
	Steps.Add(FText::Format(NSLOCTEXT("Drill", "S3", "3. Draw the scouring stick and ram the ball home ({0} strokes)."), FText::AsNumber(Strokes)));
	if (bFlint)
	{
		Steps.Add(NSLOCTEXT("Drill", "S4F", "4. Press A or X to cock, again to open the frizzen. Prime the pan from the flask."));
		Steps.Add(NSLOCTEXT("Drill", "S5F", "5. Press A or X to close the frizzen over the primed pan."));
	}
	else
	{
		Steps.Add(NSLOCTEXT("Drill", "S4M", "4. Press A or X to open the pan. Prime it from the flask."));
		Steps.Add(NSLOCTEXT("Drill", "S5M", "5. Light the match: touch the cord in the serpentine to a fire."));
	}
	Steps.Add(NSLOCTEXT("Drill", "S6", "6. Hold by the wrist, aim at a target, and pull the trigger."));

	// The first step this musket still needs. -1: no musket in reach.
	int32 Next = -1;
	FText Status = NSLOCTEXT("Drill", "NoGun", "Pick up a musket from the rack to begin.");
	if (Gun)
	{
		const FFirearmState& S = Gun->State;
		if (!S.bPowder) Next = 0;
		else if (!S.bBall) Next = 1;
		else if (S.RamStrokes < Strokes) Next = 2;
		else if (!S.bPanPrimed) Next = 3;
		else if (bFlint ? (!S.bCocked || S.bPanCoverOpen) : !S.bMatchLit) Next = 4;
		else Next = 5;
		Status = S.bWet ? NSLOCTEXT("Drill", "Wet", "Your powder is wet: it will not fire until it dries.")
			: (bFlint ? NSLOCTEXT("Drill", "Flint", "Flintlock") : NSLOCTEXT("Drill", "Match", "Matchlock: keep the lit match clear of the pan until you fire."));
	}

	for (int32 i = 0; i < NumLines; ++i)
	{
		UTextRenderComponent* L = Lines[i];
		if (i < Steps.Num())
		{
			L->SetText(Steps[i]);
			const FLinearColor& C = (Next < 0) ? TodoColor : (i < Next ? DoneColor : (i == Next ? NextColor : TodoColor));
			L->SetTextRenderColor(C.ToFColor(true));
		}
		else
		{
			L->SetText(Status);
			L->SetTextRenderColor((Gun && Gun->State.bWet) ? FColor(230, 120, 90) : FColor(200, 190, 170));
		}
	}
}
