#include "Audio/FrontiersAmbience.h"
#include "UI/FrontiersSettings.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
	constexpr float UpdateInterval = 0.25f;
	constexpr float OpenAirLowPassHz = 20000.f;
}

AFrontiersAmbience::AFrontiersAmbience()
{
	PrimaryActorTick.bCanEverTick = false;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

void AFrontiersAmbience::BeginPlay()
{
	Super::BeginPlay();

	if (const UFrontiersSettingsSubsystem* S = UFrontiersSettingsSubsystem::Get(this))
	{
		UserVolume = S->GetAmbienceVolume();
	}

	OneShotAttenuation = NewObject<USoundAttenuation>(this);
	OneShotAttenuation->Attenuation.bAttenuate = true;
	OneShotAttenuation->Attenuation.bSpatialize = true;
	OneShotAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	OneShotAttenuation->Attenuation.AttenuationShapeExtents = FVector(500.f, 0.f, 0.f);
	OneShotAttenuation->Attenuation.FalloffDistance = 6000.f;

	ShoreAttenuation = NewObject<USoundAttenuation>(this);
	ShoreAttenuation->Attenuation.bAttenuate = true;
	ShoreAttenuation->Attenuation.bSpatialize = true;
	ShoreAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	ShoreAttenuation->Attenuation.AttenuationShapeExtents = FVector(2500.f, 0.f, 0.f);
	ShoreAttenuation->Attenuation.FalloffDistance = ShoreFar;

	for (const FFrontiersAmbienceLayer& L : SoundLayers)
	{
		UAudioComponent* AC = NewObject<UAudioComponent>(this);
		AC->SetupAttachment(GetRootComponent());
		AC->bAutoActivate = false;
		AC->bAutoDestroy = false;
		AC->bAllowSpatialization = L.bAtNearestShore;
		if (L.bAtNearestShore)
		{
			AC->bOverrideAttenuation = false;
			AC->AttenuationSettings = ShoreAttenuation;
			AC->SetUsingAbsoluteLocation(true);
		}
		AC->SetSound(L.Sound);
		AC->SetLowPassFilterEnabled(true);
		AC->SetLowPassFilterFrequency(OpenAirLowPassHz);
		AC->RegisterComponent();
		LayerComponents.Add(AC);
	}

	const float Now = GetWorld()->GetTimeSeconds();
	for (FFrontiersAmbienceOneShot& Shot : OneShots)
	{
		Shot.NextTime = Now + FMath::FRandRange(Shot.MinInterval * 0.3f, Shot.MaxInterval);
	}

	Update();
	for (int32 i = 0; i < LayerComponents.Num(); ++i)
	{
		if (SoundLayers[i].Sound)
		{
			const float Target = SoundLayers[i].Volume * ZoneWeight(SoundLayers[i].Zone) * UserVolume;
			LayerComponents[i]->FadeIn(3.f, FMath::Max(Target, 0.001f));
		}
	}
	GetWorldTimerManager().SetTimer(UpdateTimer, this, &AFrontiersAmbience::Update, UpdateInterval, true);
}

void AFrontiersAmbience::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GetWorldTimerManager().ClearTimer(UpdateTimer);
	Super::EndPlay(EndPlayReason);
}

void AFrontiersAmbience::SetUserVolume(float InVolume)
{
	UserVolume = FMath::Clamp(InVolume, 0.f, 1.f);
	Update();
}

bool AFrontiersAmbience::GetListener(FVector& OutLocation, AActor*& OutPawn) const
{
	OutPawn = UGameplayStatics::GetPlayerPawn(this, 0);
	if (const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		OutLocation = Cam->GetCameraLocation();
		return true;
	}
	if (OutPawn)
	{
		OutLocation = OutPawn->GetActorLocation();
		return true;
	}
	return false;
}

float AFrontiersAmbience::ZoneWeight(EFrontiersAmbienceZone Zone) const
{
	switch (Zone)
	{
	case EFrontiersAmbienceZone::Shore: return ShoreWeight;
	case EFrontiersAmbienceZone::Inland: return 1.f - 0.8f * ShoreWeight;
	default: return 1.f;
	}
}

bool AFrontiersAmbience::TestIndoors(const FVector& Head, AActor* Ignore) const
{
	UWorld* World = GetWorld();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersAmbienceIndoors), false, Ignore);
	FHitResult Hit;
	if (!World->LineTraceSingleByChannel(Hit, Head, Head + FVector(0.f, 0.f, 800.f), ECC_Visibility, Params))
	{
		return false;   // open sky
	}
	// A roof alone could be a porch or a wharf shed: also need walls on at least three sides.
	const FVector Chest = Head - FVector(0.f, 0.f, 60.f);
	int32 Walls = 0;
	for (const FVector& Dir : { FVector::ForwardVector, FVector::BackwardVector, FVector::RightVector, FVector::LeftVector })
	{
		if (World->LineTraceSingleByChannel(Hit, Chest, Chest + Dir * 600.f, ECC_Visibility, Params))
		{
			++Walls;
		}
	}
	return Walls >= 3;
}

