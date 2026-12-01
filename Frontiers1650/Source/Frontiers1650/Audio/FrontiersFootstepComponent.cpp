#include "Audio/FrontiersFootstepComponent.h"
#include "Audio/FrontiersSurfaceSubsystem.h"

#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"

UFrontiersFootstepComponent::UFrontiersFootstepComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = 1.f / 30.f;
}

void UFrontiersFootstepComponent::BeginPlay()
{
	Super::BeginPlay();
	LastPos = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
}

void UFrontiersFootstepComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	AActor* Owner = GetOwner();
	if (!Owner || DeltaTime <= 0.f)
	{
		return;
	}
	const FVector Pos = Owner->GetActorLocation();
	FVector Delta = Pos - LastPos;
	LastPos = Pos;
	Delta.Z = 0.f;
	float Moved = Delta.Size();
	// Teleports, respawns and snap moves are not walking.
	if (Moved > 80.f)
	{
		Travelled = 0.f;
		return;
	}
	const ACharacter* Char = Cast<ACharacter>(Owner);
	const UCharacterMovementComponent* Move = Char ? Char->GetCharacterMovement() : nullptr;
	if (!bEnabled || (Move && !Move->IsMovingOnGround()))
	{
		Travelled = 0.f;
		return;
	}
	SmoothedSpeed = FMath::FInterpTo(SmoothedSpeed, Moved / DeltaTime, DeltaTime, 6.f);
	if (SmoothedSpeed < 15.f)
	{
		// Standing still: the next step comes half a stride after moving off, not a full one.
		Travelled = FMath::Min(Travelled, WalkStride * 0.5f);
		return;
	}
	Travelled += Moved;
	const float Run01 = FMath::Clamp((SmoothedSpeed - 150.f) / FMath::Max(RunSpeed - 150.f, 1.f), 0.f, 1.f);
	const float Stride = FMath::Lerp(WalkStride, RunStride, Run01);
	if (Travelled >= Stride)
	{
		Travelled -= Stride;
		Step(SmoothedSpeed);
	}
}

EFrontiersSurface UFrontiersFootstepComponent::TraceSurface(const FVector& From, FVector& OutGround) const
{
	OutGround = From;
	UWorld* World = GetWorld();
	if (!World)
	{
		return EFrontiersSurface::Dirt;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersFootstep), /*bTraceComplex*/ false, GetOwner());
	Q.bReturnPhysicalMaterial = true;
	FHitResult Hit;
	UFrontiersSurfaceSubsystem* Map = UFrontiersSurfaceSubsystem::Get(this);
	EFrontiersSurface S = EFrontiersSurface::Dirt;
	if (!World->LineTraceSingleByChannel(Hit, From + FVector(0, 0, 30.f), From - FVector(0, 0, 60.f), ECC_Visibility, Q))
	{
		if (Map) Map->SampleMap(From, S);
		return S;
	}
	OutGround = Hit.ImpactPoint;
	const AActor* HitActor = Hit.GetActor();
	const UPrimitiveComponent* Comp = Hit.GetComponent();
	const bool bTerrain = HitActor && Comp && !Comp->IsA<UInstancedStaticMeshComponent>() &&
		(HitActor->ActorHasTag(TEXT("F1650.Island")) || HitActor->ActorHasTag(TEXT("F1650.Creek")));
	if (const UPhysicalMaterial* PM = Hit.PhysMaterial.Get())
	{
		if (UFrontiersSurfaceSubsystem::FromPhysicalSurface(static_cast<uint8>(PM->SurfaceType.GetValue()), S))
		{
			return S;
		}
	}
	if (bTerrain && Map && Map->SampleMap(Hit.ImpactPoint, S))
	{
		return S;
	}
	return bTerrain ? EFrontiersSurface::Dirt : NonTerrainSurface;
}

void UFrontiersFootstepComponent::Step(float Speed)
{
	AActor* Owner = GetOwner();
	FVector Foot = Owner->GetActorLocation();
	float HalfHeight = 0.f;
	if (const ACharacter* Char = Cast<ACharacter>(Owner))
	{
		HalfHeight = Char->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}
	Foot.Z -= HalfHeight;
	// Alternate feet ~12 cm either side of the line of travel.
	FVector Side = FVector::CrossProduct(Owner->GetVelocity().GetSafeNormal2D(), FVector::UpVector);
	if (Side.IsNearlyZero()) Side = Owner->GetActorRightVector();
	bLeftFoot = !bLeftFoot;
	Foot += Side * (bLeftFoot ? -12.f : 12.f);

	FVector Ground;
	const EFrontiersSurface S = TraceSurface(Foot, Ground);
	LastSurface = S;
	const bool bRunning = Speed >= RunSpeed;
	const FFrontiersFootstepSounds* Set = Sounds.Find(S);
	if (!Set || (Set->Walk.Num() == 0 && Set->Run.Num() == 0))
	{
		Set = Sounds.Find(EFrontiersSurface::Dirt);
	}
	if (Set)
	{
		const TArray<TObjectPtr<USoundBase>>& List = (bRunning && Set->Run.Num() > 0) ? Set->Run : Set->Walk;
		if (List.Num() > 0)
		{
			int32 Idx = FMath::RandRange(0, List.Num() - 1);
			if (List.Num() > 1 && Idx == LastIndex) Idx = (Idx + 1) % List.Num();
			LastIndex = Idx;
			if (USoundBase* Snd = List[Idx])
			{
				const float Vol = Set->Volume * (bRunning ? RunVolume : FMath::Lerp(WalkVolume * 0.7f, WalkVolume, FMath::Clamp(Speed / 200.f, 0.f, 1.f)));
				const float Pitch = 1.f + FMath::FRandRange(-PitchJitter, PitchJitter);
				UGameplayStatics::PlaySoundAtLocation(this, Snd, Ground, FRotator::ZeroRotator, Vol, Pitch, 0.f, Attenuation);
			}
		}
	}
	OnFootstep(S, Ground, bRunning);
}
