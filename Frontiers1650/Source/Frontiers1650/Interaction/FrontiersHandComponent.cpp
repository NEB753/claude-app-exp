#include "Interaction/FrontiersHandComponent.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersInteractable.h"
#include "Interaction/HolsterComponent.h"
#include "Frontiers1650.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Components/PrimitiveComponent.h"
#include "TimerManager.h"
#include "Haptics/HapticFeedbackEffect_Base.h"
#include "Components/MeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "World/FrontiersPickupSubsystem.h"

UFrontiersHandComponent::UFrontiersHandComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostPhysics;
	for (int32 i = 0; i < NumSamples; ++i)
	{
		SamplePos[i] = FVector::ZeroVector;
		SampleRot[i] = FQuat::Identity;
		SampleDt[i] = 0.f;
	}
	HoverOverlayMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Materials/FX/M_HoverOutline.M_HoverOutline")));
}

void UFrontiersHandComponent::BeginPlay()
{
	Super::BeginPlay();
}

void UFrontiersHandComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	SetHoveredActor(nullptr);
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(HapticTimer);
	}
	Super::EndPlay(EndPlayReason);
}

APlayerController* UFrontiersHandComponent::GetOwnerPC() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	return Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
}

AActor* UFrontiersHandComponent::GetHeldActor() const
{
	return HeldGrip ? HeldGrip->GetOwner() : nullptr;
}

bool UFrontiersHandComponent::IsHoldingPrimary() const
{
	return HeldGrip && HeldGrip->Role == EFrontiersGripRole::Primary && HeldGrip->Behavior == EFrontiersGrabBehavior::DriveActor;
}

bool UFrontiersHandComponent::IsSupporting(const AActor* Actor) const
{
	return HeldGrip && HeldGrip->Role == EFrontiersGripRole::Secondary && HeldGrip->GetOwner() == Actor;
}

EFrontiersHandPose UFrontiersHandComponent::GetCurrentPose() const
{
	if (bClimbing) return EFrontiersHandPose::Climb;
	if (HeldGrip) return HeldGrip->HandPose;
	if (GripAxis > 0.5f) return EFrontiersHandPose::Fist;
	if (TriggerAxis < 0.2f && GripAxis > 0.2f) return EFrontiersHandPose::Point;
	return EFrontiersHandPose::Open;
}

// ---------------------------------------------------------------------------------------------
// Finding things to grab
// ---------------------------------------------------------------------------------------------

float UFrontiersHandComponent::DistanceToActorCollision(const AActor* Actor, const FVector& P, FVector& OutPoint, UPrimitiveComponent** OutPrim)
{
	float Best = -1.f;
	if (!Actor) return Best;
	TInlineComponentArray<UPrimitiveComponent*> Prims(Actor);
	for (UPrimitiveComponent* C : Prims)
	{
		if (!C || C->GetCollisionEnabled() == ECollisionEnabled::NoCollision) continue;
		// Overlap-only sensors (muzzle, pan, tool tips, zones) are not the object's shape.
		if (C->GetCollisionResponseToChannel(ECC_WorldDynamic) != ECR_Block
			&& C->GetCollisionResponseToChannel(ECC_WorldStatic) != ECR_Block
			&& C->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block) continue;
		FVector Q;
		float D = C->GetClosestPointOnCollision(P, Q);
		if (D < 0.f)
		{
			// No simple shapes (complex-only mesh): its bounds box, which is still the object, not a sphere round it.
			Q = C->Bounds.GetBox().GetClosestPointTo(P);
			D = FVector::Dist(P, Q);
		}
		if (Best < 0.f || D < Best)
		{
			Best = D;
			OutPoint = Q;
			if (OutPrim) *OutPrim = C;
		}
	}
	return Best;
}

