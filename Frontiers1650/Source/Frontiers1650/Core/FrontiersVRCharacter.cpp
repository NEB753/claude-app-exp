#include "Core/FrontiersVRCharacter.h"
#include "Weapons/FrontiersFirearm.h"
#include "Frontiers1650.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Interaction/FrontiersHandVisualComponent.h"
#include "UI/FrontiersSettings.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/HolsterComponent.h"
#include "Interaction/FrontiersInteractable.h"
#include "Inventory/InventoryComponent.h"
#include "Inventory/InventorySlotZone.h"
#include "Inventory/FrontiersItemTypes.h"
#include "Survival/SurvivalComponent.h"
#include "Construction/ConstructionComponent.h"
#include "Audio/FrontiersFootstepComponent.h"
#include "Save/FrontiersSaveSubsystem.h"
#include "Core/FrontiersGameMode.h"
#include "UI/FrontiersMenuActor.h"
#include "UI/FrontiersMenuWidget.h"

#include "Camera/CameraComponent.h"
#include "Components/WidgetComponent.h"
#include "Sound/SoundBase.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "MotionControllerComponent.h"
#include "HeadMountedDisplayFunctionLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "InputAction.h"
#include "InputModifiers.h"
#include "UObject/ConstructorHelpers.h"
#include "TimerManager.h"
#include "Engine/LocalPlayer.h"
#include "Components/WidgetInteractionComponent.h"
#include "Kismet/KismetSystemLibrary.h"

namespace
{
	const FName KeyName_LStick(TEXT("OculusTouch_Left_Thumbstick_2D"));
	const FName KeyName_RStick(TEXT("OculusTouch_Right_Thumbstick_2D"));
	const FName KeyName_LGrip(TEXT("OculusTouch_Left_Grip_Axis"));
	const FName KeyName_RGrip(TEXT("OculusTouch_Right_Grip_Axis"));
	const FName KeyName_LTrigger(TEXT("OculusTouch_Left_Trigger_Axis"));
	const FName KeyName_RTrigger(TEXT("OculusTouch_Right_Trigger_Axis"));
	const FName KeyName_X(TEXT("OculusTouch_Left_X_Click"));
	const FName KeyName_Y(TEXT("OculusTouch_Left_Y_Click"));
	const FName KeyName_A(TEXT("OculusTouch_Right_A_Click"));
	const FName KeyName_B(TEXT("OculusTouch_Right_B_Click"));
	const FName KeyName_LStickClick(TEXT("OculusTouch_Left_Thumbstick_Click"));
	const FName KeyName_Menu(TEXT("OculusTouch_Left_Menu_Click"));
	// Capacitive touch: thumb resting on the stick or face buttons lowers the hand model's thumb.
	const FName KeyName_LThumbTouch[] = { TEXT("OculusTouch_Left_Thumbstick_Touch"), TEXT("OculusTouch_Left_X_Touch"), TEXT("OculusTouch_Left_Y_Touch") };
	const FName KeyName_RThumbTouch[] = { TEXT("OculusTouch_Right_Thumbstick_Touch"), TEXT("OculusTouch_Right_A_Touch"), TEXT("OculusTouch_Right_B_Touch") };

	UInputAction* MakeAction(UObject* Outer, const TCHAR* Name, EInputActionValueType Type, bool bWhenPaused = false)
	{
		UInputAction* A = NewObject<UInputAction>(Outer, FName(Name));
		A->ValueType = Type;
		// Menu-related actions must still fire while the menu has the game paused.
		A->bTriggerWhenPaused = bWhenPaused;
		return A;
	}
}

