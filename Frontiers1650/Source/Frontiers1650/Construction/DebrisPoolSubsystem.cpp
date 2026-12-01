#include "Construction/DebrisPoolSubsystem.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"

ADebrisChunk::ADebrisChunk()
{
	PrimaryActorTick.bCanEverTick = false;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore); // debris never shoves the player
	Mesh->SetSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->CastShadow = false;
	SetActorHiddenInGame(true);
}

void ADebrisChunk::Activate(UStaticMesh* InMesh, const FTransform& Xf, const FVector& Impulse, float Lifetime)
{
	GetWorldTimerManager().ClearTimer(LifeTimer);
	Mesh->SetSimulatePhysics(false);
	if (InMesh) Mesh->SetStaticMesh(InMesh);
	SetActorTransform(Xf, false, nullptr, ETeleportType::ResetPhysics);
	SetActorHiddenInGame(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Mesh->SetSimulatePhysics(true);
	Mesh->AddImpulse(Impulse, NAME_None, true);
	bLive = true;
	ActivatedTime = GetWorld()->GetTimeSeconds();
	GetWorldTimerManager().SetTimer(LifeTimer, this, &ADebrisChunk::Deactivate, Lifetime, false);
}

void ADebrisChunk::Deactivate()
{
	GetWorldTimerManager().ClearTimer(LifeTimer);
	Mesh->SetSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorHiddenInGame(true);
	bLive = false;
}

bool UDebrisPoolSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

ADebrisChunk* UDebrisPoolSubsystem::Acquire()
{
	ADebrisChunk* Oldest = nullptr;
	for (ADebrisChunk* C : Pool)
	{
		if (!IsValid(C)) continue;
		if (!C->IsLive()) return C;
		if (!Oldest || C->GetActivatedTime() < Oldest->GetActivatedTime()) Oldest = C;
	}
	if (Pool.Num() < PoolSize)
	{
		FActorSpawnParameters P;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		P.ObjectFlags |= RF_Transient;
		ADebrisChunk* New = GetWorld()->SpawnActor<ADebrisChunk>(ADebrisChunk::StaticClass(), FTransform::Identity, P);
		Pool.Add(New);
		return New;
	}
	return Oldest;
}

void UDebrisPoolSubsystem::SpawnDebris(UStaticMesh* Mesh, const FTransform& Transform, const FVector& Impulse, float Lifetime)
{
	if (ADebrisChunk* C = Acquire())
	{
		C->Activate(Mesh, Transform, Impulse, Lifetime);
	}
}