void UFrontiersHandComponent::FitFingers(AActor* Actor, const FTransform& ActorTargetWorld)
{
	bHasFittedCurls = false;
	if (!Actor || !HeldGrip) return;
	// Authored micro-poses (musket wrist with the finger on the trigger, forestock cradle, pinch, point, climb) stay.
	if (HeldGrip->HandPose != EFrontiersHandPose::Fist && HeldGrip->HandPose != EFrontiersHandPose::Open) return;

	// Traces run against the object where it is now; map points from where it will be in the hand.
	const FTransform Now = Actor->GetActorTransform();
	auto ToNow = [&](const FVector& TargetPt) { return Now.TransformPosition(ActorTargetWorld.InverseTransformPosition(TargetPt)); };

	TInlineComponentArray<UPrimitiveComponent*> Prims(Actor);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(FrontiersFitFingers), true);
	auto Trace = [&](const FVector& A, const FVector& B, FVector& Hit) -> bool
	{
		float BestT = FLT_MAX;
		for (UPrimitiveComponent* C : Prims)
		{
			if (!C || C->GetCollisionEnabled() == ECollisionEnabled::NoCollision) continue;
			if (C->GetCollisionResponseToChannel(ECC_WorldDynamic) != ECR_Block && C->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block) continue;
			FHitResult H;
			if (C->LineTraceComponent(H, ToNow(A), ToNow(B), Q))
			{
				const float T = FVector::DistSquared(ToNow(A), H.ImpactPoint);
				if (T < BestT) { BestT = T; Hit = H.ImpactPoint; }
			}
		}
		return BestT < FLT_MAX;
	};

	const FTransform HandXf = GetComponentTransform();
	const FVector Centre = HandXf.GetLocation();
	// Which way the object lies from the fist (in the hand-held pose); the hand's side axis when the fist is inside it.
	FVector OnBody;
	const float Dist = DistanceToActorCollision(Actor, ToNow(Centre), OnBody);
	FVector Dir = HandXf.GetUnitAxis(EAxis::Y);
	if (Dist > 0.3f)
	{
		Dir = (ActorTargetWorld.TransformPosition(Now.InverseTransformPosition(OnBody)) - Centre).GetSafeNormal();
	}

	// thickness under a finger (cm) -> curl: a 2 cm haft closes the fist, a 12 cm ball half-closes it, a crate side
	// leaves the fingers nearly straight. Nothing under a finger: it closes all the way.
	auto CurlFor = [](float T)
	{
		static const float Ts[] = { 1.5f, 3.f, 4.5f, 6.f, 9.f, 13.f, 20.f, 30.f };
		static const float Cs[] = { 0.95f, 0.9f, 0.82f, 0.74f, 0.6f, 0.46f, 0.32f, 0.22f };
		if (T <= Ts[0]) return Cs[0];
		for (int32 i = 1; i < 8; ++i)
		{
			if (T <= Ts[i]) return FMath::Lerp(Cs[i - 1], Cs[i], (T - Ts[i - 1]) / (Ts[i] - Ts[i - 1]));
		}
		return Cs[7];
	};
	// Finger lanes along the fist's axis: index forward, pinky back (OpenXR grip frame, X through the fist).
	static const float LaneX[4] = { 2.7f, 0.9f, -0.9f, -2.7f };
	float Sum = 0.f;
	for (int32 f = 0; f < 4; ++f)
	{
		const FVector O = HandXf.TransformPosition(FVector(LaneX[f], 0.f, 0.f));
		const FVector A = O - Dir * 15.f, B = O + Dir * 30.f;
		FVector In, Out;
		float Curl = 0.95f;
		if (Trace(A, B, In))
		{
			const float Chord = Trace(B, A, Out) ? FVector::Dist(In, Out) : 30.f;
			Curl = CurlFor(Chord);
		}
		FittedCurls[f + 1] = Curl;
		Sum += Curl;
	}
	FittedCurls.Thumb = FMath::Clamp(Sum / 4.f * 0.85f + 0.05f, 0.35f, 0.85f);
	bHasFittedCurls = true;
}

