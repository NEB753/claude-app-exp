#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/FrontiersTypes.h"
#include "InputActionValue.h"
#include "UI/FrontiersMenuWidget.h"
#include "FrontiersVRCharacter.generated.h"

class UCameraComponent;
class UMotionControllerComponent;
class UFrontiersHandComponent;
class UHolsterComponent;
class UInventoryComponent;
class UInventorySlotZone;
class USurvivalComponent;
class UConstructionComponent;
class UFrontiersFootstepComponent;
class USphereComponent;
class UStaticMeshComponent;
class UFrontiersHandVisualComponent;
class UTextRenderComponent;
class UInputAction;
class UInputMappingContext;
class UWidgetInteractionComponent;
class AFrontiersMenuActor;

/**
 * The VR player. ACharacter for gravity, steps and capsule collision; the capsule follows the HMD on the floor plane.
 * Owns both hands, body holsters, satchel/bandolier zones, survival, inventory and construction.
 * Input is Enhanced Input. If no mapping asset is assigned, a default Quest Touch mapping is built in code
 * so the project runs before any input assets are authored.
 */
UCLASS()
class FRONTIERS1650_API AFrontiersVRCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AFrontiersVRCharacter();

	// ---------- Components ----------
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USceneComponent> VROrigin;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UMotionControllerComponent> LeftController;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UMotionControllerComponent> RightController;
	/** Aim poses (OpenXR LeftAim / RightAim): where the menu laser points from. The grip pose aimed the beam up and away. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UMotionControllerComponent> LeftAim;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UMotionControllerComponent> RightAim;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandComponent> LeftHand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandComponent> RightHand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> LeftHandMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> RightHandMesh;
	/** Skinned hands with procedural finger poses. Set their Skeletal Mesh (and wrist offset) in the player Blueprint;
	 *  while a hand has no mesh, the placeholder sphere above is shown instead. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandVisualComponent> LeftHandVisual;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandVisualComponent> RightHandVisual;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> LeftPalmSensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> RightPalmSensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> MouthZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UTextRenderComponent> WristReadout;

	/** Next-step text floating over whatever is in the hand (a musket's drill step, "pull the trigger to uncap"...),
	 *  turned to face the eyes. 0.3.41, neb: "instructions I could read, I could look at". */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UTextRenderComponent> HeldHint;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> TeleportMarker;

	/** Laser pointer for the menu board. Lives on the dominant controller; only active while a menu is open. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Menu")
	TObjectPtr<UWidgetInteractionComponent> MenuPointer;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Menu")
	TObjectPtr<UStaticMeshComponent> MenuBeam;

	/** Follows head yaw at waist height; holsters hang off it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<USceneComponent> BodyRoot;

	/** The visible torso (buff coat, belt, bandolier, shot bag, snapsack), SM_Body_Torso on BodyRoot. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UStaticMeshComponent> BodyMesh;

	/** The body turns with the head only past this many degrees (look over a shoulder without the chest following). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body")
	float BodyYawSlack = 40.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UHolsterComponent> HolsterHipLeft;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UHolsterComponent> HolsterHipRight;
	/** Over the shoulder: long guns only. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UHolsterComponent> HolsterBack;
	/** Satchel behind the left hip: any item. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UInventorySlotZone> SatchelZone;
	/** Bandolier across the chest: powder charges. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UInventorySlotZone> BandolierZone;
	/** Shot bag on the right hip: lead balls. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<UInventorySlotZone> ShotBagZone;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gameplay")
	TObjectPtr<UInventoryComponent> Inventory;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gameplay")
	TObjectPtr<USurvivalComponent> Survival;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gameplay")
	TObjectPtr<UConstructionComponent> Construction;
	/** Footstep sounds by surface (set the recordings in the character Blueprint). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gameplay")
	TObjectPtr<UFrontiersFootstepComponent> Footsteps;

	// ---------- Comfort / accessibility (saved) ----------
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	bool bLeftHanded = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	EFrontiersTurnMode TurnMode = EFrontiersTurnMode::Snap;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	float SnapTurnDegrees = 30.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	float SmoothTurnDegreesPerSecond = 90.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	EFrontiersMoveOrientation MoveOrientation = EFrontiersMoveOrientation::Head;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	bool bTeleportEnabled = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Comfort")
	float WalkSpeed = 220.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Comfort")
	float SprintSpeed = 420.f;
	/**
	 * Run is a toggle: click the left thumbstick (Touch controller) to start running, click again or stop moving to walk.
	 * Off = hold the stick click to run. Desktop Left Shift follows the same setting.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, SaveGame, Category = "Comfort")
	bool bSprintToggle = true;
	/** Toggle mode: running stops after the move stick has been idle this long (s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Comfort")
	float SprintAutoStopSeconds = 0.4f;

	UFUNCTION(BlueprintPure, Category = "Comfort")
	bool IsSprintOn() const { return bSprintHeld; }
	/** Camera height above the floor when no headset is connected (desktop testing), cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Comfort")
	float DesktopEyeHeight = 165.f;

	// ---------- Input assets (optional; defaults are built in code) ----------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> InputMapping;
	/** Desktop keys, a runtime context on top of the asset one (OpenXR only needs the asset). */
	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> DesktopMapping;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_LeftStick;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_RightStick;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_GrabLeft;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_GrabRight;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_TriggerLeft;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_TriggerRight;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_PrimaryLeft;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_PrimaryRight;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_Sprint;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_BuildMode;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_QuickSave;
	/** Y: a screenshot of the headset mirror to Saved/Screenshots (playtest aid, 0.3.36). */
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IA_Screenshot;
	void TakeScreenshot(const FInputActionValue& V);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_QuickLoad;
	/** Opens/closes the pause menu (left Menu button; Tab on desktop). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_Menu;

	// ---------- Menu and spawn flow ----------

	/** Open the menu board on a page. Every page except Message pauses the game. */
	UFUNCTION(BlueprintCallable, Category = "Menu")
	void OpenMenu(EFrontiersMenuPage Page);

	UFUNCTION(BlueprintCallable, Category = "Menu")
	void CloseMenu();

	UFUNCTION(BlueprintPure, Category = "Menu")
	bool IsMenuOpen() const;

	/** Title screen; called by the game mode when the level starts. */
	void ShowStartMenu(bool bCanContinue);

	/** A card with a title and a line of text that closes itself (does not pause). */
	void ShowTimedMessage(const FText& Title, const FText& Body, float Seconds);

	/** Fade up from black at the start of play; a new game also shows the intro card. */
	void PlaySpawnSequence(bool bNewGame, float FadeSeconds);

	/** Fade the view (0 = clear, 1 = black). Uses the camera manager fade. */
	void FadeView(float From, float To, float Seconds, bool bHold);

	/** Seconds of black between collapsing and waking at the camp. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Menu")
	float RespawnBlackSeconds = 2.5f;

	UFUNCTION(BlueprintPure, Category = "VR")
	UFrontiersHandComponent* GetHand(EFrontiersHand Which) const;

	/** Teleport the player so that their head ends up over Location (floor). */
	UFUNCTION(BlueprintCallable, Category = "VR")
	void TeleportPlayerTo(const FVector& FloorLocation, float YawDegrees, bool bUseYaw);

	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void NotifyControllerChanged() override;