AFrontiersVRCharacter::AFrontiersVRCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	bUseControllerRotationYaw = false;
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;

	GetCapsuleComponent()->InitCapsuleSize(22.f, 88.f);
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = WalkSpeed;
	Move->bOrientRotationToMovement = false;
	Move->BrakingDecelerationWalking = 2500.f; // stop crisply: comfort
	Move->GroundFriction = 10.f;
	Move->MaxStepHeight = 35.f;
	Move->JumpZVelocity = 330.f;   // ~55 cm hop (default 420 gave 90 cm)
	Move->SetWalkableFloorAngle(46.f);
	Move->MaxFlySpeed = 400.f;
	Move->BrakingDecelerationFlying = 4000.f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereMesh(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	VROrigin = CreateDefaultSubobject<USceneComponent>(TEXT("VROrigin"));
	VROrigin->SetupAttachment(GetCapsuleComponent());
	VROrigin->SetRelativeLocation(FVector(0.f, 0.f, -88.f));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(VROrigin);
	Camera->bLockToHmd = true;

	MouthZone = CreateDefaultSubobject<USphereComponent>(TEXT("MouthZone"));
	MouthZone->SetupAttachment(Camera);
	MouthZone->SetRelativeLocation(FVector(6.f, 0.f, -10.f));
	MouthZone->InitSphereRadius(10.f);
	MouthZone->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	auto MakeController = [this](const TCHAR* Name, FName Source) -> UMotionControllerComponent*
	{
		UMotionControllerComponent* MC = CreateDefaultSubobject<UMotionControllerComponent>(Name);
		MC->SetupAttachment(VROrigin);
		MC->MotionSource = Source;
		return MC;
	};
	LeftController = MakeController(TEXT("LeftController"), FName(TEXT("Left")));
	RightController = MakeController(TEXT("RightController"), FName(TEXT("Right")));
	LeftAim = MakeController(TEXT("LeftAim"), FName(TEXT("LeftAim")));
	RightAim = MakeController(TEXT("RightAim"), FName(TEXT("RightAim")));

	auto MakeHand = [this](const TCHAR* Name, UMotionControllerComponent* Parent, EFrontiersHand Which) -> UFrontiersHandComponent*
	{
		UFrontiersHandComponent* H = CreateDefaultSubobject<UFrontiersHandComponent>(Name);
		H->SetupAttachment(Parent);
		H->Hand = Which;
		// Palm centre is a little forward of and below the OpenXR grip pose origin.
		H->SetRelativeLocation(FVector(2.f, 0.f, -2.f));
		return H;
	};
	LeftHand = MakeHand(TEXT("LeftHand"), LeftController, EFrontiersHand::Left);
	RightHand = MakeHand(TEXT("RightHand"), RightController, EFrontiersHand::Right);

	auto MakeHandMesh = [&](const TCHAR* Name, USceneComponent* Parent) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* M = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(Parent);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->CastShadow = false;
		if (SphereMesh.Succeeded()) M->SetStaticMesh(SphereMesh.Object);
		M->SetRelativeScale3D(FVector(0.09f, 0.05f, 0.09f));
		return M;
	};
	LeftHandMesh = MakeHandMesh(TEXT("LeftHandMesh"), LeftHand);
	RightHandMesh = MakeHandMesh(TEXT("RightHandMesh"), RightHand);

	LeftHandVisual = CreateDefaultSubobject<UFrontiersHandVisualComponent>(TEXT("LeftHandVisual"));
	LeftHandVisual->SetupAttachment(LeftHand);
	LeftHandVisual->SourceHand = LeftHand;
	RightHandVisual = CreateDefaultSubobject<UFrontiersHandVisualComponent>(TEXT("RightHandVisual"));
	RightHandVisual->SetupAttachment(RightHand);
	RightHandVisual->SourceHand = RightHand;

	auto MakePalmSensor = [&](const TCHAR* Name, USceneComponent* Parent) -> USphereComponent*
	{
		USphereComponent* S = CreateDefaultSubobject<USphereComponent>(Name);
		S->SetupAttachment(Parent);
		S->InitSphereRadius(5.f);
		S->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
		S->SetGenerateOverlapEvents(true);
		S->SetCanEverAffectNavigation(false);
		return S;
	};
	LeftPalmSensor = MakePalmSensor(TEXT("LeftPalmSensor"), LeftHand);
	RightPalmSensor = MakePalmSensor(TEXT("RightPalmSensor"), RightHand);

	WristReadout = CreateDefaultSubobject<UTextRenderComponent>(TEXT("WristReadout"));
	WristReadout->SetupAttachment(LeftController);
	WristReadout->SetRelativeLocation(FVector(-6.f, 4.f, 4.f));
	WristReadout->SetRelativeRotation(FRotator(60.f, 180.f, 0.f));
	WristReadout->SetWorldSize(1.1f);
	WristReadout->SetHorizontalAlignment(EHTA_Center);
	WristReadout->SetTextRenderColor(FColor(235, 220, 180));
	WristReadout->SetCastShadow(false);

	HeldHint = CreateDefaultSubobject<UTextRenderComponent>(TEXT("HeldHint"));
	HeldHint->SetupAttachment(VROrigin);
	HeldHint->SetUsingAbsoluteLocation(true);
	HeldHint->SetUsingAbsoluteRotation(true);
	HeldHint->SetWorldSize(1.7f);
	HeldHint->SetHorizontalAlignment(EHTA_Center);
	HeldHint->SetVerticalAlignment(EVRTA_TextBottom);
	HeldHint->SetTextRenderColor(FColor(245, 228, 185));
	HeldHint->SetCastShadow(false);
	HeldHint->SetVisibility(false);

	TeleportMarker = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TeleportMarker"));
	TeleportMarker->SetupAttachment(GetCapsuleComponent());
	TeleportMarker->SetUsingAbsoluteLocation(true);
	TeleportMarker->SetUsingAbsoluteRotation(true);
	TeleportMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TeleportMarker->CastShadow = false;
	if (CylMesh.Succeeded()) TeleportMarker->SetStaticMesh(CylMesh.Object);
	TeleportMarker->SetWorldScale3D(FVector(0.5f, 0.5f, 0.02f));
	TeleportMarker->SetVisibility(false);

	// Controllers keep tracking while the menu pauses the game, so the laser can still aim.
	LeftController->PrimaryComponentTick.bTickEvenWhenPaused = true;
	RightController->PrimaryComponentTick.bTickEvenWhenPaused = true;

	MenuPointer = CreateDefaultSubobject<UWidgetInteractionComponent>(TEXT("MenuPointer"));
	MenuPointer->SetupAttachment(RightController);
	MenuPointer->InteractionDistance = 600.f;
	MenuPointer->InteractionSource = EWidgetInteractionSource::World;
	MenuPointer->bShowDebug = false;
	MenuPointer->PrimaryComponentTick.bTickEvenWhenPaused = true;

	MenuBeam = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MenuBeam"));
	MenuBeam->SetupAttachment(MenuPointer);
	MenuBeam->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MenuBeam->CastShadow = false;
	if (CylMesh.Succeeded()) MenuBeam->SetStaticMesh(CylMesh.Object);
	MenuBeam->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f)); // cylinder's Z axis along the pointer's X
	MenuBeam->SetRelativeScale3D(FVector(0.004f, 0.004f, 0.4f));
	MenuBeam->SetVisibility(false);

	BodyRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BodyRoot"));
	BodyRoot->SetupAttachment(VROrigin);
	BodyRoot->SetUsingAbsoluteRotation(true);

	// neb 2026-11-30: "a clear and visible body". Art from SourceArt/Body (gen_body.py), imported by import_body.py.
	BodyMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BodyMesh"));
	BodyMesh->SetupAttachment(BodyRoot);
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BodyMesh->SetCastShadow(false);		// a floating torso's shadow without legs reads wrong
	BodyMesh->SetGenerateOverlapEvents(false);
	{
		static ConstructorHelpers::FObjectFinder<UStaticMesh> TorsoMesh(TEXT("/Game/Art/Body/SM_Body_Torso.SM_Body_Torso"));
		if (TorsoMesh.Succeeded()) BodyMesh->SetStaticMesh(TorsoMesh.Object);
	}

	HolsterHipLeft = CreateDefaultSubobject<UHolsterComponent>(TEXT("HolsterHipLeft"));
	HolsterHipLeft->SetupAttachment(BodyRoot);
	HolsterHipLeft->SetRelativeLocation(FVector(5.f, -22.f, 0.f));
	HolsterHipLeft->SetRelativeRotation(FRotator(-70.f, 0.f, 0.f));

	HolsterHipRight = CreateDefaultSubobject<UHolsterComponent>(TEXT("HolsterHipRight"));
	HolsterHipRight->SetupAttachment(BodyRoot);
	HolsterHipRight->SetRelativeLocation(FVector(5.f, 22.f, 0.f));
	HolsterHipRight->SetRelativeRotation(FRotator(-70.f, 0.f, 0.f));

	HolsterBack = CreateDefaultSubobject<UHolsterComponent>(TEXT("HolsterBack"));
	HolsterBack->SetupAttachment(BodyRoot);
	HolsterBack->SetRelativeLocation(FVector(-18.f, 15.f, 55.f));
	HolsterBack->SetRelativeRotation(FRotator(-60.f, 0.f, 20.f));
	HolsterBack->SnapRadius = 30.f;
	HolsterBack->AcceptedTags.Add(FName(TEXT("LongGun")));

	Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));
	Survival = CreateDefaultSubobject<USurvivalComponent>(TEXT("Survival"));
	Footsteps = CreateDefaultSubobject<UFrontiersFootstepComponent>(TEXT("Footsteps"));
	Construction = CreateDefaultSubobject<UConstructionComponent>(TEXT("Construction"));

	SatchelZone = CreateDefaultSubobject<UInventorySlotZone>(TEXT("SatchelZone"));
	SatchelZone->SetupAttachment(BodyRoot);
	SatchelZone->SetRelativeLocation(FVector(-12.f, -20.f, -5.f));
	SatchelZone->SetSphereRadius(16.f);

	BandolierZone = CreateDefaultSubobject<UInventorySlotZone>(TEXT("BandolierZone"));
	BandolierZone->SetupAttachment(BodyRoot);
	BandolierZone->SetRelativeLocation(FVector(14.f, -6.f, 38.f));
	BandolierZone->SetSphereRadius(12.f);
	BandolierZone->AllowedItems.Add(FrontiersItems::PowderCharge);

	ShotBagZone = CreateDefaultSubobject<UInventorySlotZone>(TEXT("ShotBagZone"));
	ShotBagZone->SetupAttachment(BodyRoot);
	ShotBagZone->SetRelativeLocation(FVector(10.f, 24.f, 5.f));
	ShotBagZone->SetSphereRadius(10.f);
	ShotBagZone->AllowedItems.Add(FrontiersItems::MusketBall);
}

void AFrontiersVRCharacter::BeginPlay()
{
	Super::BeginPlay();

	LeftHand->OtherHand = RightHand;
	RightHand->OtherHand = LeftHand;
	SatchelZone->Inventory = Inventory;
	BandolierZone->Inventory = Inventory;
	ShotBagZone->Inventory = Inventory;
	Construction->AimSource = RightAim;	// the pointing pose: the grip pose aims up at the sky (no ghost)

	// No gravity while the game mode's startup hold waits for the terrain collision (a pawn that moves in the first,
	// long frames after a cold load falls under the island before the ground exists).
	if (const AFrontiersGameMode* GM = GetWorld()->GetAuthGameMode<AFrontiersGameMode>())
	{
		if (GM->IsStartupHoldActive()) GetCharacterMovement()->DisableMovement();
	}

	UHeadMountedDisplayFunctionLibrary::SetTrackingOrigin(EHMDTrackingOrigin::LocalFloor);
	if (!UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled())
	{
		// Desktop fallback: no HMD lifts the camera off the floor-level VR origin, so stand it at eye height.
		Camera->SetRelativeLocation(FVector(0.f, 0.f, DesktopEyeHeight));
	}

	LeftPalmSensor->OnComponentBeginOverlap.AddDynamic(this, &AFrontiersVRCharacter::OnPalmOverlap);
	RightPalmSensor->OnComponentBeginOverlap.AddDynamic(this, &AFrontiersVRCharacter::OnPalmOverlap);
	Survival->OnDied.AddDynamic(this, &AFrontiersVRCharacter::OnSurvivalDied);

	AttachMenuPointer();
	MenuPointer->SetComponentTickEnabled(false);

	// Real hand meshes replace the placeholder spheres where the Blueprint assigned them.
	// 0.3.39: the placeholder hand spheres never show (they read as the "giant grey spheres attached to me" in neb's
	// sessions and in the self-test shots, where the hand visual's mesh wasn't set yet at BeginPlay).
	LeftHandMesh->SetVisibility(false);
	RightHandMesh->SetVisibility(false);
	LeftHandMesh->SetHiddenInGame(true);
	RightHandMesh->SetHiddenInGame(true);

	if (UFrontiersSettingsSubsystem* Settings = UFrontiersSettingsSubsystem::Get(this))
	{
		Settings->ApplyAll(GetWorld());
	}

	GetWorldTimerManager().SetTimer(ReadoutTimer, this, &AFrontiersVRCharacter::RefreshWristReadout, 0.25f, true);
	GetWorldTimerManager().SetTimer(MouthTimer, this, &AFrontiersVRCharacter::CheckMouth, 0.1f, true);
}