UGrabbableComponent* UFrontiersHandComponent::FindBestGrip(AActor*& OutSourceActor, UObject*& OutSource, bool& bOutClimbable) const
{
	OutSourceActor = nullptr;
	OutSource = nullptr;
	bOutClimbable = false;

	UWorld* World = GetWorld();
	if (!World) return nullptr;

	const FVector PalmLoc = GetComponentLocation();
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
	ObjParams.AddObjectTypesToQuery(ECC_WorldStatic);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersGrab), false);
	// The player's own body/holster zones are queried too (holstered items, satchel), but not the capsule.
	World->OverlapMultiByObjectType(Overlaps, PalmLoc, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(GrabQueryRadius), Params);

	UGrabbableComponent* Best = nullptr;
	float BestScore = -FLT_MAX;
	TSet<AActor*> Visited;

	for (const FOverlapResult& O : Overlaps)
	{
		UPrimitiveComponent* Prim = O.GetComponent();
		AActor* Actor = O.GetActor();
		if (!Prim || !Actor) continue;

		if (Prim->ComponentHasTag(FrontiersTags::Climbable))
		{
			bOutClimbable = true;
		}

		if (!OutSource)
		{
			if (Prim->Implements<UFrontiersGrabSource>())
			{
				OutSource = Prim;
				OutSourceActor = Actor;
			}
			else if (Actor->Implements<UFrontiersGrabSource>() && Actor != GetOwner())
			{
				OutSource = Actor;
				OutSourceActor = Actor;
			}
		}

		if (Visited.Contains(Actor)) continue;
		Visited.Add(Actor);

		TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
		for (UGrabbableComponent* Grip : Grips)
		{
			if (!Grip->bEnabled) continue;
			if (Grip->GetHoldingHand() == this) continue;

			float Dist = FVector::Dist(PalmLoc, Grip->GetGripWorldTransformFor(PalmLoc).GetLocation());
			if (Grip->bSurfaceDistance)
			{
				// Long things are taken where the hand touches them, not only near their grip point.
				FVector OnBody;
				const float Surf = Prim->GetClosestPointOnCollision(PalmLoc, OnBody);
				if (Surf >= 0.f) Dist = Surf;
			}
			if (Dist > Grip->GrabRadius) continue;
			// 0.3.38 (neb: "I grab items out of their collision area and they float in my hand"): the palm must actually
			// be at the object (within TouchDistance of its own blocking collision), not merely within GrabRadius of a
			// grip point. 0.3.41: measured against the actor's real shapes, never an overlap sensor (pan, muzzle, tip);
			// a body with only complex collision falls back to its bounds box. Doors, levers and climb holds keep
			// their handle radius (their handles are often small or collisionless).
			if (Grip->Behavior == EFrontiersGrabBehavior::DriveActor)
			{
				FVector OnBody;
				const float Surf = DistanceToActorCollision(Actor, PalmLoc, OnBody);
				if (Surf > TouchDistance) continue;
			}

			if (Grip->Role == EFrontiersGripRole::Secondary)
			{
				// Only valid while the other hand holds the object's primary grip.
				if (!OtherHand || OtherHand->GetHeldActor() != Actor || !OtherHand->IsHoldingPrimary()) continue;
			}
			else if (Grip->IsHeld() && Grip->Behavior != EFrontiersGrabBehavior::DriveActor)
			{
				continue; // two hands on one door handle: no
			}

			const float Score = Grip->Priority * 1000.f - Dist;
			if (Score > BestScore)
			{
				BestScore = Score;
				Best = Grip;
			}
		}
	}
	return Best;
}

UGrabbableComponent* UFrontiersHandComponent::FindMagnetGrip(FVector& OutSurface) const
{
	UWorld* World = GetWorld();
	if (!World || MagnetRadius <= 0.f) return nullptr;

	const FVector PalmLoc = GetComponentLocation();
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersMagnet), false, GetOwner());
	World->OverlapMultiByObjectType(Overlaps, PalmLoc, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(MagnetRadius), Params);

	UGrabbableComponent* Best = nullptr;
	float BestDist = FLT_MAX;
	for (const FOverlapResult& O : Overlaps)
	{
		UPrimitiveComponent* Prim = O.GetComponent();
		AActor* Actor = O.GetActor();
		if (!Prim || !Actor || UGrabbableComponent::IsActorHeld(Actor)) continue;

		TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
		for (UGrabbableComponent* Grip : Grips)
		{
			if (!Grip->bEnabled || !Grip->bMagnetic || Grip->Role != EFrontiersGripRole::Primary
				|| Grip->Behavior != EFrontiersGrabBehavior::DriveActor) continue;
			FVector OnBody;
			float Dist = Prim->GetClosestPointOnCollision(PalmLoc, OnBody);
			if (Dist < 0.f)
			{
				OnBody = Prim->Bounds.Origin;
				Dist = FVector::Dist(PalmLoc, OnBody);
			}
			if (Dist <= MagnetRadius && Dist < BestDist)
			{
				BestDist = Dist;
				Best = Grip;
				OutSurface = (Dist > 0.f) ? OnBody : PalmLoc;
			}
		}
	}
	return Best;
}

bool UFrontiersHandComponent::TryGrab()
{
	if (HeldGrip || bClimbing) return false;
	SetHoveredActor(nullptr);

	AActor* SourceActor = nullptr;
	UObject* Source = nullptr;
	bool bClimbable = false;
	UGrabbableComponent* Grip = FindBestGrip(SourceActor, Source, bClimbable);

	if (Grip)
	{
		return BeginHold(Grip);
	}

	if (Source)
	{
		if (IFrontiersGrabSource* GS = Cast<IFrontiersGrabSource>(Source))
		{
			if (AActor* Provided = GS->ProvideGrabbable(this))
			{
				return GrabActor(Provided);
			}
		}
	}

	if (bClimbable)
	{
		StartClimb(GetComponentLocation());
		return true;
	}

	// Last: pull in a loose thing within MagnetRadius (a branch on the ground), so nothing closer is ever skipped.
	FVector Surface;
	if (UGrabbableComponent* Magnet = FindMagnetGrip(Surface))
	{
		return BeginHold(Magnet, true, Surface);
	}

	return false;
}

