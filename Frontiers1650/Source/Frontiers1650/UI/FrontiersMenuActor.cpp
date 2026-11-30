#include "UI/FrontiersMenuActor.h"

#include "Components/StaticMeshComponent.h"
#include "Components/WidgetComponent.h"
#include "Components/WidgetInteractionComponent.h"

AFrontiersMenuActor::AFrontiersMenuActor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	SetTickableWhenPaused(true);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Widget = CreateDefaultSubobject<UWidgetComponent>(TEXT("Widget"));
	Widget->SetupAttachment(Root);
	Widget->SetWidgetSpace(EWidgetSpace::World);
	Widget->SetWidgetClass(UFrontiersMenuWidget::StaticClass());
	Widget->SetDrawSize(UFrontiersMenuWidget::GetDesiredDrawSize());
	Widget->SetPivot(FVector2D(0.5f, 0.5f));
	Widget->SetBlendMode(EWidgetBlendMode::Transparent);
	Widget->SetTwoSided(false);
	Widget->SetCastShadow(false);
	Widget->SetTickWhenOffscreen(false);
	Widget->PrimaryComponentTick.bTickEvenWhenPaused = true;
	// The pointer traces ECC_Visibility; only the board needs to block it.
	Widget->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Widget->SetCollisionResponseToAllChannels(ECR_Ignore);
	Widget->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Widget->SetGenerateOverlapEvents(false);
}

void AFrontiersMenuActor::BeginPlay()
{
	Super::BeginPlay();
	const float Scale = WorldWidth / UFrontiersMenuWidget::GetDesiredDrawSize().X;
	Widget->SetRelativeScale3D(FVector(Scale));
	if (!Widget->GetUserWidgetObject())
	{
		Widget->InitWidget();
	}
}

UFrontiersMenuWidget* AFrontiersMenuActor::GetMenu() const
{
	return Cast<UFrontiersMenuWidget>(Widget->GetUserWidgetObject());
}

void AFrontiersMenuActor::SetMenuVisible(bool bVisible)
{
	bMenuVisible = bVisible;
	Widget->SetVisibility(bVisible);
	Widget->SetComponentTickEnabled(bVisible);
	Widget->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	SetActorTickEnabled(bVisible);
	if (!bVisible)
	{
		Pointer.Reset();
		Beam.Reset();
	}
}

void AFrontiersMenuActor::PlaceInFrontOf(const FVector& HeadLocation, float HeadYaw)
{
	const FRotator Facing(0.f, HeadYaw, 0.f);
	const FVector Location = HeadLocation + Facing.Vector() * Distance - FVector(0.f, 0.f, 12.f);
	// The widget plane faces +X, so turn it round to face the head. Tilt it back slightly for a comfortable read.
	SetActorLocationAndRotation(Location, FRotator(8.f, HeadYaw + 180.f, 0.f));
}

void AFrontiersMenuActor::SetPointer(UWidgetInteractionComponent* InPointer, UStaticMeshComponent* InBeam)
{
	Pointer = InPointer;
	Beam = InBeam;
}

void AFrontiersMenuActor::FollowHeadUntilTracked(USceneComponent* Head, USceneComponent* Origin)
{
	FollowHead = Head;
	FollowOrigin = Origin;
	FollowFrames = 900;   // ~10 s at 90 Hz
}

void AFrontiersMenuActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (FollowFrames > 0 && FollowHead.IsValid() && FollowOrigin.IsValid())
	{
		--FollowFrames;
		const FVector H = FollowHead->GetComponentLocation();
		PlaceInFrontOf(H, FollowHead->GetComponentRotation().Yaw);
		if (H.Z - FollowOrigin->GetComponentLocation().Z > 100.f)
		{
			FollowFrames = 0;
		}
	}

	UWidgetInteractionComponent* P = Pointer.Get();
	if (P && P->InteractionSource == EWidgetInteractionSource::Custom)
	{
		// Trace the board alone and give the pointer that hit (see AFrontiersVRCharacter::AttachMenuPointer).
		const FVector Start = P->GetComponentLocation();
		const FVector End = Start + P->GetForwardVector() * P->InteractionDistance;
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersMenuPointer), false);
		if (Widget->IsVisible() && Widget->LineTraceComponent(H, Start, End, Q))
		{
			H.bBlockingHit = true;
			H.Component = TWeakObjectPtr<UPrimitiveComponent>(Widget.Get());
			H.Distance = FVector::Dist(Start, H.ImpactPoint);
		}
		else
		{
			H = FHitResult();
		}
		P->SetCustomHitResult(H);
	}
	UStaticMeshComponent* B = Beam.Get();
	if (!P || !B) return;

	// Beam runs from the controller to the board (or a short stub when pointing away). The cylinder is 100 cm along Z.
	const FHitResult& Hit = P->GetLastHitResult();
	const float Length = (Hit.bBlockingHit && Hit.GetComponent() == Widget) ? FMath::Max(Hit.Distance, 5.f) : 40.f;
	B->SetRelativeLocation(FVector(Length * 0.5f, 0.f, 0.f));
	B->SetRelativeScale3D(FVector(0.004f, 0.004f, Length / 100.f));
}
