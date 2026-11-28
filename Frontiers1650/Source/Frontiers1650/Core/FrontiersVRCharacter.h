#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/FrontiersTypes.h"
#include "InputActionValue.h"
#include "FrontiersVRCharacter.generated.h"

class UCameraComponent;
class UMotionControllerComponent;
class UFrontiersHandComponent;
class UHolsterComponent;
class UInventoryComponent;
class UInventorySlotZone;
class USurvivalComponent;
class UConstructionComponent;
class USphereComponent;
class UStaticMeshComponent;
class UTextRenderComponent;
class UInputAction;
class UInputMappingContext;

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
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandComponent> LeftHand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UFrontiersHandComponent> RightHand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> LeftHandMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> RightHandMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> LeftPalmSensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> RightPalmSensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<USphereComponent> MouthZone;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UTextRenderComponent> WristReadout;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
	TObjectPtr<UStaticMeshComponent> TeleportMarker;

	/** Follows head yaw at waist height; holsters hang off it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Body")
	TObjectPtr<USceneComponent> BodyRoot;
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

	// ---------- Input assets (optional; defaults are built in code) ----------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> InputMapping;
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
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> IA_QuickLoad;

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
	void FollowHMD();
	void UpdateClimbing();
	void UpdateBody();
	void UpdateTeleportAim();
	void RefreshWristReadout();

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

	void HandTrigger(UFrontiersHandComponent* Hand, bool bPressed);

	/** 10 Hz: food or wet hands near the mouth. Distance based, so it needs no extra collision setup. */
	void CheckMouth();
	UFUNCTION()
	void OnPalmOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
	UFUNCTION()
	void OnSurvivalDied();

	bool bSprintHeld = false;
	bool bSnapTurnArmed = true;
	bool bTeleportAiming = false;
	bool bTeleportValid = false;
	FVector TeleportTarget = FVector::ZeroVector;
	bool bClimbingActive = false;
	float LeftWetTime = -100.f;
	float RightWetTime = -100.f;
	FTimerHandle ReadoutTimer;
	FTimerHandle MouthTimer;
};
