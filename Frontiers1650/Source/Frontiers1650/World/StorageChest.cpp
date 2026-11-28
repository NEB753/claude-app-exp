#include "World/StorageChest.h"
#include "Inventory/InventoryComponent.h"
#include "Inventory/InventorySlotZone.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

AStorageChest::AStorageChest()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Box = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Box"));
	Box->SetupAttachment(GetRootComponent());
	if (Cube.Succeeded()) Box->SetStaticMesh(Cube.Object);
	Box->SetRelativeLocation(FVector(0.f, 0.f, 25.f));
	Box->SetRelativeScale3D(FVector(1.f, 0.5f, 0.5f));
	Box->SetCollisionProfileName(TEXT("BlockAll"));

	Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));
	Inventory->MaxWeightKg = 120.f;
	Inventory->MaxStacks = 24;

	Opening = CreateDefaultSubobject<UInventorySlotZone>(TEXT("Opening"));
	Opening->SetupAttachment(GetRootComponent());
	Opening->SetRelativeLocation(FVector(0.f, 0.f, 60.f));
	Opening->SetSphereRadius(35.f);
}