UFrontiersHandComponent* AFrontiersVRCharacter::GetHand(EFrontiersHand Which) const
{
	return Which == EFrontiersHand::Left ? LeftHand.Get() : RightHand.Get();
}

// ---------------------------------------------------------------------------------------------
// Input
// ---------------------------------------------------------------------------------------------

void AFrontiersVRCharacter::BuildDefaultInput()
{
	if (InputMapping) return;

	// 0.3.30: OpenXR builds its actions at session start from EnhancedInputDeveloperSettings.DefaultMappingContexts
	// (Config/DefaultInput.ini). A context built here at runtime is never seen by it, so in PCVR no controller input
	// arrived ("No mapping context provided in the OpenXR Input project settings"). Use the cooked assets
	// (/Game/Frontiers/Input, made by make_input_assets.py) when they exist; the runtime build below stays as a fallback.
	if (UInputMappingContext* Asset = LoadObject<UInputMappingContext>(nullptr, TEXT("/Game/Frontiers/Input/IMC_Frontiers_Default.IMC_Frontiers_Default")))
	{
		auto L = [](const TCHAR* N) { return LoadObject<UInputAction>(nullptr, *FString::Printf(TEXT("/Game/Frontiers/Input/%s.%s"), N, N)); };
		IA_LeftStick = L(TEXT("IA_LeftStick"));
		IA_RightStick = L(TEXT("IA_RightStick"));
		IA_GrabLeft = L(TEXT("IA_GrabLeft"));
		IA_GrabRight = L(TEXT("IA_GrabRight"));
		IA_TriggerLeft = L(TEXT("IA_TriggerLeft"));
		IA_TriggerRight = L(TEXT("IA_TriggerRight"));
		IA_PrimaryLeft = L(TEXT("IA_PrimaryLeft"));
		IA_PrimaryRight = L(TEXT("IA_PrimaryRight"));
		IA_Sprint = L(TEXT("IA_Sprint"));
		IA_BuildMode = L(TEXT("IA_BuildMode"));
		IA_QuickSave = L(TEXT("IA_QuickSave"));
		IA_QuickLoad = L(TEXT("IA_QuickLoad"));
		IA_Menu = L(TEXT("IA_Menu"));
		IA_Screenshot = L(TEXT("IA_Screenshot"));   // optional
		if (IA_LeftStick && IA_RightStick && IA_GrabLeft && IA_GrabRight && IA_TriggerLeft && IA_TriggerRight && IA_PrimaryLeft
			&& IA_PrimaryRight && IA_Sprint && IA_BuildMode && IA_QuickSave && IA_QuickLoad && IA_Menu)
		{
			IA_TriggerLeft->bTriggerWhenPaused = true;    // menu clicks and the menu button work in any state
			IA_TriggerRight->bTriggerWhenPaused = true;
			IA_Menu->bTriggerWhenPaused = true;
			InputMapping = Asset;
			DesktopMapping = NewObject<UInputMappingContext>(this, TEXT("IMC_Frontiers_Desktop"));
			AddDesktopKeys(DesktopMapping);
			UE_LOG(LogFrontiers, Log, TEXT("Input: asset mapping context %s (OpenXR-visible) + runtime desktop keys"), *Asset->GetPathName());
			return;
		}
		UE_LOG(LogFrontiers, Warning, TEXT("Input: IMC asset found but some IA_* assets are missing; building the input at runtime"));
	}

	InputMapping = NewObject<UInputMappingContext>(this, TEXT("IMC_Frontiers_Default"));
	IA_LeftStick = MakeAction(this, TEXT("IA_LeftStick"), EInputActionValueType::Axis2D);
	IA_RightStick = MakeAction(this, TEXT("IA_RightStick"), EInputActionValueType::Axis2D);
	IA_GrabLeft = MakeAction(this, TEXT("IA_GrabLeft"), EInputActionValueType::Boolean);
	IA_GrabRight = MakeAction(this, TEXT("IA_GrabRight"), EInputActionValueType::Boolean);
	IA_TriggerLeft = MakeAction(this, TEXT("IA_TriggerLeft"), EInputActionValueType::Boolean, true);
	IA_TriggerRight = MakeAction(this, TEXT("IA_TriggerRight"), EInputActionValueType::Boolean, true);
	IA_PrimaryLeft = MakeAction(this, TEXT("IA_PrimaryLeft"), EInputActionValueType::Boolean);
	IA_PrimaryRight = MakeAction(this, TEXT("IA_PrimaryRight"), EInputActionValueType::Boolean);
	IA_Sprint = MakeAction(this, TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	IA_BuildMode = MakeAction(this, TEXT("IA_BuildMode"), EInputActionValueType::Boolean);
	IA_QuickSave = MakeAction(this, TEXT("IA_QuickSave"), EInputActionValueType::Boolean);
	IA_QuickLoad = MakeAction(this, TEXT("IA_QuickLoad"), EInputActionValueType::Boolean);
	IA_Menu = MakeAction(this, TEXT("IA_Menu"), EInputActionValueType::Boolean, true);

	auto MapStick = [this](UInputAction* Action, const FName& KeyName)
	{
		FEnhancedActionKeyMapping& M = InputMapping->MapKey(Action, FKey(KeyName));
		UInputModifierDeadZone* DZ = NewObject<UInputModifierDeadZone>(InputMapping);
		DZ->LowerThreshold = 0.15f;
		M.Modifiers.Add(DZ);
	};
	MapStick(IA_LeftStick, KeyName_LStick);
	MapStick(IA_RightStick, KeyName_RStick);

	InputMapping->MapKey(IA_GrabLeft, FKey(KeyName_LGrip));
	InputMapping->MapKey(IA_GrabRight, FKey(KeyName_RGrip));
	InputMapping->MapKey(IA_TriggerLeft, FKey(KeyName_LTrigger));
	InputMapping->MapKey(IA_TriggerRight, FKey(KeyName_RTrigger));
	InputMapping->MapKey(IA_PrimaryLeft, FKey(KeyName_X));
	InputMapping->MapKey(IA_PrimaryRight, FKey(KeyName_A));
	InputMapping->MapKey(IA_BuildMode, FKey(KeyName_B));
	InputMapping->MapKey(IA_QuickSave, FKey(KeyName_Y));
	// The left Menu button opens the pause menu (quick load moved into it: "Load Last Save").
	InputMapping->MapKey(IA_Menu, FKey(KeyName_Menu));
	InputMapping->MapKey(IA_Sprint, FKey(KeyName_LStickClick));

	// Desktop fallback (no HMD): WASD move, Q/E turn, Shift sprint, F5/F9 save/load.
	AddDesktopKeys(InputMapping);
}

void AFrontiersVRCharacter::AddDesktopKeys(UInputMappingContext* Ctx)
{
	if (!Ctx) return;
	{
		FEnhancedActionKeyMapping& W = Ctx->MapKey(IA_LeftStick, EKeys::W);
		UInputModifierSwizzleAxis* Swz = NewObject<UInputModifierSwizzleAxis>(Ctx);
		Swz->Order = EInputAxisSwizzle::YXZ;
		W.Modifiers.Add(Swz);

		FEnhancedActionKeyMapping& S = Ctx->MapKey(IA_LeftStick, EKeys::S);
		UInputModifierSwizzleAxis* Swz2 = NewObject<UInputModifierSwizzleAxis>(Ctx);
		Swz2->Order = EInputAxisSwizzle::YXZ;
		S.Modifiers.Add(Swz2);
		S.Modifiers.Add(NewObject<UInputModifierNegate>(Ctx));

		Ctx->MapKey(IA_LeftStick, EKeys::D);
		FEnhancedActionKeyMapping& A = Ctx->MapKey(IA_LeftStick, EKeys::A);
		A.Modifiers.Add(NewObject<UInputModifierNegate>(Ctx));

		Ctx->MapKey(IA_RightStick, EKeys::E);
		FEnhancedActionKeyMapping& Q = Ctx->MapKey(IA_RightStick, EKeys::Q);
		Q.Modifiers.Add(NewObject<UInputModifierNegate>(Ctx));

		Ctx->MapKey(IA_Sprint, EKeys::LeftShift);
		Ctx->MapKey(IA_QuickSave, EKeys::F5);
		Ctx->MapKey(IA_QuickLoad, EKeys::F9);
		Ctx->MapKey(IA_Menu, EKeys::Tab);
		// Mouse click acts as the right trigger: clicks menu buttons when the cursor is shown.
		Ctx->MapKey(IA_TriggerRight, EKeys::LeftMouseButton);
	}
}

void AFrontiersVRCharacter::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();
	BuildDefaultInput();
	if (APlayerController* PC = Cast<APlayerController>(Controller))
	{
		if (UEnhancedInputLocalPlayerSubsystem* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Sub->AddMappingContext(InputMapping, 0);
			if (DesktopMapping)
			{
				Sub->AddMappingContext(DesktopMapping, 1);
			}
		}
	}
}

void AFrontiersVRCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	BuildDefaultInput();

	UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!EIC)
	{
		UE_LOG(LogFrontiers, Error, TEXT("Enhanced Input component missing; check DefaultInput.ini"));
		return;
	}

	// Playtest aid: log the first time each action fires, so a headset session's log shows which inputs arrive.
	for (UInputAction* A : { IA_LeftStick.Get(), IA_RightStick.Get(), IA_GrabLeft.Get(), IA_GrabRight.Get(), IA_TriggerLeft.Get(),
		IA_TriggerRight.Get(), IA_PrimaryLeft.Get(), IA_PrimaryRight.Get(), IA_Sprint.Get(), IA_BuildMode.Get(), IA_QuickSave.Get(),
		IA_Menu.Get() })
	{
		if (!A) continue;
		const FString N = A->GetName();
		EIC->BindActionValueLambda(A, ETriggerEvent::Started, [N](const FInputActionValue& V)
		{
			static TSet<FString> Seen;
			if (!Seen.Contains(N))
			{
				Seen.Add(N);
				UE_LOG(LogFrontiers, Log, TEXT("Input seen: %s (%s)"), *N, *V.ToString());
			}
		});
	}
	if (IA_Screenshot)
	{
		EIC->BindAction(IA_Screenshot, ETriggerEvent::Started, this, &AFrontiersVRCharacter::TakeScreenshot);
	}
	EIC->BindAction(IA_LeftStick, ETriggerEvent::Triggered, this, &AFrontiersVRCharacter::OnLeftStick);
	EIC->BindAction(IA_LeftStick, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::OnLeftStickReleased);
	EIC->BindAction(IA_RightStick, ETriggerEvent::Triggered, this, &AFrontiersVRCharacter::OnRightStick);
	EIC->BindAction(IA_RightStick, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::OnRightStickReleased);

	EIC->BindAction(IA_GrabLeft, ETriggerEvent::Started, this, &AFrontiersVRCharacter::GrabLeftStarted);
	EIC->BindAction(IA_GrabLeft, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::GrabLeftCompleted);
	EIC->BindAction(IA_GrabRight, ETriggerEvent::Started, this, &AFrontiersVRCharacter::GrabRightStarted);
	EIC->BindAction(IA_GrabRight, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::GrabRightCompleted);
	EIC->BindAction(IA_TriggerLeft, ETriggerEvent::Started, this, &AFrontiersVRCharacter::TriggerLeftStarted);
	EIC->BindAction(IA_TriggerLeft, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::TriggerLeftCompleted);
	EIC->BindAction(IA_TriggerRight, ETriggerEvent::Started, this, &AFrontiersVRCharacter::TriggerRightStarted);
	EIC->BindAction(IA_TriggerRight, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::TriggerRightCompleted);
	EIC->BindAction(IA_PrimaryLeft, ETriggerEvent::Started, this, &AFrontiersVRCharacter::PrimaryLeft);
	EIC->BindAction(IA_PrimaryRight, ETriggerEvent::Started, this, &AFrontiersVRCharacter::PrimaryRight);
	EIC->BindAction(IA_Sprint, ETriggerEvent::Started, this, &AFrontiersVRCharacter::SprintStarted);
	EIC->BindAction(IA_Sprint, ETriggerEvent::Completed, this, &AFrontiersVRCharacter::SprintCompleted);
	EIC->BindAction(IA_BuildMode, ETriggerEvent::Started, this, &AFrontiersVRCharacter::ToggleBuildMode);
	EIC->BindAction(IA_QuickSave, ETriggerEvent::Started, this, &AFrontiersVRCharacter::QuickSave);
	EIC->BindAction(IA_QuickLoad, ETriggerEvent::Started, this, &AFrontiersVRCharacter::QuickLoad);
	EIC->BindAction(IA_Menu, ETriggerEvent::Started, this, &AFrontiersVRCharacter::ToggleMenu);
}

void AFrontiersVRCharacter::OnLeftStick(const FInputActionValue& V)
{
	const FVector2D Axis = V.Get<FVector2D>();
	if (bLeftHanded) HandleTurnStick(Axis); else HandleMoveStick(Axis);
}

void AFrontiersVRCharacter::OnRightStick(const FInputActionValue& V)
{
	const FVector2D Axis = V.Get<FVector2D>();
	// Menu open: the right stick moves the highlight up/down the buttons (A or the trigger presses it).
	if (IsMenuOpen() && MenuActor->GetMenu() && MenuActor->GetMenu()->GetPage() != EFrontiersMenuPage::Message)
	{
		if (bMenuStickArmed && FMath::Abs(Axis.Y) > 0.7f)
		{
			bMenuStickArmed = false;
			MenuActor->GetMenu()->MoveFocus(Axis.Y > 0.f ? -1 : 1);
			HandleMenuHover();
		}
		else if (FMath::Abs(Axis.Y) < 0.3f)
		{
			bMenuStickArmed = true;
		}
		return;
	}
	if (bLeftHanded) HandleMoveStick(Axis); else HandleTurnStick(Axis);
}

void AFrontiersVRCharacter::OnLeftStickReleased(const FInputActionValue& V)
{
	if (bLeftHanded) EndTurnStick();
}

void AFrontiersVRCharacter::OnRightStickReleased(const FInputActionValue& V)
{
	bMenuStickArmed = true;
	if (!bLeftHanded) EndTurnStick();
}

void AFrontiersVRCharacter::HandleMoveStick(const FVector2D& Axis)
{
	if (bClimbingActive) return;
	// The game mode holds the pawn with DisableMovement (MOVE_None) until the title board is answered; if that flow
	// never re-enabled walking, the stick did nothing (neb, 2026-11-30: "I still can't move"). Once the startup hold
	// is over, the stick always walks.
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (Move->MovementMode == MOVE_None)
		{
			const AFrontiersGameMode* GM = GetWorld()->GetAuthGameMode<AFrontiersGameMode>();
			if (!GM || !GM->IsStartupHoldActive())
			{
				Move->SetMovementMode(MOVE_Walking);
				UE_LOG(LogFrontiers, Log, TEXT("Input: move stick found movement off (MOVE_None); walking re-enabled"));
			}
		}
	}
	FRotator Basis;
	if (MoveOrientation == EFrontiersMoveOrientation::Hand)
	{
		const UMotionControllerComponent* MC = bLeftHanded ? RightController : LeftController;
		Basis = FRotator(0.f, MC->GetComponentRotation().Yaw, 0.f);
	}
	else
	{
		Basis = FRotator(0.f, Camera->GetComponentRotation().Yaw, 0.f);
	}
	AddMovementInput(Basis.Vector(), Axis.Y);
	AddMovementInput(FRotationMatrix(Basis).GetScaledAxis(EAxis::Y), Axis.X);
	// Playtest aid (neb: "I still can't move"): every 2 s while the stick is held, log what the movement component does.
	static double LastMoveLog = 0.0;
	const double T = FPlatformTime::Seconds();
	if (T - LastMoveLog > 2.0)
	{
		LastMoveLog = T;
		const UCharacterMovementComponent* M = GetCharacterMovement();
		UE_LOG(LogFrontiers, Log, TEXT("Move stick %s: mode %d, max speed %.0f, velocity %.0f cm/s, at %s, paused %d"),
			*Axis.ToString(), M ? (int32)M->MovementMode : -1, M ? M->GetMaxSpeed() : -1.f, GetVelocity().Size(),
			*GetActorLocation().ToCompactString(), GetWorld()->IsPaused());
	}
}

