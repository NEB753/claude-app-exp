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
}

void UFrontiersHandComponent::BeginPlay()
{
	Super::BeginPlay();
}

void UFrontiersHandComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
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

			const float Dist = FVector::Dist(PalmLoc, Grip->GetComponentLocation());
			if (Dist > Grip->GrabRadius) continue;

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

bool UFrontiersHandComponent::TryGrab()
{
	if (HeldGrip || bClimbing) return false;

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

bool UFrontiersHandComponent::BeginHold(UGrabbableComponent* Grip)
{
	AActor* Actor = Grip->GetOwner();
	if (!Actor) return false;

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
			BeginDriveActor(Grip);
		}
		else
		{
			HeldGrip = Grip;
			Grip->SetHoldingHand(this);
		}
		break;
	}

	if (Actor->Implements<UFrontiersInteractable>())
	{
		IFrontiersInteractable::Execute_OnGrabbed(Actor, this, Grip);
	}
	PlayHaptic(Grip->GrabHapticAmplitude, 0.04f, 1.f, Grip->GrabHapticEffect);
	OnGrab.Broadcast(this, Actor);
	return true;
}

void UFrontiersHandComponent::BeginDriveActor(UGrabbableComponent* Grip)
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
		const FTransform GripInActor = Grip->GetComponentTransform().GetRelativeTransform(Actor->GetActorTransform());
		ActorRelativeToHand = GripInActor.Inverse();
	}
	else
	{
		ActorRelativeToHand = Actor->GetActorTransform().GetRelativeTransform(HandWorld);
	}

	// Rigid + no secondary grip => attach (cheapest path, inherits controller late update).
	bool bHasSecondary = false;
	TInlineComponentArray<UGrabbableComponent*> Grips(Actor);
	for (const UGrabbableComponent* G : Grips)
	{
		if (G->Role == EFrontiersGripRole::Secondary) { bHasSecondary = true; break; }
	}

	bAttached = (Grip->FollowSpeed <= 0.f) && !bHasSecondary;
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
				RootPrim->SetCollisionResponseToChannel(ECC_Pawn, PreviousPawnResponse);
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

			if (RootPrim && bRootWasSimulating)
			{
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

	if (!HeldGrip) return;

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
