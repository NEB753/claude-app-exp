#include "Weapons/PowderStream.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

UPowderStreamComponent::UPowderStreamComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	SetUsingAbsoluteLocation(true);
	SetUsingAbsoluteRotation(true);
	SetUsingAbsoluteScale(true);
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	CastShadow = false;
	bReceivesDecals = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (Sphere.Succeeded()) SetStaticMesh(Sphere.Object);
}

void UPowderStreamComponent::BeginPlay()
{
	Super::BeginPlay();
	SetWorldTransform(FTransform::Identity);
	// Dark, matt grains: M_PowderGrain (setup_musket_fx.py); the engine shape material tinted black otherwise.
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Frontiers/FX/M_PowderGrain.M_PowderGrain")))
	{
		SetMaterial(0, M);
	}
	else if (UMaterialInterface* B = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(B, this);
		D->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.02f, 0.02f, 0.02f));
		SetMaterial(0, D);
	}
}

void UPowderStreamComponent::Emit(const FVector& World, const FVector& Direction, float DeltaTime)
{
	SpawnAccum += Rate * DeltaTime;
	const FVector Dir = Direction.GetSafeNormal();
	while (SpawnAccum >= 1.f && Grains.Num() < MaxGrains)
	{
		SpawnAccum -= 1.f;
		FGrain G;
		G.P = World + FMath::VRand() * 0.25f;
		// A loose stream: out of the spout at walking pace, a little scatter.
		G.V = Dir * FMath::FRandRange(18.f, 32.f) + FMath::VRand() * 4.f;
		G.Age = 0.f;
		G.StartZ = World.Z;
		G.Scale = GrainSize * FMath::FRandRange(0.6f, 1.3f) / 100.f;	// the engine sphere is 100 cm across
		Grains.Add(G);
	}
	SpawnAccum = FMath::Min(SpawnAccum, 1.f);
	SetComponentTickEnabled(true);
}

void UPowderStreamComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	const FVector Gravity(0.f, 0.f, -980.f);
	for (int32 i = Grains.Num() - 1; i >= 0; --i)
	{
		FGrain& G = Grains[i];
		G.Age += DeltaTime;
		G.V += Gravity * DeltaTime;
		G.P += G.V * DeltaTime;
		if (G.Age > Lifetime || G.P.Z < G.StartZ - LandDepth) Grains.RemoveAtSwap(i);
	}
	Rebuild();
	if (Grains.Num() == 0) SetComponentTickEnabled(false);
}

void UPowderStreamComponent::Rebuild()
{
	ClearInstances();
	if (Grains.Num() == 0) return;
	TArray<FTransform> T;
	T.Reserve(Grains.Num());
	for (const FGrain& G : Grains)
	{
		// stretched a little along their fall so the stream reads as a stream, not dots
		const FQuat Q = FRotationMatrix::MakeFromZ(G.V.GetSafeNormal()).ToQuat();
		T.Add(FTransform(Q, G.P, FVector(G.Scale, G.Scale, G.Scale * 2.2f)));
	}
	AddInstances(T, false, true);
}
