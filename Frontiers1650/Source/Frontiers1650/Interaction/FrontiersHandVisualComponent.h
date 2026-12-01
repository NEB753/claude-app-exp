#pragma once

#include "CoreMinimal.h"
#include "Components/PoseableMeshComponent.h"
#include "Core/FrontiersTypes.h"
#include "FrontiersHandVisualComponent.generated.h"

class UFrontiersHandComponent;

/** Per-finger curl targets, 0 = straight, 1 = fully curled. */
USTRUCT(BlueprintType)
struct FFrontiersFingerCurls
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand") float Thumb = 0.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand") float Index = 0.1f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand") float Middle = 0.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand") float Ring = 0.18f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand") float Pinky = 0.2f;

	float& operator[](int32 i) { return i == 0 ? Thumb : i == 1 ? Index : i == 2 ? Middle : i == 3 ? Ring : Pinky; }
	float operator[](int32 i) const { return i == 0 ? Thumb : i == 1 ? Index : i == 2 ? Middle : i == 3 ? Ring : Pinky; }
};

/**
 * The player's visible hand: a skinned hand mesh whose fingers are posed procedurally, so it needs no animation
 * assets. Empty-handed, the fingers follow the controller (trigger curls the index finger, grip curls the other three,
 * resting the thumb on the face buttons or stick lowers it). Holding something, the hand blends to that grip's pose
 * (EFrontiersHandPose: fist, musket wrist with the finger on the trigger, forestock cradle, pinch, point, climb).
 * Blends are eased so grabs read as a hand closing, not a snap.
 *
 * Works with any hand rig whose finger bones follow "<finger>_0<n>_<side>" (UE5 mannequin / VR Template hands:
 * thumb_01_r ... pinky_03_r). CurlAxis is the bone-local axis fingers bend about; flip CurlSign if they bend backward.
 * If no mesh is assigned, the component hides itself and the placeholder hand stays.
 */
UCLASS(ClassGroup = (Frontiers), meta = (BlueprintSpawnableComponent))
class FRONTIERS1650_API UFrontiersHandVisualComponent : public UPoseableMeshComponent
{
	GENERATED_BODY()

public:
	UFrontiersHandVisualComponent();

	/** The hand this mesh shows. Found on the parent chain if left empty. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand")
	TObjectPtr<UFrontiersHandComponent> SourceHand;

	/** Finger bone names: <Finger>_0<1..3><Suffix>. Suffix defaults to _l / _r from the source hand. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FString BoneSuffix;

	/** Other rigs (0.3.30, PolyOne hands): a name format instead, with {Finger} = Thumb/Index/Middle/Ring/Pinky and
	 *  {N} = 1..3, e.g. "J_Right_Hand{Finger}{N}". Empty: the <finger>_0<n><suffix> rule above. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FString BoneNameFormat;

	/** A mesh that carries both hands: the bone (and its children) of the other hand to hide on this component. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FName HideBone;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FVector CurlAxis = FVector(0.f, 0.f, 1.f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FVector ThumbCurlAxis = FVector(0.f, 0.f, 1.f);

	/** +1 / -1: mirror for the other hand if its rig is mirrored. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	float CurlSign = 1.f;

	/** Bend of the three joints at full curl (degrees): knuckle, middle, tip. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FVector FingerMaxDegrees = FVector(70.f, 95.f, 65.f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Rig")
	FVector ThumbMaxDegrees = FVector(25.f, 35.f, 45.f);

	/** How fast fingers reach a new pose (1/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand")
	float BlendSpeed = 16.f;

	/** Held poses, by grip pose. Tweak per rig in the Blueprint. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hand|Poses")
	TMap<EFrontiersHandPose, FFrontiersFingerCurls> HeldPoses;

	/** Set by the player each frame from capacitive touch (thumb resting on stick or face buttons). */
	UPROPERTY(Transient, BlueprintReadWrite, Category = "Hand")
	bool bThumbDown = false;

	UFUNCTION(BlueprintPure, Category = "Hand")
	FFrontiersFingerCurls GetCurrentCurls() const { return Current; }

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void BeginPlay() override;

private:
	void CacheBones();
	FFrontiersFingerCurls ComputeTarget() const;

	FFrontiersFingerCurls Current;
	/** [finger][joint] bone index in the poseable mesh, INDEX_NONE if missing. */
	int32 BoneIdx[5][3];
	FQuat RefRot[5][3];
	bool bBonesCached = false;
};