void AFrontiersVRCharacter::HandleTurnStick(const FVector2D& Axis)
{
	// Teleport: push the turn stick forward to aim, release to go.
	if (bTeleportEnabled && Axis.Y > 0.7f && FMath::Abs(Axis.X) < 0.5f)
	{
		bTeleportAiming = true;
		return;
	}

	if (TurnMode == EFrontiersTurnMode::Smooth)
	{
		AddActorWorldRotation(FRotator(0.f, Axis.X * SmoothTurnDegreesPerSecond * GetWorld()->GetDeltaSeconds(), 0.f));
		return;
	}

	if (bSnapTurnArmed && FMath::Abs(Axis.X) > 0.7f)
	{
		bSnapTurnArmed = false;
		AddActorWorldRotation(FRotator(0.f, FMath::Sign(Axis.X) * SnapTurnDegrees, 0.f));
	}
	else if (FMath::Abs(Axis.X) < 0.3f)
	{
		bSnapTurnArmed = true;
	}
}

void AFrontiersVRCharacter::EndTurnStick()
{
	bSnapTurnArmed = true;
	if (bTeleportAiming)
	{
		bTeleportAiming = false;
		TeleportMarker->SetVisibility(false);
		if (bTeleportValid)
		{
			TeleportPlayerTo(TeleportTarget, 0.f, false);
		}
	}
}

void AFrontiersVRCharacter::GrabLeftStarted(const FInputActionValue& V) { LeftHand->TryGrab(); }
void AFrontiersVRCharacter::GrabLeftCompleted(const FInputActionValue& V) { LeftHand->Release(true); }
void AFrontiersVRCharacter::GrabRightStarted(const FInputActionValue& V) { RightHand->TryGrab(); }
void AFrontiersVRCharacter::GrabRightCompleted(const FInputActionValue& V) { RightHand->Release(true); }
void AFrontiersVRCharacter::TriggerLeftStarted(const FInputActionValue& V) { if (!MenuPointerPress(true)) HandTrigger(LeftHand, true); }
void AFrontiersVRCharacter::TriggerLeftCompleted(const FInputActionValue& V) { if (!MenuPointerPress(false)) HandTrigger(LeftHand, false); }
void AFrontiersVRCharacter::TriggerRightStarted(const FInputActionValue& V) { if (!MenuPointerPress(true)) HandTrigger(RightHand, true); }
void AFrontiersVRCharacter::TriggerRightCompleted(const FInputActionValue& V) { if (!MenuPointerPress(false)) HandTrigger(RightHand, false); }
void AFrontiersVRCharacter::PrimaryLeft(const FInputActionValue& V)
{
	if (IsMenuOpen() && MenuActor->GetMenu() && MenuActor->GetMenu()->GetPage() == EFrontiersMenuPage::Start)
	{
		HandleMenuCommand(FrontiersMenuCommands::Continue);   // X on the title board = Continue
		return;
	}
	LeftHand->PrimaryButtonPressed();
}
void AFrontiersVRCharacter::PrimaryRight(const FInputActionValue& V)
{
	if (IsMenuOpen() && MenuActor->GetMenu() && MenuActor->GetMenu()->ActivateFocused())
	{
		return;   // A presses the button the right stick highlighted
	}
	if (IsMenuOpen() && MenuActor->GetMenu() && MenuActor->GetMenu()->GetPage() == EFrontiersMenuPage::Start)
	{
		HandleMenuCommand(FrontiersMenuCommands::Continue);   // A on the title board = Continue
		return;
	}
	// In build mode an empty right hand's A picks the next structure (palisade, woodpile, drying rack, workbench...).
	if (!RightHand->GetHeldActor() && Construction->IsBuildMode())
	{
		Construction->CycleSelection();
		RightHand->PlayHaptic(0.3f, 0.04f);
		return;
	}
	// 0.3.36 (neb): A jumps when the right hand is empty; with something in it, A does that item's action (cock,
	// pan cover...).
	if (!RightHand->GetHeldActor())
	{
		Jump();
		UE_LOG(LogFrontiers, Log, TEXT("Jump (A)"));
		return;
	}
	RightHand->PrimaryButtonPressed();
}

void AFrontiersVRCharacter::HandTrigger(UFrontiersHandComponent* Hand, bool bPressed)
{
	// An empty dominant hand drives the construction tool while build mode is on.
	const UFrontiersHandComponent* Dominant = bLeftHanded ? LeftHand : RightHand;
	if (Hand == Dominant && !Hand->GetHeldActor() && Construction->IsBuildMode())
	{
		if (bPressed) Construction->HandleTrigger(Inventory);
		return;
	}
	if (bPressed) Hand->TriggerPressed(); else Hand->TriggerReleased();
}

void AFrontiersVRCharacter::SprintStarted(const FInputActionValue& V)
{
	// Left thumbstick click (or Left Shift): toggles running, or runs while held when bSprintToggle is off.
	bSprintHeld = bSprintToggle ? !bSprintHeld : true;
	SprintIdleTime = 0.f;
	bSprintMovedSinceToggle = false;
	if (LeftHand) LeftHand->PlayHaptic(bSprintHeld ? 0.25f : 0.12f, 0.04f);
}

void AFrontiersVRCharacter::SprintCompleted(const FInputActionValue& V)
{
	if (!bSprintToggle) bSprintHeld = false;
}

void AFrontiersVRCharacter::ToggleBuildMode(const FInputActionValue& V)
{
	Construction->AimSource = bLeftHanded ? LeftAim : RightAim;
	Construction->SetBuildMode(!Construction->IsBuildMode());
}

void AFrontiersVRCharacter::QuickSave(const FInputActionValue& V)
{
	if (UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this))
	{
		const bool bOk = Save->SaveToSlot(UFrontiersSaveSubsystem::QuickSlot);
		LeftHand->PlayHaptic(bOk ? 0.5f : 0.1f, 0.1f);
	}
}

void AFrontiersVRCharacter::QuickLoad(const FInputActionValue& V)
{
	if (UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this))
	{
		Save->LoadFromSlot(UFrontiersSaveSubsystem::QuickSlot);
	}
}

// ---------------------------------------------------------------------------------------------
// Per-frame
// ---------------------------------------------------------------------------------------------

void AFrontiersVRCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	FollowHMD();
	UpdateClimbing();
	UpdateBody();
	PlaceHeldHint();
	if (bTeleportAiming) UpdateTeleportAim();

	// Sprint gating through stamina.
	const bool bMoving = GetVelocity().Size2D() > 50.f;
	if (bSprintToggle && bSprintHeld)
	{
		// A toggled run ends when the player stops (stick released) or runs out of stamina.
		// Clicking the stick before pushing it is fine: the idle clock only starts once running has begun (or after 2 s).
		bSprintMovedSinceToggle |= bMoving;
		SprintIdleTime = bMoving ? 0.f : SprintIdleTime + DeltaSeconds;
		const float Allowed = bSprintMovedSinceToggle ? SprintAutoStopSeconds : 2.f;
		if (SprintIdleTime > Allowed || !Survival->CanSprint())
		{
			bSprintHeld = false;
			SprintIdleTime = 0.f;
		}
	}
	const bool bSprinting = bSprintHeld && bMoving && Survival->CanSprint();
	Survival->SetSprinting(bSprinting);
	GetCharacterMovement()->MaxWalkSpeed = bSprinting ? SprintSpeed : WalkSpeed;

	// Feed analog curl to hands for empty-hand poses.
	if (const APlayerController* PC = Cast<APlayerController>(Controller))
	{
		LeftHand->GripAxis = PC->GetInputAnalogKeyState(FKey(KeyName_LGrip));
		RightHand->GripAxis = PC->GetInputAnalogKeyState(FKey(KeyName_RGrip));
		LeftHand->TriggerAxis = PC->GetInputAnalogKeyState(FKey(KeyName_LTrigger));
		RightHand->TriggerAxis = PC->GetInputAnalogKeyState(FKey(KeyName_RTrigger));
		auto AnyDown = [PC](const FName (&Keys)[3])
		{
			for (const FName& K : Keys) { if (PC->IsInputKeyDown(FKey(K))) return true; }
			return false;
		};
		LeftHandVisual->bThumbDown = AnyDown(KeyName_LThumbTouch);
		RightHandVisual->bThumbDown = AnyDown(KeyName_RThumbTouch);
	}
}

void AFrontiersVRCharacter::FollowHMD()
{
	// Keep the capsule under the head: move the actor by the head's floor-plane offset, then pull the origin back.
	const FVector Before = GetActorLocation();
	FVector Delta = Camera->GetComponentLocation() - Before;
	Delta.Z = 0.f;
	if (Delta.SizeSquared() < 1.f) return;

	AddActorWorldOffset(Delta, true);
	const FVector Moved = GetActorLocation() - Before;
	VROrigin->AddWorldOffset(-Moved);
}

