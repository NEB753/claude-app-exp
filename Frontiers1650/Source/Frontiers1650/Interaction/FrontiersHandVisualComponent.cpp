#include "Interaction/FrontiersHandVisualComponent.h"
#include "Interaction/FrontiersHandComponent.h"

#include "Engine/SkeletalMesh.h"
#include "ReferenceSkeleton.h"

namespace
{
	const TCHAR* FingerNames[5] = { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };

	FFrontiersFingerCurls Curls(float T, float I, float M, float R, float P)
	{
		FFrontiersFingerCurls C;
		C.Thumb = T; C.Index = I; C.Middle = M; C.Ring = R; C.Pinky = P;
		return C;
	}
}

UFrontiersHandVisualComponent::UFrontiersHandVisualComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;     // after the hand has grabbed/released this frame
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	CastShadow = false;
	bReceivesDecals = false;

	// Grip poses (thumb, index, middle, ring, pinky). Starting points for the VR Template hands; tune in the BP.
	HeldPoses.Add(EFrontiersHandPose::Open, Curls(0.15f, 0.1f, 0.12f, 0.15f, 0.18f));
	HeldPoses.Add(EFrontiersHandPose::Fist, Curls(0.75f, 0.85f, 0.88f, 0.9f, 0.9f));
	HeldPoses.Add(EFrontiersHandPose::MusketWrist, Curls(0.6f, 0.38f, 0.82f, 0.86f, 0.88f));
	HeldPoses.Add(EFrontiersHandPose::MusketFore, Curls(0.35f, 0.45f, 0.5f, 0.52f, 0.55f));
	HeldPoses.Add(EFrontiersHandPose::Pinch, Curls(0.7f, 0.62f, 0.45f, 0.5f, 0.55f));
	HeldPoses.Add(EFrontiersHandPose::Point, Curls(0.65f, 0.0f, 0.9f, 0.92f, 0.92f));
	HeldPoses.Add(EFrontiersHandPose::Climb, Curls(0.6f, 0.78f, 0.8f, 0.8f, 0.82f));

	for (int32 f = 0; f < 5; ++f)
	{
		for (int32 j = 0; j < 3; ++j)
		{
			BoneIdx[f][j] = INDEX_NONE;
			RefRot[f][j] = FQuat::Identity;
		}
	}
}

void UFrontiersHandVisualComponent::BeginPlay()
{
	Super::BeginPlay();
	if (!HideBone.IsNone() && GetBoneIndex(HideBone) != INDEX_NONE)
	{
		HideBoneByName(HideBone, EPhysBodyOp::PBO_None);
	}
	if (!SourceHand)
	{
		for (USceneComponent* P = GetAttachParent(); P; P = P->GetAttachParent())
		{
			if (UFrontiersHandComponent* H = Cast<UFrontiersHandComponent>(P))
			{
				SourceHand = H;
				break;
			}
		}
	}
	if (BoneSuffix.IsEmpty() && SourceHand)
	{
		BoneSuffix = SourceHand->Hand == EFrontiersHand::Left ? TEXT("_l") : TEXT("_r");
	}
	CacheBones();
	if (!GetSkinnedAsset())
	{
		SetVisibility(false);
		SetComponentTickEnabled(false);
	}
}

void UFrontiersHandVisualComponent::CacheBones()
{
	bBonesCached = false;
	const USkinnedAsset* Asset = GetSkinnedAsset();
	if (!Asset) return;
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	const TArray<FTransform>& RefPose = Ref.GetRefBonePose();
	int32 Found = 0;
	for (int32 f = 0; f < 5; ++f)
	{
		for (int32 j = 0; j < 3; ++j)
		{
			static const TCHAR* CapNames[5] = { TEXT("Thumb"), TEXT("Index"), TEXT("Middle"), TEXT("Ring"), TEXT("Pinky") };
			const FName Bone = BoneNameFormat.IsEmpty()
				? FName(*FString::Printf(TEXT("%s_0%d%s"), FingerNames[f], j + 1, *BoneSuffix))
				: FName(*BoneNameFormat.Replace(TEXT("{Finger}"), CapNames[f]).Replace(TEXT("{N}"), *FString::FromInt(j + 1)));
			const int32 Idx = Ref.FindBoneIndex(Bone);
			BoneIdx[f][j] = Idx;
			RefRot[f][j] = Idx != INDEX_NONE ? RefPose[Idx].GetRotation() : FQuat::Identity;
			Found += Idx != INDEX_NONE;
		}
	}
	bBonesCached = Found > 0;
	if (Found < 15)
	{
		UE_LOG(LogTemp, Warning, TEXT("%s: found %d of 15 finger bones with suffix '%s' on %s"),
			*GetName(), Found, *BoneSuffix, *GetNameSafe(Asset));
	}
}