bool UFrontiersHandComponent::GrabActor(AActor* Actor)
{
	if (!Actor || HeldGrip) return false;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	UGrabbableComponent* Best = nullptr;
	for (UGrabbableComponent* G : Grips)
	{
		if (G->bEnabled && G->Role == EFrontiersGripRole::Primary && !G->IsHeld())
		{
			if (!Best || G->Priority > Best->Priority) Best = G;
		}
	}
	return Best ? BeginHold(Best) : false;
}

// ---------------------------------------------------------------------------------------------
// Holding
// ---------------------------------------------------------------------------------------------

bool UFrontiersHandComponent::BeginHold(UGrabbableComponent* Grip, bool bMagnet, const FVector& SurfacePoint)
{
	AActor* Actor = Grip->GetOwner();
	if (!Actor) return false;
	SetHoveredActor(nullptr); // no outline on what is in the hand

	// Hand-to-hand transfer of the same grip.
	if (UFrontiersHandComponent* Prev = Grip->GetHoldingHand())
	{
		Prev->Release(false);
	}

	switch (Grip->Behavior)
	{
	case EFrontiersGrabBehavior::Climb:
		HeldGrip = Grip;
		Grip->SetHoldingHand(this);
		StartClimb(GetComponentLocation());
		break;

	case EFrontiersGrabBehavior::Constrained:
		if (IFrontiersConstrainedGrab* CG = Cast<IFrontiersConstrainedGrab>(Actor))
		{
			HeldGrip = Grip;
			Grip->SetHoldingHand(this);
			CG->BeginConstrainedGrab(this, GetComponentLocation());
		}
		else
		{
			UE_LOG(LogFrontiers, Warning, TEXT("%s has a Constrained grip but does not implement IFrontiersConstrainedGrab"), *GetNameSafe(Actor));
			return false;
		}
		break;

	case EFrontiersGrabBehavior::DriveActor:
		if (Grip->Role == EFrontiersGripRole::Primary)
		{
			// If the other hand is holding this actor's primary grip, take it over.
			if (UFrontiersHandComponent* PrimaryHand = UGrabbableComponent::GetPrimaryHand(Actor))
			{
				if (PrimaryHand != this) PrimaryHand->Release(false);
			}
			HeldGrip = Grip;
			Grip->SetHoldingHand(this);
			BeginDriveActor(Grip, bMagnet, SurfacePoint);
		}
		else
		{
			HeldGrip = Grip;
			Grip->SetHoldingHand(this);
		}
		break;
	}

	// Fingers: generic grips close each finger onto the object where it will sit in the hand.
	if (Grip->Behavior == EFrontiersGrabBehavior::DriveActor && Grip->Role == EFrontiersGripRole::Primary)
	{
		FitFingers(Actor, ActorRelativeToHand * GetComponentTransform());
	}
	else
	{
		FitFingers(Actor, Actor->GetActorTransform());
	}

	if (Actor->Implements<UFrontiersInteractable>())
	{
		IFrontiersInteractable::Execute_OnGrabbed(Actor, this, Grip);
	}
	PlayHaptic(Grip->GrabHapticAmplitude, 0.04f, 1.f, Grip->GrabHapticEffect);
	OnGrab.Broadcast(this, Actor);
	return true;
}

