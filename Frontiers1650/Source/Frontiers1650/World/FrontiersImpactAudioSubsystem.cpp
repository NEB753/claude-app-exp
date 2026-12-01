#include "World/FrontiersImpactAudioSubsystem.h"
#include "Interaction/GrabbableComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
	void LoadSet(TArray<TObjectPtr<USoundBase>>& Out, const TCHAR* Material, int32 Count)
	{
		for (int32 i = 1; i <= Count; ++i)
		{
			const FString Path = FString::Printf(TEXT("/Game/Audio/Impact/SW_Impact_%s_%02d.SW_Impact_%s_%02d"), Material, i, Material, i);
			if (USoundBase* S = LoadObject<USoundBase>(nullptr, *Path)) Out.Add(S);
		}
	}

	bool AnyKey(const FString& Name, std::initializer_list<const TCHAR*> Keys)
	{
		for (const TCHAR* K : Keys) if (Name.Contains(K)) return true;
		return false;
	}
}

void UFrontiersImpactAudioSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	LoadSet(WoodSounds, TEXT("Wood"), 3);
	LoadSet(MetalSounds, TEXT("Metal"), 3);
	LoadSet(SoftSounds, TEXT("Soft"), 2);
	if (WoodSounds.Num() == 0) return;	// sounds not imported: stay silent rather than half-working

	for (TActorIterator<AActor> It(&InWorld); It; ++It) Register(*It);
	SpawnHandle = InWorld.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateUObject(this, &UFrontiersImpactAudioSubsystem::OnActorSpawned));
}

void UFrontiersImpactAudioSubsystem::Deinitialize()
{
	if (UWorld* W = GetWorld()) W->RemoveOnActorSpawnedHandler(SpawnHandle);
	Super::Deinitialize();
}

void UFrontiersImpactAudioSubsystem::OnActorSpawned(AActor* Actor)
{
	// Spawned items finish their own setup (mesh, physics) in BeginPlay; hook on the next tick.
	TWeakObjectPtr<AActor> Weak(Actor);
	if (UWorld* W = GetWorld())
	{
		W->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this, Weak]() { if (Weak.IsValid()) Register(Weak.Get()); }));
	}
}

EFrontiersImpactMaterial UFrontiersImpactAudioSubsystem::Classify(const AActor* Actor)
{
	FString Name = Actor->GetClass()->GetName() + TEXT(" ") + Actor->GetActorNameOrLabel();
	for (const FName& Tag : Actor->Tags) Name += TEXT(" ") + Tag.ToString();
	if (const UStaticMeshComponent* SM = Cast<UStaticMeshComponent>(Actor->GetRootComponent()))
	{
		if (SM->GetStaticMesh()) Name += TEXT(" ") + SM->GetStaticMesh()->GetName();
	}
	Name = Name.ToLower();
	if (AnyKey(Name, { TEXT("iron"), TEXT("cannonball"), TEXT("ball"), TEXT("kettle"), TEXT("pot"), TEXT("anvil"), TEXT("hatchet"),
		TEXT("axe"), TEXT("lantern"), TEXT("shot"), TEXT("steel"), TEXT("brass") }))
	{
		// a shot bag or bandolier is leather even though it holds iron
		if (!AnyKey(Name, { TEXT("bag"), TEXT("bandolier") })) return EFrontiersImpactMaterial::Metal;
	}
	if (AnyKey(Name, { TEXT("sack"), TEXT("bag"), TEXT("cloth"), TEXT("bedroll"), TEXT("rope"), TEXT("hide"), TEXT("fish"),
		TEXT("meat"), TEXT("leather"), TEXT("bandolier"), TEXT("berry"), TEXT("groundnut"), TEXT("food") }))
	{
		return EFrontiersImpactMaterial::Soft;
	}
	return EFrontiersImpactMaterial::Wood;
}

void UFrontiersImpactAudioSubsystem::Register(AActor* Actor)
{
	if (!Actor || !Actor->FindComponentByClass<UGrabbableComponent>()) return;
	UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Actor->GetRootComponent());
	if (!Body || Bodies.Contains(Body)) return;
	Body->SetNotifyRigidBodyCollision(true);
	Body->OnComponentHit.AddDynamic(this, &UFrontiersImpactAudioSubsystem::OnBodyHit);
	Bodies.Add(Body, Classify(Actor));
}

void UFrontiersImpactAudioSubsystem::OnBodyHit(UPrimitiveComponent* HitComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	if (!HitComp || !HitComp->IsSimulatingPhysics()) return;
	const EFrontiersImpactMaterial* Mat = Bodies.Find(HitComp);
	if (!Mat) return;

	const double Now = GetWorld()->GetTimeSeconds();
	double& Last = LastPlayed.FindOrAdd(HitComp, -10.0);
	if (Now - Last < 0.12) return;

	// Change in speed across the hit (cm/s): impulse / mass. Soft touches and resting contacts stay silent.
	const float Mass = FMath::Max(HitComp->GetMass(), 0.05f);
	const float DeltaV = NormalImpulse.Size() / Mass;
	if (DeltaV < 60.f) return;
	Last = Now;

	const TArray<TObjectPtr<USoundBase>>& Set = (*Mat == EFrontiersImpactMaterial::Metal) ? MetalSounds
		: (*Mat == EFrontiersImpactMaterial::Soft ? SoftSounds : WoodSounds);
	if (Set.Num() == 0) return;
	USoundBase* S = Set[FMath::RandRange(0, Set.Num() - 1)];
	const float Volume = FMath::Clamp((DeltaV - 60.f) / 450.f, 0.12f, 1.f);
	const float Pitch = FMath::Clamp(1.25f - 0.04f * Mass, 0.72f, 1.3f) * FMath::FRandRange(0.94f, 1.06f);	// light things ring higher
	UGameplayStatics::PlaySoundAtLocation(this, S, Hit.ImpactPoint, Volume, Pitch);
}
