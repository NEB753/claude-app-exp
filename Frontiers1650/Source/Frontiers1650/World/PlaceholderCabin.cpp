#include "World/PlaceholderCabin.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float CabinLength = 600.f;		// length (X)
	constexpr float CabinDepth = 450.f;		// depth (Y)
	constexpr float CabinWallH = 240.f;		// wall height
	constexpr float CabinWallT = 15.f;		// wall thickness
	constexpr float DoorW = 90.f;
	constexpr float DoorH = 190.f;
	constexpr float Pitch = 50.f;	// roof pitch, degrees
	constexpr float Overhang = 30.f;
}

APlaceholderCabin::APlaceholderCabin()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	CubeMesh = Cube.Succeeded() ? Cube.Object : nullptr;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	SetRootComponent(Root);

	// Sill / threshold timber (earth floor inside).
	AddBox(TEXT("Sill"), FVector(0.f, -CabinDepth * 0.5f, 5.f), FVector(CabinLength, CabinWallT + 4.f, 10.f));

	// Front wall (-Y) with a door gap in the middle.
	const float SideW = (CabinLength - DoorW) * 0.5f;
	AddBox(TEXT("FrontLeft"), FVector(-CabinLength * 0.5f + SideW * 0.5f, -CabinDepth * 0.5f, CabinWallH * 0.5f), FVector(SideW, CabinWallT, CabinWallH));
	AddBox(TEXT("FrontRight"), FVector(CabinLength * 0.5f - SideW * 0.5f, -CabinDepth * 0.5f, CabinWallH * 0.5f), FVector(SideW, CabinWallT, CabinWallH));
	AddBox(TEXT("Lintel"), FVector(0.f, -CabinDepth * 0.5f, DoorH + (CabinWallH - DoorH) * 0.5f), FVector(DoorW, CabinWallT, CabinWallH - DoorH));

	AddBox(TEXT("BackWall"), FVector(0.f, CabinDepth * 0.5f, CabinWallH * 0.5f), FVector(CabinLength, CabinWallT, CabinWallH));
	AddBox(TEXT("EndWallWest"), FVector(-CabinLength * 0.5f, 0.f, CabinWallH * 0.5f), FVector(CabinWallT, CabinDepth, CabinWallH));
	AddBox(TEXT("EndWallEast"), FVector(CabinLength * 0.5f, 0.f, CabinWallH * 0.5f), FVector(CabinWallT, CabinDepth, CabinWallH));

	// Roof: two slabs meeting at the ridge. Positive roll tips local +Y downward.
	const float Run = CabinDepth * 0.5f + Overhang;
	const float Rise = Run * FMath::Tan(FMath::DegreesToRadians(Pitch));
	const float SlopeLen = Run / FMath::Cos(FMath::DegreesToRadians(Pitch));
	const float RoofT = 25.f; // thatch is thick
	const float RidgeZ = CabinWallH + Rise - Overhang * FMath::Tan(FMath::DegreesToRadians(Pitch));
	AddBox(TEXT("RoofBack"), FVector(0.f, Run * 0.5f, RidgeZ - Rise * 0.5f), FVector(CabinLength + 2.f * Overhang, SlopeLen, RoofT), FRotator(0.f, 0.f, Pitch));
	AddBox(TEXT("RoofFront"), FVector(0.f, -Run * 0.5f, RidgeZ - Rise * 0.5f), FVector(CabinLength + 2.f * Overhang, SlopeLen, RoofT), FRotator(0.f, 0.f, -Pitch));

	// Gable infill (approximated with a stepped pair of boards per end).
	const float GableH = RidgeZ - CabinWallH;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const float X = (Side == 0 ? -1.f : 1.f) * CabinLength * 0.5f;
		AddBox(Side == 0 ? TEXT("GableWestLow") : TEXT("GableEastLow"), FVector(X, 0.f, CabinWallH + GableH * 0.25f), FVector(CabinWallT, CabinDepth * 0.7f, GableH * 0.5f));
		AddBox(Side == 0 ? TEXT("GableWestHigh") : TEXT("GableEastHigh"), FVector(X, 0.f, CabinWallH + GableH * 0.7f), FVector(CabinWallT, CabinDepth * 0.3f, GableH * 0.4f));
	}

	// End chimney outside the east wall (timber-and-clay or stone; see references).
	AddBox(TEXT("Chimney"), FVector(CabinLength * 0.5f + 55.f, 60.f, (RidgeZ + 60.f) * 0.5f), FVector(100.f, 120.f, RidgeZ + 60.f));

	DoorHinge = CreateDefaultSubobject<USceneComponent>(TEXT("DoorHinge"));
	DoorHinge->SetupAttachment(Root);
	DoorHinge->SetMobility(EComponentMobility::Static);
	// Hinged on the left jamb, door leaf extends along +X, opening inward (+Y).
	DoorHinge->SetRelativeLocation(FVector(-DoorW * 0.5f, -CabinDepth * 0.5f, 0.f));
}

UStaticMeshComponent* APlaceholderCabin::AddBox(const TCHAR* Name, const FVector& Centre, const FVector& Size, const FRotator& Rot)
{
	UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(GetRootComponent());
	C->SetMobility(EComponentMobility::Static);
	if (CubeMesh) C->SetStaticMesh(CubeMesh);
	C->SetRelativeLocation(Centre);
	C->SetRelativeRotation(Rot);
	C->SetRelativeScale3D(Size / 100.f); // engine cube is 100 cm
	C->SetCollisionProfileName(TEXT("BlockAll"));
	return C;
}

FTransform APlaceholderCabin::GetDoorHingeTransform() const
{
	return DoorHinge->GetComponentTransform();
}