void UFrontiersHandComponent::BeginDriveActor(UGrabbableComponent* Grip, bool bMagnet, const FVector& SurfacePoint)
{
	AActor* Actor = Grip->GetOwner();
	USceneComponent* RootComp = Actor->GetRootComponent();

	// Leaving a holster restores whatever collision the holster suspended.
	if (RootComp)
	{
		if (UHolsterComponent* Holster = Cast<UHolsterComponent>(RootComp->GetAttachParent()))
		{
			Holster->ReleaseStored();
		}
	}
	Actor->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);

	if (UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(RootComp))
	{
		bRootWasSimulating = RootPrim->IsSimulatingPhysics();
		RootPrim->SetSimulatePhysics(false);
		PreviousPawnResponse = RootPrim->GetCollisionResponseToChannel(ECC_Pawn);
		RootPrim->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	}

	const FTransform HandWorld = GetComponentTransform();
	if (Grip->GripMode == EFrontiersGripMode::Snap)
	{
		// Handle grips slide: the hand keeps its place along the haft / forestock, at the authored angle.
		const FTransform GripInActor = Grip->GetGripWorldTransformFor(HandWorld.GetLocation()).GetRelativeTransform(Actor->GetActorTransform());
		ActorRelativeToHand = GripInActor.Inverse();
	}
	else
	{
		FTransform ActorWorld = Actor->GetActorTransform();
		if (bMagnet)
		{
			// Keep the object's orientation relative to the hand, but bring the touched point into the palm.
			ActorWorld.AddToTranslation(HandWorld.GetLocation() - SurfacePoint);
		}
		else if (Grip->bPalmToSurface)
		{
			// 0.3.41 (neb: "it's like floating in my hand"): close the gap. A thin thing (stick, haft, strap) is centred
			// in the fist; a broad one stops at the palm (about 2.5 cm from the fist centre).
			FVector OnBody;
			UPrimitiveComponent* Touched = nullptr;
			const float D = DistanceToActorCollision(Actor, HandWorld.GetLocation(), OnBody, &Touched);
			if (D > 0.f && Touched)
			{
				const FVector Ext = Touched->CalcBounds(FTransform::Identity).BoxExtent * Touched->GetComponentScale().GetAbs();
				const float Gap = FMath::Min(Ext.GetMin(), 2.5f);
				if (D > Gap) ActorWorld.AddToTranslation((HandWorld.GetLocation() - OnBody) * ((D - Gap) / D));
			}
		}
		ActorRelativeToHand = ActorWorld.GetRelativeTransform(HandWorld);
	}

	// Rigid + no secondary grip => attach (cheapest path, inherits controller late update).
	bool bHasSecondary = false;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (const UGrabbableComponent* G : Grips)
	{
		if (G->Role == EFrontiersGripRole::Secondary) { bHasSecondary = true; break; }
	}

	const bool bRigid = (Grip->FollowSpeed <= 0.f) && !bHasSecondary;
	bPulling = bMagnet;
	bAttachAfterPull = bMagnet && bRigid;
	PullElapsed = 0.f;
	PullStart = Actor->GetActorTransform();
	bAttached = bRigid && !bMagnet;
	if (bAttached)
	{
		const FTransform Target = ActorRelativeToHand * HandWorld;
		Actor->SetActorTransform(Target, false, nullptr, ETeleportType::TeleportPhysics);
		Actor->AttachToComponent(this, FAttachmentTransformRules::KeepWorldTransform);
	}
}