FFrontiersFingerCurls UFrontiersHandVisualComponent::ComputeTarget() const
{
	const UFrontiersHandComponent* H = SourceHand;
	if (!H) return FFrontiersFingerCurls();

	if (H->IsClimbing() || H->GetHeldGrip())
	{
		const EFrontiersHandPose Pose = H->GetCurrentPose();
		FFrontiersFingerCurls C = HeldPoses.Contains(Pose) ? HeldPoses[Pose] : Curls(0.7f, 0.8f, 0.8f, 0.8f, 0.8f);
		// 0.3.41: generic grips use curls fitted to the object (each finger closes until it meets it).
		FFrontiersFingerCurls Fitted;
		if (!H->IsClimbing() && H->GetFittedCurls(Fitted)) C = Fitted;
		if (Pose == EFrontiersHandPose::MusketWrist)
		{
			C.Index = FMath::Lerp(C.Index, C.Index + 0.25f, H->TriggerAxis);   // squeeze the trigger
		}
		else
		{
			// a held thing still answers the controller a little: trigger tightens the index, grip the rest
			C.Index = FMath::Min(1.f, C.Index + 0.06f * H->TriggerAxis);
			for (int32 f = 2; f < 5; ++f) C[f] = FMath::Min(1.f, C[f] + 0.04f * H->GripAxis);
		}
		return C;
	}

	// Empty hand: mirror the controller.
	const float Grip = H->GripAxis;
	const float Trig = H->TriggerAxis;
	FFrontiersFingerCurls C;
	C.Index = FMath::Lerp(0.08f, 0.85f, Trig);
	C.Middle = FMath::Lerp(0.12f, 0.9f, Grip);
	C.Ring = FMath::Lerp(0.15f, 0.92f, Grip);
	C.Pinky = FMath::Lerp(0.18f, 0.92f, Grip);
	C.Thumb = FMath::Clamp((bThumbDown ? 0.55f : 0.12f) + 0.25f * Grip, 0.f, 1.f);
	return C;
}

void UFrontiersHandVisualComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	// a two-hand mesh: keep the other hand hidden (BeginPlay can run before the mesh is ready; playtest2 showed both)
	if (!HideBone.IsNone() && GetBoneIndex(HideBone) != INDEX_NONE && !IsBoneHiddenByName(HideBone))
	{
		HideBoneByName(HideBone, EPhysBodyOp::PBO_None);
	}
	if (!bBonesCached || BoneSpaceTransforms.Num() == 0) return;

	const FFrontiersFingerCurls Target = ComputeTarget();
	const float A = 1.f - FMath::Exp(-BlendSpeed * DeltaTime);
	bool bChanged = false;
	for (int32 f = 0; f < 5; ++f)
	{
		const float Old = Current[f];
		Current[f] = FMath::Lerp(Current[f], Target[f], A);
		bChanged |= !FMath::IsNearlyEqual(Old, Current[f], 1e-4f);
	}
	if (!bChanged) return;

	const FVector Axis = CurlAxis.GetSafeNormal();
	const FVector TAxis = ThumbCurlAxis.GetSafeNormal();
	for (int32 f = 0; f < 5; ++f)
	{
		const FVector& Max = f == 0 ? ThumbMaxDegrees : FingerMaxDegrees;
		const FVector& Ax = f == 0 ? TAxis : Axis;
		for (int32 j = 0; j < 3; ++j)
		{
			const int32 Idx = BoneIdx[f][j];
			if (Idx == INDEX_NONE || !BoneSpaceTransforms.IsValidIndex(Idx)) continue;
			const float Deg = CurlSign * Current[f] * Max[j];
			BoneSpaceTransforms[Idx].SetRotation(RefRot[f][j] * FQuat(Ax, FMath::DegreesToRadians(Deg)));
		}
	}
	MarkRefreshTransformDirty();
}