void AFrontiersVRCharacter::UpdateClimbing()
{
	FVector Pull = FVector::ZeroVector;
	int32 N = 0;
	for (UFrontiersHandComponent* H : { LeftHand.Get(), RightHand.Get() })
	{
		if (H && H->IsClimbing())
		{
			Pull += H->GetClimbAnchor() - H->GetComponentLocation();
			++N;
		}
	}

	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (N > 0)
	{
		if (!bClimbingActive)
		{
			bClimbingActive = true;
			Move->SetMovementMode(MOVE_Flying);
			Move->StopMovementImmediately();
		}
		AddActorWorldOffset(Pull / N, true);
	}
	else if (bClimbingActive)
	{
		bClimbingActive = false;
		Move->SetMovementMode(MOVE_Falling);
		// Small fling from the last hand motion so letting go at the top feels natural.
		const FVector Fling = -(LeftHand->GetHandVelocity() + RightHand->GetHandVelocity()) * 0.25f;
		LaunchCharacter(Fling.GetClampedToMaxSize(300.f), true, true);
	}
}

void AFrontiersVRCharacter::UpdateBody()
{
	// Waist ~60 cm below the eyes. The body follows head yaw only past BodyYawSlack (so looking over a shoulder doesn't
	// swing the chest), and eases back toward the head while walking or after a snap turn.
	const FVector Head = Camera->GetComponentLocation();
	const float HeadYaw = Camera->GetComponentRotation().Yaw;
	if (!bBodyYawSet) { BodyYaw = HeadYaw; bBodyYawSet = true; }
	float Delta = FMath::FindDeltaAngleDegrees(BodyYaw, HeadYaw);
	if (FMath::Abs(Delta) > BodyYawSlack)
	{
		BodyYaw += Delta - FMath::Sign(Delta) * BodyYawSlack;
		Delta = FMath::Sign(Delta) * BodyYawSlack;
	}
	if (GetVelocity().Size2D() > 20.f)
	{
		BodyYaw += Delta * FMath::Min(1.f, GetWorld()->GetDeltaSeconds() * 4.f);
	}
	// Push the waist back a little so the chest sits under the chin, not under the eyes.
	const FRotator BodyRot(0.f, BodyYaw, 0.f);
	BodyRoot->SetWorldLocation(Head - FVector(0.f, 0.f, 60.f) - BodyRot.Vector() * 6.f);
	BodyRoot->SetWorldRotation(BodyRot);
}

void AFrontiersVRCharacter::UpdateTeleportAim()
{
	const UMotionControllerComponent* MC = bLeftHanded ? LeftController : RightController;
	FPredictProjectilePathParams Params(4.f, MC->GetComponentLocation(), MC->GetForwardVector() * 900.f, 2.f, ECC_Visibility, this);
	FPredictProjectilePathResult Result;
	bTeleportValid = false;
	if (UGameplayStatics::PredictProjectilePath(this, Params, Result) && Result.HitResult.bBlockingHit)
	{
		bTeleportValid = Result.HitResult.ImpactNormal.Z > 0.7f;
		TeleportTarget = Result.HitResult.ImpactPoint;
	}
	TeleportMarker->SetVisibility(bTeleportValid);
	if (bTeleportValid) TeleportMarker->SetWorldLocation(TeleportTarget);
}

void AFrontiersVRCharacter::TeleportPlayerTo(const FVector& FloorLocation, float YawDegrees, bool bUseYaw)
{
	if (APlayerController* PC = Cast<APlayerController>(Controller))
	{
		if (PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, 0.25f, FLinearColor::Black, false, false);
		}
	}
	// Head offset from the capsule is ~0 after FollowHMD, so placing the capsule is enough.
	const FVector Dest = FloorLocation + FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.f);
	const FRotator Rot = bUseYaw ? FRotator(0.f, YawDegrees, 0.f) : GetActorRotation();
	TeleportTo(Dest, Rot, false, true);
}

void AFrontiersVRCharacter::RefreshWristReadout()
{
	FString Text = Survival->Describe();
	if (Construction->IsBuildMode())
	{
		Text += TEXT("\n[BUILD] ") + Construction->Describe(Inventory);
	}
	AActor* HintActor = nullptr;
	FString HintText;
	for (UFrontiersHandComponent* H : { LeftHand.Get(), RightHand.Get() })
	{
		AActor* Held = H->GetHeldActor();
		if (Held && Held->Implements<UFrontiersInteractable>())
		{
			const FString Hint = IFrontiersInteractable::Execute_GetInteractionHint(Held);
			if (Hint.IsEmpty()) continue;
			Text += TEXT("\n") + Hint;
			// The floating hint follows the musket when one is held (its drill), else the newest thing in hand.
			if (!HintActor || Held->IsA<AFrontiersFirearm>()) { HintActor = Held; HintText = Hint; }
		}
	}
	WristReadout->SetText(FText::FromString(Text));
	HintTarget = HintActor;
	HeldHint->SetText(FText::FromString(HintText));
	HeldHint->SetVisibility(HintActor != nullptr);
	if (HintActor) PlaceHeldHint();
}

void AFrontiersVRCharacter::PlaceHeldHint()
{
	AActor* A = HintTarget.Get();
	if (!A || !HeldHint->IsVisible()) return;
	FVector Anchor = A->GetActorLocation();
	if (const AFrontiersFirearm* Gun = Cast<AFrontiersFirearm>(A)) Anchor = Gun->PanZone->GetComponentLocation();
	const FVector Eye = Camera->GetComponentLocation();
	FVector Loc = Anchor + FVector(0.f, 0.f, 11.f);
	Loc += (Eye - Loc).GetSafeNormal() * 4.f;
	HeldHint->SetWorldLocationAndRotation(Loc, FRotationMatrix::MakeFromX(Eye - Loc).Rotator());
}

void AFrontiersVRCharacter::CheckMouth()
{
	const FVector Mouth = MouthZone->GetComponentLocation();
	const float R = MouthZone->GetScaledSphereRadius();
	const float Now = GetWorld()->GetTimeSeconds();

	for (UFrontiersHandComponent* H : { LeftHand.Get(), RightHand.Get() })
	{
		if (FVector::Dist(H->GetComponentLocation(), Mouth) > R + 8.f) continue;

		AActor* Held = H->GetHeldActor();
		if (IFrontiersConsumable* C = Cast<IFrontiersConsumable>(Held))
		{
			if (C->CanConsume())
			{
				const bool bUsedUp = C->Consume(Survival);
				H->PlayHaptic(0.3f, 0.08f);
				if (bUsedUp)
				{
					UGrabbableComponent::ReleaseAll(Held);
					Held->Destroy();
				}
			}
			continue;
		}

		// Cupped hands: dipped in water in the last few seconds.
		float& WetTime = (H == LeftHand) ? LeftWetTime : RightWetTime;
		if (!Held && Now - WetTime < 4.f)
		{
			Survival->Drink(12.f);
			WetTime = -100.f;
			H->PlayHaptic(0.2f, 0.05f);
		}
	}
}

void AFrontiersVRCharacter::OnPalmOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (OtherActor && OtherActor->ActorHasTag(FrontiersTags::Water))
	{
		const float Now = GetWorld()->GetTimeSeconds();
		if (OverlappedComp == LeftPalmSensor) LeftWetTime = Now; else RightWetTime = Now;
	}
}

void AFrontiersVRCharacter::OnSurvivalDied()
{
	if (bRespawning) return;
	UE_LOG(LogFrontiers, Log, TEXT("Player died; respawning"));
	bRespawning = true;
	LeftHand->Release(false);
	RightHand->Release(false);
	CloseMenu();
	FadeView(0.f, 1.f, 1.2f, true);
	GetWorldTimerManager().SetTimer(RespawnTimer, this, &AFrontiersVRCharacter::FinishRespawn, 1.2f + RespawnBlackSeconds, false);
}

void AFrontiersVRCharacter::FinishRespawn()
{
	if (AActor* Start = UGameplayStatics::GetActorOfClass(this, APlayerStart::StaticClass()))
	{
		TeleportPlayerTo(Start->GetActorLocation() - FVector(0.f, 0.f, 90.f), Start->GetActorRotation().Yaw, true);
	}
	Survival->RestoreValues(60.f, 50.f, 50.f, 100.f, 80.f);
	bRespawning = false;
	FadeView(1.f, 0.f, 2.f, false);
	ShowTimedMessage(NSLOCTEXT("FrontiersMenu", "WakeTitle", "You come to"),
		NSLOCTEXT("FrontiersMenu", "WakeBody", "Weak and aching, beside the fire. Eat, drink and keep warm."), 6.f);
}