void UFrontiersHandComponent::UpdateDrivenActor(float DeltaTime)
{
	AActor* Actor = HeldGrip->GetOwner();
	if (!Actor) return;

	const FTransform HandWorld = GetComponentTransform();

	// Decay recoil kick.
	FTransform& Kick = HeldGrip->AdditiveOffset;
	const float KickAlpha = FMath::Clamp(DeltaTime * 12.f, 0.f, 1.f);
	Kick.SetLocation(FMath::Lerp(Kick.GetLocation(), FVector::ZeroVector, KickAlpha));
	Kick.SetRotation(FQuat::Slerp(Kick.GetRotation(), FQuat::Identity, KickAlpha));

	FTransform Target = ActorRelativeToHand * HandWorld;
	Target = Kick * Target;

	if (bPulling)
	{
		PullElapsed += DeltaTime;
		const float A = FMath::Clamp(PullElapsed / MagnetPullTime, 0.f, 1.f);
		const float Ease = 1.f - FMath::Pow(1.f - A, 3.f); // fast start, soft landing in the palm
		Actor->SetActorLocationAndRotation(FMath::Lerp(PullStart.GetLocation(), Target.GetLocation(), Ease),
			FQuat::Slerp(PullStart.GetRotation(), Target.GetRotation(), Ease), false, nullptr, ETeleportType::TeleportPhysics);
		if (A >= 1.f)
		{
			bPulling = false;
			PlayHaptic(HeldGrip->GrabHapticAmplitude, 0.03f);
			if (bAttachAfterPull)
			{
				Actor->SetActorTransform(Target, false, nullptr, ETeleportType::TeleportPhysics);
				Actor->AttachToComponent(this, FAttachmentTransformRules::KeepWorldTransform);
				bAttached = true;
			}
		}
		return;
	}

	// Two-handed aiming: rotate about the primary hand so the secondary grip points at the other hand.
	bool bTwoHanded = false;
	if (OtherHand && OtherHand->IsSupporting(Actor))
	{
		UGrabbableComponent* Sec = OtherHand->GetHeldGrip();
		const FTransform SecInActor = Sec->GetComponentTransform().GetRelativeTransform(Actor->GetActorTransform());
		const FVector Pivot = HandWorld.GetLocation();
		const FVector SecWorld = (SecInActor * Target).GetLocation();
		const FVector CurDir = (SecWorld - Pivot).GetSafeNormal();
		const FVector WantDir = (OtherHand->GetComponentLocation() - Pivot).GetSafeNormal();
		if (!CurDir.IsNearlyZero() && !WantDir.IsNearlyZero())
		{
			const FQuat Delta = FQuat::FindBetweenNormals(CurDir, WantDir);
			Target.SetRotation(Delta * Target.GetRotation());
			Target.SetLocation(Pivot + Delta.RotateVector(Target.GetLocation() - Pivot));
			bTwoHanded = true;
		}
	}

	if (HeldGrip->FollowSpeed > 0.f)
	{
		// Two hands steady a heavy object.
		const float Speed = HeldGrip->FollowSpeed * (bTwoHanded ? 1.7f : 1.f);
		const float RotSpeed = (HeldGrip->RotationFollowSpeed > 0.f ? HeldGrip->RotationFollowSpeed : HeldGrip->FollowSpeed) * (bTwoHanded ? 1.7f : 1.f);
		const FVector NewLoc = FMath::VInterpTo(Actor->GetActorLocation(), Target.GetLocation(), DeltaTime, Speed);
		const FQuat NewRot = FMath::QInterpTo(Actor->GetActorQuat(), Target.GetRotation(), DeltaTime, RotSpeed);
		Actor->SetActorLocationAndRotation(NewLoc, NewRot, false, nullptr, ETeleportType::TeleportPhysics);
	}
	else
	{
		Actor->SetActorLocationAndRotation(Target.GetLocation(), Target.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void UFrontiersHandComponent::PromoteSecondaryToPrimary()
{
	if (!HeldGrip || HeldGrip->Role != EFrontiersGripRole::Secondary) return;
	AActor* Actor = HeldGrip->GetOwner();
	if (!Actor) return;

	// Find the actor's primary grip and hold it in Free mode from where it is now.
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	UGrabbableComponent* Primary = nullptr;
	for (UGrabbableComponent* G : Grips)
	{
		if (G->Role == EFrontiersGripRole::Primary && G->Behavior == EFrontiersGrabBehavior::DriveActor) { Primary = G; break; }
	}
	HeldGrip->SetHoldingHand(nullptr);
	HeldGrip = nullptr;
	if (!Primary) return;

	const EFrontiersGripMode SavedMode = Primary->GripMode;
	Primary->GripMode = EFrontiersGripMode::Free;
	HeldGrip = Primary;
	Primary->SetHoldingHand(this);
	BeginDriveActor(Primary);
	Primary->GripMode = SavedMode;
}

// ---------------------------------------------------------------------------------------------
// Releasing
// ---------------------------------------------------------------------------------------------

void UFrontiersHandComponent::Release(bool bThrow)
{
	if (bClimbing)
	{
		bClimbing = false;
	}
	bPulling = false;
	bAttachAfterPull = false;
	bHasFittedCurls = false;

	if (!HeldGrip)
	{
		return;
	}

	UGrabbableComponent* Grip = HeldGrip;
	AActor* Actor = Grip->GetOwner();
	HeldGrip = nullptr;
	Grip->SetHoldingHand(nullptr);
	Grip->AdditiveOffset = FTransform::Identity;

	if (Actor)
	{
		if (Grip->Behavior == EFrontiersGrabBehavior::Constrained)
		{
			if (IFrontiersConstrainedGrab* CG = Cast<IFrontiersConstrainedGrab>(Actor))
			{
				CG->EndConstrainedGrab(this);
			}
		}
		else if (Grip->Behavior == EFrontiersGrabBehavior::DriveActor && Grip->Role == EFrontiersGripRole::Primary)
		{
			if (bAttached)
			{
				Actor->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
				bAttached = false;
			}

			UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(Actor->GetRootComponent());
			if (RootPrim)
			{
				// 0.3.36 (neb got shoved by props): anything light enough to carry never pushes the player
				const float MassKg = RootPrim->IsSimulatingPhysics() || bRootWasSimulating ? RootPrim->GetMass() : 1.f;
				RootPrim->SetCollisionResponseToChannel(ECC_Pawn, MassKg < 20.f ? ECR_Ignore : PreviousPawnResponse);
			}

			// Interactable gets told before deposit, because deposit may destroy the actor.
			if (Actor->Implements<UFrontiersInteractable>())
			{
				IFrontiersInteractable::Execute_OnReleased(Actor, this, Grip);
			}
			OnRelease.Broadcast(this, Actor);

			// Supporting hand keeps the object.
			if (OtherHand && OtherHand->IsSupporting(Actor))
			{
				OtherHand->PromoteSecondaryToPrimary();
				return;
			}

			if (TryDepositOnRelease(Actor))
			{
				return;
			}

			// 0.3.36 (neb: released items floated): every loose grabbable falls when let go, not only ones that were
			// simulating before the grab
			const bool bCanSimulate = RootPrim && RootPrim->GetBodySetup() && RootPrim->GetCollisionEnabled() != ECollisionEnabled::NoCollision;
			if (RootPrim && (bRootWasSimulating || bCanSimulate))
			{
				if (RootPrim->GetCollisionEnabled() == ECollisionEnabled::QueryOnly)
				{
					RootPrim->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				}
				RootPrim->SetSimulatePhysics(true);
				if (bThrow)
				{
					FVector V = LinearVelocity * ThrowVelocityScale;
					V = V.GetClampedToMaxSize(MaxThrowSpeed);
					RootPrim->SetPhysicsLinearVelocity(V);
					RootPrim->SetPhysicsAngularVelocityInDegrees(AngularVelocityDeg);
				}
			}
			return;
		}

		if (Actor->Implements<UFrontiersInteractable>())
		{
			IFrontiersInteractable::Execute_OnReleased(Actor, this, Grip);
		}
		OnRelease.Broadcast(this, Actor);
	}
}

bool UFrontiersHandComponent::TryDepositOnRelease(AActor* Actor)
{
	// 1) Body holsters on the owner.
	if (AActor* OwnerActor = GetOwner())
	{
		TInlineComponentArray<UHolsterComponent*> Holsters(OwnerActor);
		UHolsterComponent* Best = nullptr;
		float BestDist = FLT_MAX;
		for (UHolsterComponent* H : Holsters)
		{
			if (!H->CanAccept(Actor)) continue;
			const float D = FVector::Dist(H->GetComponentLocation(), GetComponentLocation());
			if (D <= H->SnapRadius && D < BestDist) { Best = H; BestDist = D; }
		}
		if (Best && Best->Store(Actor))
		{
			PlayHaptic(0.25f, 0.03f);
			return true;
		}
	}

	// 2) Grab sources under the hand (satchel, chest, construction site...).
	UWorld* World = GetWorld();
	if (!World) return false;
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjParams.AddObjectTypesToQuery(ECC_WorldStatic);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FrontiersDeposit), false, Actor);
	World->OverlapMultiByObjectType(Overlaps, GetComponentLocation(), FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(GrabQueryRadius), Params);
	for (const FOverlapResult& O : Overlaps)
	{
		UObject* SourceObj = nullptr;
		if (O.GetComponent() && O.GetComponent()->Implements<UFrontiersGrabSource>()) SourceObj = O.GetComponent();
		else if (O.GetActor() && O.GetActor()->Implements<UFrontiersGrabSource>()) SourceObj = O.GetActor();
		if (IFrontiersGrabSource* GS = Cast<IFrontiersGrabSource>(SourceObj))
		{
			if (GS->AcceptReleased(Actor, this))
			{
				PlayHaptic(0.2f, 0.03f);
				return true;
			}
		}
	}
	return false;
}

// ---------------------------------------------------------------------------------------------
// Use
// ---------------------------------------------------------------------------------------------

void UFrontiersHandComponent::TriggerPressed()
{
	AActor* Actor = GetHeldActor();
	if (Actor && Actor->Implements<UFrontiersInteractable>())
	{
		IFrontiersInteractable::Execute_OnTriggerPressed(Actor, this);
	}
}

void UFrontiersHandComponent::TriggerReleased()
{
	AActor* Actor = GetHeldActor();
	if (Actor && Actor->Implements<UFrontiersInteractable>())
	{
		IFrontiersInteractable::Execute_OnTriggerReleased(Actor, this);
	}
}

void UFrontiersHandComponent::PrimaryButtonPressed()
{
	AActor* Actor = GetHeldActor();
	if (Actor && Actor->Implements<UFrontiersInteractable>())
	{
		IFrontiersInteractable::Execute_OnPrimaryButton(Actor, this);
	}
}

void UFrontiersHandComponent::StartClimb(const FVector& Anchor)
{
	bClimbing = true;
	ClimbAnchor = Anchor;
	PlayHaptic(0.2f, 0.03f);
}

// ---------------------------------------------------------------------------------------------
// Haptics / tick
// ---------------------------------------------------------------------------------------------

void UFrontiersHandComponent::PlayHaptic(float Amplitude, float Duration, float Frequency, UHapticFeedbackEffect_Base* Effect)
{
	APlayerController* PC = GetOwnerPC();
	if (!PC || Amplitude <= 0.f) return;
	const EControllerHand CH = (Hand == EFrontiersHand::Left) ? EControllerHand::Left : EControllerHand::Right;
	if (Effect)
	{
		PC->PlayHapticEffect(Effect, CH, Amplitude, false);
		return;
	}
	PC->SetHapticsByValue(Frequency, Amplitude, CH);
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(HapticTimer, this, &UFrontiersHandComponent::StopHaptic, FMath::Max(Duration, 0.01f), false);
	}
}

