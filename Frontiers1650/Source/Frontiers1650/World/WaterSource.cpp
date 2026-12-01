#include "World/WaterSource.h"
#include "Core/FrontiersTypes.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

AWaterSource::AWaterSource()
{
	PrimaryActorTick.bCanEverTick = false;
	Tags.Add(FrontiersTags::Water);

	Volume = CreateDefaultSubobject<UBoxComponent>(TEXT("Volume"));
	SetRootComponent(Volume);
	Volume->SetBoxExtent(FVector(300.f, 120.f, 40.f));
	Volume->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	Volume->SetGenerateOverlapEvents(true);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	Surface = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Surface"));
	Surface->SetupAttachment(Volume);
	if (Plane.Succeeded()) Surface->SetStaticMesh(Plane.Object);
	Surface->SetRelativeLocation(FVector(0.f, 0.f, 30.f));
	Surface->SetRelativeScale3D(FVector(6.f, 2.4f, 1.f));
	Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Surface->CastShadow = false;
}