// ---------------------------------------------------------------------------------------------
// Menu and spawn flow
// ---------------------------------------------------------------------------------------------

void AFrontiersVRCharacter::AttachMenuPointer()
{
	const bool bHMD = UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled();
	USceneComponent* Parent = Camera.Get();
	if (bHMD) Parent = bLeftHanded ? LeftAim.Get() : RightAim.Get();
	MenuPointer->AttachToComponent(Parent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	// Desktop (no headset): click with the mouse cursor instead of a laser.
	// VR: Custom. The menu actor traces only its own board each frame and hands the hit to the pointer
	// (SetCustomHitResult), so the hands, palm sensors or anything else on the Visibility channel can't swallow the
	// laser (neb's PCVR test 2026-11-30: the laser showed but no button could be clicked).
	MenuPointer->InteractionSource = bHMD ? EWidgetInteractionSource::Custom : EWidgetInteractionSource::Mouse;
}

bool AFrontiersVRCharacter::IsMenuOpen() const
{
	return MenuActor && MenuActor->IsMenuVisible();
}

void AFrontiersVRCharacter::OpenMenu(EFrontiersMenuPage Page)
{
	UWorld* World = GetWorld();
	if (!World) return;
	if (!MenuActor)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		MenuActor = World->SpawnActor<AFrontiersMenuActor>(AFrontiersMenuActor::StaticClass(), FTransform::Identity, Params);
		if (!MenuActor) return;
	}
	GetWorldTimerManager().ClearTimer(MessageTimer);
	MenuActor->SetMenuVisible(true);
	MenuActor->PlaceInFrontOf(Camera->GetComponentLocation(), Camera->GetComponentRotation().Yaw);
	// 0.3.34: the start menu opens (and pauses the game) before the headset reports a pose, with the camera still at
	// the floor-level origin; a timer can't fix that because timers stop while paused, so the menu actor itself follows
	// the head each frame until it is 1 m up.
	if (UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled())
	{
		MenuActor->FollowHeadUntilTracked(Camera, VROrigin);
	}

	if (UFrontiersMenuWidget* Menu = MenuActor->GetMenu())
	{
		Menu->SetPlayer(this);
		Menu->OnCommand.BindUObject(this, &AFrontiersVRCharacter::HandleMenuCommand);
		Menu->OnHover.BindUObject(this, &AFrontiersVRCharacter::HandleMenuHover);
		Menu->ShowPage(Page);
	}
	if (Page == EFrontiersMenuPage::Start || Page == EFrontiersMenuPage::Pause)
	{
		MenuReturnPage = Page;
	}

	const bool bInteractive = Page != EFrontiersMenuPage::Message;
	const bool bHMD = UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled();
	AttachMenuPointer();
	MenuPointer->SetComponentTickEnabled(bInteractive);
	MenuBeam->SetVisibility(bInteractive && bHMD);
	MenuActor->SetPointer(bInteractive ? MenuPointer.Get() : nullptr, (bInteractive && bHMD) ? MenuBeam.Get() : nullptr);

	if (bInteractive)
	{
		APlayerController* PC = Cast<APlayerController>(Controller);
		// 0.3.34 (neb, PCVR: "could not move, could not toggle the menu"): in VR the menus no longer pause the game. A
		// paused world stopped movement, the finger animation and every input not flagged trigger-when-paused, so a
		// title menu whose pointer click didn't land left the player frozen. Desktop keeps the pause.
		if (!bMenuPaused && !bHMD)
		{
			// A camera fade doesn't advance while the game is paused: a menu opened mid-fade (the title screen right
			// after the startup hold, or any menu during the spawn fade-in) stayed black. Clear the fade first.
			if (PC && PC->PlayerCameraManager)
			{
				PC->PlayerCameraManager->StopCameraFade();
			}
			bMenuPaused = UGameplayStatics::SetGamePaused(this, true);
		}
		if (PC && !bHMD)
		{
			PC->bShowMouseCursor = true;
			FInputModeGameAndUI Mode;
			Mode.SetHideCursorDuringCapture(false);
			PC->SetInputMode(Mode);
		}
	}
}

void AFrontiersVRCharacter::CloseMenu()
{
	GetWorldTimerManager().ClearTimer(MessageTimer);
	if (MenuActor) MenuActor->SetMenuVisible(false);
	MenuPointer->SetComponentTickEnabled(false);
	MenuBeam->SetVisibility(false);
	if (bMenuPaused)
	{
		UGameplayStatics::SetGamePaused(this, false);
		bMenuPaused = false;
	}
	if (APlayerController* PC = Cast<APlayerController>(Controller))
	{
		if (PC->bShowMouseCursor)
		{
			PC->bShowMouseCursor = false;
			PC->SetInputMode(FInputModeGameOnly());
		}
	}
}

void AFrontiersVRCharacter::ShowStartMenu(bool bCanContinue)
{
	OpenMenu(EFrontiersMenuPage::Start);
	if (MenuActor)
	{
		if (UFrontiersMenuWidget* Menu = MenuActor->GetMenu())
		{
			Menu->SetCanContinue(bCanContinue);
		}
	}
}

void AFrontiersVRCharacter::ShowTimedMessage(const FText& Title, const FText& Body, float Seconds)
{
	// Never cover a menu the player is using.
	if (IsMenuOpen() && MenuActor->GetMenu() && MenuActor->GetMenu()->GetPage() != EFrontiersMenuPage::Message) return;

	OpenMenu(EFrontiersMenuPage::Message);
	if (MenuActor)
	{
		if (UFrontiersMenuWidget* Menu = MenuActor->GetMenu())
		{
			Menu->SetMessage(Title, Body);
		}
	}
	GetWorldTimerManager().SetTimer(MessageTimer, this, &AFrontiersVRCharacter::CloseMenu, FMath::Max(Seconds, 0.5f), false);
}

void AFrontiersVRCharacter::PlaySpawnSequence(bool bNewGame, float FadeSeconds)
{
	FadeView(1.f, 0.f, FadeSeconds, false);
	if (bNewGame)
	{
		ShowTimedMessage(NSLOCTEXT("FrontiersMenu", "IntroTitle", "Autumn, 1650"),
			NSLOCTEXT("FrontiersMenu", "IntroBody",
				"A clearing in the northern woods.\nKeep the fire fed, yourself fed, and your powder dry.\n\n"
				"Grip: take hold    Trigger: use\nB: build    Menu button: pause"), 9.f);
	}
	else
	{
		ShowTimedMessage(NSLOCTEXT("FrontiersMenu", "ContinueTitle", "Welcome back"), FText::GetEmpty(), 3.f);
	}
}

void AFrontiersVRCharacter::FadeView(float From, float To, float Seconds, bool bHold)
{
	if (APlayerController* PC = Cast<APlayerController>(Controller))
	{
		if (PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->StartCameraFade(From, To, Seconds, FLinearColor::Black, false, bHold);
		}
	}
}

void AFrontiersVRCharacter::ToggleMenu(const FInputActionValue& V)
{
	if (bRespawning) return;
	const UFrontiersMenuWidget* Menu = MenuActor ? MenuActor->GetMenu() : nullptr;
	if (IsMenuOpen() && Menu && Menu->GetPage() != EFrontiersMenuPage::Message)
	{
		// The title screen cannot be dismissed: pick Continue or New Game.
		// 0.3.34: in VR the menu button on the title board means Continue, so a missed laser click can't strand anyone.
		if (Menu->GetPage() == EFrontiersMenuPage::Start)
		{
			HandleMenuCommand(FrontiersMenuCommands::Continue);
			return;
		}
		if (Menu->GetPage() == EFrontiersMenuPage::Settings && MenuReturnPage == EFrontiersMenuPage::Start) return;
		CloseMenu();
		return;
	}
	OpenMenu(EFrontiersMenuPage::Pause);
}