void UFrontiersHandComponent::StopHaptic()
{
	if (APlayerController* PC = GetOwnerPC())
	{
		PC->SetHapticsByValue(0.f, 0.f, (Hand == EFrontiersHand::Left) ? EControllerHand::Left : EControllerHand::Right);
	}
}

void UFrontiersHandComponent::UpdateVelocity(float DeltaTime)
{
	SamplePos[SampleHead] = GetComponentLocation();
	SampleRot[SampleHead] = GetComponentQuat();
	SampleDt[SampleHead] = DeltaTime;
	const int32 Newest = SampleHead;
	SampleHead = (SampleHead + 1) % NumSamples;
	SampleCount = FMath::Min(SampleCount + 1, NumSamples);
	if (SampleCount < 2) return;

	const int32 Oldest = (SampleCount < NumSamples) ? 0 : SampleHead;
	float Span = 0.f;
	for (int32 i = 0; i < SampleCount; ++i)
	{
		const int32 Idx = (Oldest + i) % NumSamples;
		if (Idx != Oldest) Span += SampleDt[Idx];
	}
	if (Span <= KINDA_SMALL_NUMBER) return;

	LinearVelocity = (SamplePos[Newest] - SamplePos[Oldest]) / Span;
	const FQuat DeltaQ = SampleRot[Newest] * SampleRot[Oldest].Inverse();
	FVector Axis; float Angle;
	DeltaQ.ToAxisAndAngle(Axis, Angle);
	if (Angle > PI) Angle -= 2.f * PI;
	AngularVelocityDeg = Axis * FMath::RadiansToDegrees(Angle) / Span;
}

void UFrontiersHandComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	UpdateVelocity(DeltaTime);

	if (!HeldGrip)
	{
		HoverAccum += DeltaTime;
		if (HoverAccum >= 1.f / HoverRate)
		{
			HoverAccum = 0.f;
			UpdateHover();
		}
		return;
	}

	if (!IsValid(HeldGrip->GetOwner()))
	{
		HeldGrip = nullptr;
		bAttached = false;
		return;
	}

	switch (HeldGrip->Behavior)
	{
	case EFrontiersGrabBehavior::Constrained:
		if (IFrontiersConstrainedGrab* CG = Cast<IFrontiersConstrainedGrab>(HeldGrip->GetOwner()))
		{
			CG->UpdateConstrainedGrab(this, GetComponentLocation());
		}
		break;
	case EFrontiersGrabBehavior::DriveActor:
		if (HeldGrip->Role == EFrontiersGripRole::Primary && !bAttached)
		{
			UpdateDrivenActor(DeltaTime);
		}
		break;
	default:
		break;
	}
}

// ---------------------------------------------------------------------------------------------
// Hover: outline what an empty hand would take, and wake pickup instances near the palm
// ---------------------------------------------------------------------------------------------

void UFrontiersHandComponent::UpdateHover()
{
	if (HeldGrip || bClimbing)
	{
		SetHoveredActor(nullptr);
		return;
	}
	UWorld* World = GetWorld();
	if (!World) return;

	// Instanced branches/twigs near the palm become real pickups before the grip search, so they can be outlined.
	if (UFrontiersPickupSubsystem* Pickups = World->GetSubsystem<UFrontiersPickupSubsystem>())
	{
		Pickups->WakeNear(GetComponentLocation(), FMath::Max(MagnetRadius, GrabQueryRadius) + 15.f);
	}

	AActor* SourceActor = nullptr;
	UObject* Source = nullptr;
	bool bClimbable = false;
	UGrabbableComponent* Grip = FindBestGrip(SourceActor, Source, bClimbable);
	if (!Grip && !Source && !bClimbable)
	{
		FVector Surface;
		Grip = FindMagnetGrip(Surface);
	}
	SetHoveredActor((Grip && Grip->bHighlightOnHover) ? Grip->GetOwner() : nullptr);
}

void UFrontiersHandComponent::SetHoveredActor(AActor* NewActor)
{
	AActor* Old = HoveredActor.Get();
	if (Old == NewActor) return;
	// Both hands can hover one actor: only the last hand to leave takes the outline off.
	if (Old && !(OtherHand && OtherHand->GetHoveredActor() == Old))
	{
		ApplyOverlay(Old, false);
	}
	HoveredActor = NewActor;
	if (NewActor)
	{
		ApplyOverlay(NewActor, true);
		PlayHaptic(HoverHapticAmplitude, 0.015f);
	}
}

void UFrontiersHandComponent::ApplyOverlay(AActor* Actor, bool bOn)
{
	if (!IsValid(Actor)) return;
	if (bOn && !HoverMat)
	{
		// 0.3.38: try once. The outline material was missing in the build, and retrying the synchronous load on every
		// hover flushed async loading each time (hundreds of hitches per session while walking past grabbables).
		if (bHoverMatTried) return;
		bHoverMatTried = true;
		HoverMat = HoverOverlayMaterial.LoadSynchronous();
		if (!HoverMat) return;
	}
	TInlineComponentArray<UMeshComponent*> Meshes(Actor);
	for (UMeshComponent* M : Meshes)
	{
		if (M->IsVisible())
		{
			M->SetOverlayMaterial(bOn ? HoverMat.Get() : nullptr);
		}
	}
}
