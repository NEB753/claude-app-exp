#include "World/ShootingTarget.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

AShootingTarget::AShootingTarget()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));

	Post = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Post"));
	Post->SetupAttachment(GetRootComponent());
	if (Cyl.Succeeded()) Post->SetStaticMesh(Cyl.Object);
	Post->SetRelativeLocation(FVector(0.f, 0.f, 80.f));
	Post->SetRelativeScale3D(FVector(0.1f, 0.1f, 1.6f));

	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(GetRootComponent());
	Hinge->SetRelativeLocation(FVector(0.f, 0.f, 175.f));
	Hinge->SetMobility(EComponentMobility::Movable);

	// 60 x 60 cm board hanging from the top bar.
	Board = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Board"));
	Board->SetupAttachment(Hinge);
	if (Cube.Succeeded()) Board->SetStaticMesh(Cube.Object);
	Board->SetRelativeLocation(FVector(-8.f, 0.f, -35.f));
	Board->SetRelativeScale3D(FVector(0.04f, 0.6f, 0.6f));
	Board->SetMobility(EComponentMobility::Movable);
	Board->SetCollisionProfileName(TEXT("BlockAll"));

	Scoreboard = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Scoreboard"));
	Scoreboard->SetupAttachment(GetRootComponent());
	Scoreboard->SetRelativeLocation(FVector(-10.f, 0.f, 200.f));
	Scoreboard->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
	Scoreboard->SetWorldSize(14.f);
	Scoreboard->SetHorizontalAlignment(EHTA_Center);
	Scoreboard->SetTextRenderColor(FColor(240, 230, 200));
}

void AShootingTarget::BeginPlay()
{
	Super::BeginPlay();
	UpdateText();
}

float AShootingTarget::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	++Hits;
	if (EventInstigator && EventInstigator->GetPawn())
	{
		LastRangeMeters = FVector::Dist(EventInstigator->GetPawn()->GetActorLocation(), GetActorLocation()) / 100.f;
	}
	else if (DamageCauser)
	{
		LastRangeMeters = FVector::Dist(DamageCauser->GetActorLocation(), GetActorLocation()) / 100.f;
	}
	// Swing back away from the shooter (local -X faces the firing line).
	Hinge->SetRelativeRotation(FRotator(-55.f, 0.f, 0.f));
	GetWorldTimerManager().SetTimer(ResetTimer, this, &AShootingTarget::ResetBoard, 1.5f, false);
	UpdateText();
	return DamageAmount;
}

void AShootingTarget::ResetBoard()
{
	Hinge->SetRelativeRotation(FRotator::ZeroRotator);
}

void AShootingTarget::UpdateText()
{
	Scoreboard->SetText(FText::FromString(Hits > 0 ? FString::Printf(TEXT("Hits %d   last %.0f m"), Hits, LastRangeMeters) : FString(TEXT("Hits 0"))));
}