protected:
	virtual void BeginPlay() override;

private:
	void BuildDefaultInput();
public:
	/** Extra roll of both hand meshes about the controller's forward axis (settings: Hand angle). */
	void SetHandRollOffset(float Degrees);
private:
	FTransform HandBaseL, HandBaseR;
	bool bHandBaseSaved = false;
	/** Desktop fallback keys (WASD, Q/E, Shift, F5/F9, Tab, mouse) onto the given actions. */
	void AddDesktopKeys(UInputMappingContext* Ctx);
	void FollowHMD();
	void UpdateClimbing();
	void UpdateBody();
	void UpdateTeleportAim();
	void RefreshWristReadout();
	void PlaceHeldHint();
	TWeakObjectPtr<AActor> HintTarget;

	void OnLeftStick(const FInputActionValue& V);
	void OnRightStick(const FInputActionValue& V);
	void OnLeftStickReleased(const FInputActionValue& V);
	void OnRightStickReleased(const FInputActionValue& V);
	void HandleMoveStick(const FVector2D& Axis);
	void HandleTurnStick(const FVector2D& Axis);
	void EndTurnStick();

	void GrabLeftStarted(const FInputActionValue& V);
	void GrabLeftCompleted(const FInputActionValue& V);
	void GrabRightStarted(const FInputActionValue& V);
	void GrabRightCompleted(const FInputActionValue& V);
	void TriggerLeftStarted(const FInputActionValue& V);
	void TriggerLeftCompleted(const FInputActionValue& V);
	void TriggerRightStarted(const FInputActionValue& V);
	void TriggerRightCompleted(const FInputActionValue& V);
	void PrimaryLeft(const FInputActionValue& V);
	void PrimaryRight(const FInputActionValue& V);
	void SprintStarted(const FInputActionValue& V);
	void SprintCompleted(const FInputActionValue& V);
	void ToggleBuildMode(const FInputActionValue& V);
	void QuickSave(const FInputActionValue& V);
	void QuickLoad(const FInputActionValue& V);
	void ToggleMenu(const FInputActionValue& V);

	void HandleMenuCommand(FName Command);
	void HandleMenuHover();
	void AttachMenuPointer();
	bool MenuPointerPress(bool bPressed);
	void FinishRespawn();

	void HandTrigger(UFrontiersHandComponent* Hand, bool bPressed);

	/** 10 Hz: food or wet hands near the mouth. Distance based, so it needs no extra collision setup. */
	void CheckMouth();
	UFUNCTION()
	void OnPalmOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
	UFUNCTION()
	void OnSurvivalDied();

	bool bSprintHeld = false;
	float SprintIdleTime = 0.f;
	bool bSprintMovedSinceToggle = false;
	bool bSnapTurnArmed = true;
	bool bTeleportAiming = false;
	bool bTeleportValid = false;
	FVector TeleportTarget = FVector::ZeroVector;
	bool bClimbingActive = false;
	float LeftWetTime = -100.f;
	float RightWetTime = -100.f;
	FTimerHandle ReadoutTimer;
	FTimerHandle MouthTimer;
	FTimerHandle MessageTimer;
	FTimerHandle MenuPlaceTimer;
	int32 MenuPlaceTries = 0;
	bool bMenuStickArmed = true;
	FTimerHandle RespawnTimer;

	UPROPERTY(Transient)
	TObjectPtr<AFrontiersMenuActor> MenuActor;
	/** Page Settings/Back returns to. */
	EFrontiersMenuPage MenuReturnPage = EFrontiersMenuPage::Pause;
	bool bMenuPaused = false;
	bool bRespawning = false;
private:
	float BodyYaw = 0.f;
	bool bBodyYawSet = false;
};