bool AFrontiersVRCharacter::MenuPointerPress(bool bPressed)
{
	if (!IsMenuOpen()) return false;
	const UFrontiersMenuWidget* Menu = MenuActor->GetMenu();
	if (!Menu || Menu->GetPage() == EFrontiersMenuPage::Message) return false;
	if (bPressed) MenuPointer->PressPointerKey(EKeys::LeftMouseButton);
	else MenuPointer->ReleasePointerKey(EKeys::LeftMouseButton);
	if (bPressed)
	{
		// Playtest aid (neb: "I can't click anything"): what the laser is over when the trigger is pulled.
		const FHitResult& H = MenuPointer->GetLastHitResult();
		UE_LOG(LogFrontiers, Log, TEXT("Menu click: over widget %d, hovered component %s, hit %s at %.0f cm, pointer at %s dir %s"),
			MenuPointer->IsOverInteractableWidget(), MenuPointer->GetHoveredWidgetComponent() ? *MenuPointer->GetHoveredWidgetComponent()->GetName() : TEXT("none"),
			H.GetComponent() ? *H.GetComponent()->GetName() : TEXT("nothing"), H.Distance,
			*MenuPointer->GetComponentLocation().ToCompactString(), *MenuPointer->GetForwardVector().ToCompactString());
	}
	return true;
}

void AFrontiersVRCharacter::HandleMenuHover()
{
	GetHand(bLeftHanded ? EFrontiersHand::Left : EFrontiersHand::Right)->PlayHaptic(0.15f, 0.02f);
}

void AFrontiersVRCharacter::HandleMenuCommand(FName Command)
{
	namespace C = FrontiersMenuCommands;
	GetHand(bLeftHanded ? EFrontiersHand::Left : EFrontiersHand::Right)->PlayHaptic(0.4f, 0.05f);

	AFrontiersGameMode* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AFrontiersGameMode>() : nullptr;
	UFrontiersMenuWidget* Menu = MenuActor ? MenuActor->GetMenu() : nullptr;
	const EFrontiersMenuPage Page = Menu ? Menu->GetPage() : EFrontiersMenuPage::Pause;

	if (Command == C::Continue)
	{
		if (GM) GM->ContinueGame(); else CloseMenu();
	}
	else if (Command == C::NewGame)
	{
		if (Page == EFrontiersMenuPage::Start && GM) { GM->BeginNewGame(); }
		else if (GM) { CloseMenu(); FadeView(0.f, 1.f, 0.4f, true); GM->RestartAsNewGame(); }
	}
	else if (Command == C::Resume)
	{
		CloseMenu();
	}
	else if (Command == C::Save)
	{
		UFrontiersSaveSubsystem* Save = UFrontiersSaveSubsystem::Get(this);
		const bool bOk = Save && Save->SaveToSlot(UFrontiersSaveSubsystem::QuickSlot);
		CloseMenu();
		ShowTimedMessage(bOk ? NSLOCTEXT("FrontiersMenu", "Saved", "Game saved") : NSLOCTEXT("FrontiersMenu", "SaveFailed", "Could not save"), FText::GetEmpty(), 2.f);
	}
	else if (Command == C::Load)
	{
		CloseMenu();
		if (GM && GM->LoadLatestSave()) FadeView(1.f, 0.f, 1.f, false);
		else ShowTimedMessage(NSLOCTEXT("FrontiersMenu", "NoSave", "No saved game yet"), FText::GetEmpty(), 2.f);
	}
	else if (Command == C::Settings)
	{
		if (Menu) Menu->ShowPage(EFrontiersMenuPage::Settings);
	}
	else if (Command == C::Graphics)
	{
		if (Menu) Menu->ShowPage(EFrontiersMenuPage::Graphics);
	}
	else if (Command == C::World)
	{
		if (Menu) Menu->ShowPage(EFrontiersMenuPage::World);
	}
	else if (Command == C::RespawnAtCamp)
	{
		if (AActor* Start = UGameplayStatics::GetActorOfClass(this, APlayerStart::StaticClass()))
		{
			CloseMenu();
			FadeView(1.f, 0.f, 0.8f, false);
			TeleportPlayerTo(Start->GetActorLocation() - FVector(0.f, 0.f, 90.f), Start->GetActorRotation().Yaw, true);
		}
	}
	else if (Command.ToString().StartsWith(C::OptionPrefix))
	{
		if (UFrontiersSettingsSubsystem* Settings = UFrontiersSettingsSubsystem::Get(this))
		{
			Settings->Cycle(FName(*Command.ToString().RightChop(C::OptionPrefix.Len())), GetWorld());
		}
		if (Menu) Menu->RefreshSettingsLabels();
	}
	else if (Command.ToString().StartsWith(C::TravelPrefix))
	{
		const FName Place(*Command.ToString().RightChop(C::TravelPrefix.Len()));
		if (AActor* Target = UFrontiersSettingsSubsystem::FindWaypoint(GetWorld(), Place))
		{
			CloseMenu();
			FadeView(1.f, 0.f, 0.8f, false);
			TeleportPlayerTo(Target->GetActorLocation(), Target->GetActorRotation().Yaw, true);
		}
	}
	else if (Command == C::Back)
	{
		if (Menu) Menu->ShowPage(MenuReturnPage);
	}
	else if (Command == C::Quit)
	{
		UKismetSystemLibrary::QuitGame(this, Cast<APlayerController>(Controller), EQuitPreference::Quit, false);
	}
	else if (Command == C::TurnMode)
	{
		TurnMode = TurnMode == EFrontiersTurnMode::Snap ? EFrontiersTurnMode::Smooth : EFrontiersTurnMode::Snap;
	}
	else if (Command == C::SnapAngle)
	{
		// 0.3.30 (neb): more snap angles, and a wider smooth-turn speed range in even steps (the menu's "slider")
		static const float Snaps[] = { 15.f, 22.5f, 30.f, 45.f, 60.f, 90.f };
		static const float Speeds[] = { 30.f, 45.f, 60.f, 90.f, 120.f, 150.f, 180.f, 240.f };
		auto Next = [](const float* A, int32 N, float Cur)
		{
			for (int32 i = 0; i < N; ++i) { if (A[i] > Cur + 0.1f) return A[i]; }
			return A[0];
		};
		if (TurnMode == EFrontiersTurnMode::Snap)
		{
			SnapTurnDegrees = Next(Snaps, UE_ARRAY_COUNT(Snaps), SnapTurnDegrees);
		}
		else
		{
			SmoothTurnDegreesPerSecond = Next(Speeds, UE_ARRAY_COUNT(Speeds), SmoothTurnDegreesPerSecond);
		}
	}
	else if (Command == C::MoveDirection)
	{
		MoveOrientation = MoveOrientation == EFrontiersMoveOrientation::Head ? EFrontiersMoveOrientation::Hand : EFrontiersMoveOrientation::Head;
	}
	else if (Command == C::Teleport)
	{
		bTeleportEnabled = !bTeleportEnabled;
	}
	else if (Command == C::RunMode)
	{
		bSprintToggle = !bSprintToggle;
		bSprintHeld = false;
	}
	else if (Command == C::Handedness)
	{
		bLeftHanded = !bLeftHanded;
		AttachMenuPointer();
	}

	if (Menu && Page == EFrontiersMenuPage::Settings) Menu->RefreshSettingsLabels();
}

void AFrontiersVRCharacter::SetHandRollOffset(float Degrees)
{
	if (!LeftHandVisual || !RightHandVisual) return;
	if (!bHandBaseSaved)
	{
		HandBaseL = LeftHandVisual->GetRelativeTransform();
		HandBaseR = RightHandVisual->GetRelativeTransform();
		bHandBaseSaved = true;
	}
	const FQuat Roll(FVector::ForwardVector, FMath::DegreesToRadians(Degrees));
	for (int32 i = 0; i < 2; ++i)
	{
		USceneComponent* C = i == 0 ? (USceneComponent*)LeftHandVisual : (USceneComponent*)RightHandVisual;
		const FTransform& B = i == 0 ? HandBaseL : HandBaseR;
		C->SetRelativeLocationAndRotation(Roll.RotateVector(B.GetLocation()), Roll * B.GetRotation());
	}
}

void AFrontiersVRCharacter::TakeScreenshot(const FInputActionValue& V)
{
	const FString Name = FPaths::Combine(FPaths::ScreenShotDir(), FString::Printf(TEXT("F1650_%s.png"), *FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S"))));
	FScreenshotRequest::RequestScreenshot(Name, false, false);
	LeftHand->PlayHaptic(0.4f, 0.05f);
	if (USoundBase* Click = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/UI/SW_UI_Click.SW_UI_Click")))
	{
		UGameplayStatics::PlaySound2D(this, Click, 0.6f);
	}
	UE_LOG(LogFrontiers, Log, TEXT("Screenshot: %s"), *Name);
}