void AFrontiersAmbience::Update()
{
	FVector Listener;
	AActor* Pawn = nullptr;
	if (!GetListener(Listener, Pawn))
	{
		return;
	}

	// Shore proximity (a few thousand points at 4 Hz is cheap; no acceleration needed).
	if (ShorePoints.Num() > 0)
	{
		const FVector2D P(Listener.X, Listener.Y);
		float Best = TNumericLimits<float>::Max();
		FVector2D BestP = ShorePoints[0];
		for (const FVector2D& S : ShorePoints)
		{
			const float D = FVector2D::DistSquared(P, S);
			if (D < Best)
			{
				Best = D;
				BestP = S;
			}
		}
		const float Dist = FMath::Sqrt(Best);
		ShoreWeight = 1.f - FMath::SmoothStep(ShoreNear, ShoreFar, Dist);
		NearestShore = FVector(BestP.X, BestP.Y, SeaLevel);
	}
	else
	{
		ShoreWeight = 0.f;
	}

	bIndoors = TestIndoors(Listener, Pawn);
	IndoorBlend = FMath::FInterpConstantTo(IndoorBlend, bIndoors ? 1.f : 0.f, UpdateInterval, 2.5f);
	const float IndoorScale = FMath::Lerp(1.f, IndoorVolume, IndoorBlend);
	const float LowPass = FMath::Lerp(OpenAirLowPassHz, IndoorLowPassHz, FMath::Square(IndoorBlend));

	for (int32 i = 0; i < LayerComponents.Num(); ++i)
	{
		UAudioComponent* AC = LayerComponents[i];
		const FFrontiersAmbienceLayer& L = SoundLayers[i];
		if (!AC || !L.Sound) continue;
		const float Target = L.Volume * ZoneWeight(L.Zone) * UserVolume * IndoorScale;
		if (L.bAtNearestShore && ShorePoints.Num() > 0)
		{
			AC->SetWorldLocation(NearestShore);
		}
		AC->SetLowPassFilterFrequency(LowPass);
		if (Target <= 0.002f)
		{
			if (AC->IsPlaying()) AC->FadeOut(1.f, 0.f);
		}
		else if (!AC->IsPlaying())
		{
			AC->FadeIn(1.5f, Target);
		}
		else
		{
			AC->AdjustVolume(UpdateInterval * 2.f, Target);
		}
	}

	const float Now = GetWorld()->GetTimeSeconds();
	for (FFrontiersAmbienceOneShot& Shot : OneShots)
	{
		if (Now < Shot.NextTime) continue;
		Shot.NextTime = Now + FMath::FRandRange(Shot.MinInterval, FMath::Max(Shot.MaxInterval, Shot.MinInterval));
		const float W = ZoneWeight(Shot.Zone) * UserVolume * IndoorScale;
		if (W > 0.05f && FMath::FRand() < FMath::Clamp(W * 1.2f, 0.f, 1.f))
		{
			PlayOneShot(Shot, Listener, W);
		}
	}
}

void AFrontiersAmbience::PlayOneShot(FFrontiersAmbienceOneShot& Shot, const FVector& Listener, float Weight)
{
	if (Shot.Sounds.Num() == 0) return;
	USoundBase* Sound = Shot.Sounds[FMath::RandRange(0, Shot.Sounds.Num() - 1)];
	if (!Sound) return;
	const float Angle = FMath::FRandRange(0.f, 2.f * PI);
	const float Dist = FMath::FRandRange(Shot.DistanceRange.X, Shot.DistanceRange.Y);
	FVector Loc = Listener + FVector(FMath::Cos(Angle) * Dist, FMath::Sin(Angle) * Dist, 0.f);
	Loc.Z = Listener.Z - 160.f + FMath::FRandRange(Shot.HeightRange.X, Shot.HeightRange.Y);
	if (Shot.Zone == EFrontiersAmbienceZone::Shore && ShorePoints.Num() > 0)
	{
		// Shore calls come from over the water side.
		Loc = NearestShore + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * FMath::FRandRange(0.f, 2000.f)
			+ FVector(0.f, 0.f, FMath::FRandRange(Shot.HeightRange.X, Shot.HeightRange.Y));
	}
	const float Vol = FMath::FRandRange(Shot.VolumeRange.X, Shot.VolumeRange.Y) * Weight;
	const float Pitch = FMath::FRandRange(Shot.PitchRange.X, Shot.PitchRange.Y);
	if (UAudioComponent* AC = UGameplayStatics::SpawnSoundAtLocation(this, Sound, Loc, FRotator::ZeroRotator, Vol, Pitch, 0.f, OneShotAttenuation))
	{
		if (IndoorBlend > 0.05f)
		{
			AC->SetLowPassFilterEnabled(true);
			AC->SetLowPassFilterFrequency(FMath::Lerp(OpenAirLowPassHz, IndoorLowPassHz, FMath::Square(IndoorBlend)));
		}
	}
}
