// Scripted "test controllers" (neb 2026-11-30: "test them yourself on a client, and make your own controllers, test
// controllers"). Each command drives the real player pawn in a running game the way the headset would: it places the
// motion controllers (so the hands, their grabs and every overlap move exactly as in VR) and presses buttons through
// Enhanced Input injection on the same Input Actions the Touch controllers map to. Results are logged as
//   f1650.Test.<Name> PASS|FAIL|WARN: ...      and a closing   f1650.Test.<Name> SUMMARY: n passed, m failed
// and screenshots of the key moments land in Saved/Screenshots/<Platform>/F1650Test_*.png.
//
// Run in a desktop -game window WITHOUT a headset (-nohmd): with a headset the tracked controllers overwrite the
// placements every frame. Close the title / pause board first (f1650.Menu.Close or "Continue").
//   f1650.Test.Grab     a prop: no grab from 12 cm, a grab on touch, gap to the palm, fitted finger curls, release
//   f1650.Test.Drill    [flint]  the full musket drill with both hands: wrist grab, muzzle up, uncap and pour a charger,
//                       ball, two ram strokes, open pan, prime from the flask, light the match / cock, fire
//   f1650.Test.Build    build mode on (B), ghost preview, A cycles, trigger places a blueprint, build mode off
//   f1650.Test.All      the three in a row

#include "Core/FrontiersVRCharacter.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Interaction/GrabbableComponent.h"
#include "Weapons/FrontiersFirearm.h"
#include "Weapons/ReloadTool.h"
#include "Inventory/FrontiersItemActor.h"
#include "Construction/ConstructionComponent.h"
#include "Construction/BuildableStructure.h"
#include "Inventory/InventoryComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputAction.h"
#include "Kismet/GameplayStatics.h"
#include "MotionControllerComponent.h"
#include "TimerManager.h"
#include "UnrealClient.h"

namespace F1650Test
{
	struct FStep
	{
		FString Name;
		/** Called every frame with the seconds spent in this step; true = step finished. */
		TFunction<bool(float)> Tick;
		float Timeout = 3.f;
	};

	struct FRun : public TSharedFromThis<FRun>
	{
		FString Test;
		TArray<FStep> Steps;
		int32 Index = 0;
		float T = 0.f;
		int32 Pass = 0, Fail = 0, Shots = 0;
		TWeakObjectPtr<UWorld> World;
		FTimerHandle Timer;
		TFunction<void()> OnDone;
		/** One-shot actions within the current step (presses, screenshots), whatever the frame rate. */
		TSet<FString> OnceKeys;
		uint64 LastFrame = 0;

		void Check(bool bOk, const FString& What)
		{
			bOk ? ++Pass : ++Fail;
			UE_LOG(LogTemp, Log, TEXT("f1650.Test.%s %s: %s"), *Test, bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
		}
		void Warn(const FString& What) { UE_LOG(LogTemp, Log, TEXT("f1650.Test.%s WARN: %s"), *Test, *What); }
		void Note(const FString& What) { UE_LOG(LogTemp, Log, TEXT("f1650.Test.%s: %s"), *Test, *What); }
		void Shot(const FString& Name)
		{
			bool bDup = false;
			OnceKeys.Add(TEXT("shot:") + Name, &bDup);
			if (bDup) return;
			const FString File = FString::Printf(TEXT("F1650Test_%s_%02d_%s"), *Test, ++Shots, *Name);
			FScreenshotRequest::RequestScreenshot(File, false, false);
			Note(TEXT("screenshot ") + File);
		}
	};

	/** The run whose step is executing (steps report through it). */
	FRun* GCurrent = nullptr;
	void Result(bool bOk, const FString& What) { if (GCurrent) GCurrent->Check(bOk, What); }
	void Warn(const FString& What) { if (GCurrent) GCurrent->Warn(What); }
	void Note(const FString& What) { if (GCurrent) GCurrent->Note(What); }
	void Shot(const FString& Name) { if (GCurrent) GCurrent->Shot(Name); }
	/** True the first time it is asked with Key in the running step. */
	bool Once(const TCHAR* Key)
	{
		if (!GCurrent) return false;
		bool bAlready = false;
		GCurrent->OnceKeys.Add(Key, &bAlready);
		return !bAlready;
	}

	AFrontiersVRCharacter* Pawn(UWorld* W) { return W ? Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(W, 0)) : nullptr; }

	UEnhancedInputLocalPlayerSubsystem* Input(UWorld* W)
	{
		APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
		ULocalPlayer* LP = PC ? PC->GetLocalPlayer() : nullptr;
		return LP ? LP->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr;
	}

	FInputActionValue Pressed(const UInputAction* A)
	{
		return FInputActionValue(A ? A->ValueType : EInputActionValueType::Boolean, FVector(1.f, 0.f, 0.f));
	}

	/** Hold a button (grip) down until Release. */
	void Hold(UWorld* W, UInputAction* A, bool bDown)
	{
		UEnhancedInputLocalPlayerSubsystem* S = Input(W);
		if (!S || !A) return;
		if (bDown) S->StartContinuousInputInjectionForAction(A, Pressed(A), {}, {});
		else S->StopContinuousInputInjectionForAction(A);
	}

	/** One press and release (A, B, trigger). */
	/** One press and release (A, B, trigger), held for a tenth of a second like a real press. (A single-frame
	 *  InjectInputForAction never reached the bound handlers in the first run: B and the trigger did nothing.) */
	void Tap(UWorld* W, UInputAction* A)
	{
		if (!W || !A) return;
		Hold(W, A, true);
		TWeakObjectPtr<UWorld> WW(W);
		TWeakObjectPtr<UInputAction> WA(A);
		FTimerHandle H;
		W->GetTimerManager().SetTimer(H, FTimerDelegate::CreateLambda([WW, WA]()
		{
			if (WW.IsValid() && WA.IsValid()) Hold(WW.Get(), WA.Get(), false);
		}), 0.12f, false);
	}

	/** Put a hand (palm frame) at HandWorld by placing its motion controller, as tracking would. */
	void PlaceHand(AFrontiersVRCharacter* C, UFrontiersHandComponent* H, const FTransform& HandWorld)
	{
		UMotionControllerComponent* MC = (H == C->LeftHand) ? C->LeftController : C->RightController;
		MC->SetWorldTransform(H->GetRelativeTransform().Inverse() * HandWorld);
	}

	/** Hand transform that puts the held Tool's Tip at TipWorld with the tool's +Z pointing along ToolUp. */
	FTransform HandForToolTip(UFrontiersHandComponent* H, AReloadTool* Tool, const FVector& TipWorld, const FVector& ToolUp)
	{
		const FTransform ToolInHand = Tool->GetActorTransform().GetRelativeTransform(H->GetComponentTransform());
		const FVector TipLocal = Tool->GetActorTransform().InverseTransformPosition(Tool->Tip->GetComponentLocation());
		const FQuat R = FRotationMatrix::MakeFromZ(ToolUp).ToQuat();
		FTransform ToolWorld(R, FVector::ZeroVector, Tool->GetActorScale3D());
		ToolWorld.SetLocation(TipWorld - ToolWorld.TransformPosition(TipLocal));
		return ToolInHand.Inverse() * ToolWorld;
	}

	/** In front of the eyes: Fwd cm ahead, Right cm right, Up cm up, hand X along the view (yaw only) pitched by Pitch. */
	FTransform InView(AFrontiersVRCharacter* C, float Fwd, float Right, float Up, float Pitch = 0.f)
	{
		const FVector Eye = C->Camera->GetComponentLocation();
		const FRotator View(0.f, C->Camera->GetComponentRotation().Yaw, 0.f);
		const FVector L = Eye + View.RotateVector(FVector(Fwd, Right, Up));
		return FTransform(FRotator(Pitch, View.Yaw, 0.f), L);
	}

	void Start(UWorld* W, const FString& Test, TArray<FStep>&& Steps, TFunction<void()> OnDone = nullptr)
	{
		TSharedRef<FRun> R = MakeShared<FRun>();
		R->Test = Test;
		R->Steps = MoveTemp(Steps);
		R->World = W;
		R->OnDone = MoveTemp(OnDone);
		R->Note(FString::Printf(TEXT("start, %d steps"), R->Steps.Num()));
		W->GetTimerManager().SetTimer(R->Timer, FTimerDelegate::CreateLambda([R]()
		{
			UWorld* World = R->World.Get();
			if (!World) return;
			if (R->Index >= R->Steps.Num())
			{
				World->GetTimerManager().ClearTimer(R->Timer);
				UE_LOG(LogTemp, Log, TEXT("f1650.Test.%s SUMMARY: %d passed, %d failed, %d screenshots"), *R->Test, R->Pass, R->Fail, R->Shots);
				if (R->OnDone) R->OnDone();
				return;
			}
			// A looping timer shorter than the frame fires several times per frame (catch-up): run steps once a frame,
			// so step times are real seconds and the game gets a frame to process each press (first run: the drill's
			// checks ran before its grabs had been processed).
			if (R->LastFrame == GFrameCounter) return;
			R->LastFrame = GFrameCounter;
			if (!Pawn(World)) { R->Check(false, TEXT("no Frontiers player pawn")); R->Index = R->Steps.Num(); return; }
			FStep& S = R->Steps[R->Index];
			if (R->T == 0.f) R->Note(TEXT("step: ") + S.Name);
			R->T += World->GetDeltaSeconds();
			GCurrent = &R.Get();
			bool bDone = S.Tick(R->T);
			GCurrent = nullptr;
			if (!bDone && R->T > S.Timeout)
			{
				R->Check(false, FString::Printf(TEXT("%s timed out after %.1f s"), *S.Name, S.Timeout));
				bDone = true;
			}
			if (bDone) { ++R->Index; R->T = 0.f; R->OnceKeys.Reset(); }
		}), 0.001f, true);
	}

	FString CurlText(UFrontiersHandComponent* H)
	{
		FFrontiersFingerCurls C;
		if (!H->GetFittedCurls(C)) return TEXT("authored pose");
		return FString::Printf(TEXT("thumb %.2f index %.2f middle %.2f ring %.2f pinky %.2f"), C.Thumb, C.Index, C.Middle, C.Ring, C.Pinky);
	}

	// ------------------------------------------------------------------------------------------------------------
	TArray<FStep> GrabSteps(UWorld* W)
	{
		struct FCtx { TWeakObjectPtr<AFrontiersItemActor> Item; FVector Out = FVector::ZeroVector; };
		TSharedRef<FCtx> X = MakeShared<FCtx>();
		TArray<FStep> S;
		S.Add({ TEXT("find a prop and set it before the player"), [W, X](float) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			const FVector Eye = C->Camera->GetComponentLocation();
			float Best = 1e12f;
			for (TActorIterator<AFrontiersItemActor> It(W); It; ++It)
			{
				AFrontiersItemActor* I = *It;
				if (UGrabbableComponent::IsActorHeld(I) || I->IsA<AReloadTool>() || !I->Mesh || !I->Mesh->GetStaticMesh()) continue;
				const float R = I->Mesh->Bounds.SphereRadius;
				if (R < 4.f || R > 45.f) continue;
				const float D = FVector::DistSquared(Eye, I->GetActorLocation());
				if (D < Best) { Best = D; X->Item = I; }
			}
			AFrontiersItemActor* I = X->Item.Get();
			if (!I) { Result(false, TEXT("no item actor 8-90 cm across in the level")); return true; }
			I->Mesh->SetSimulatePhysics(false);
			I->SetActorLocation(InView(C, 45.f, 12.f, -25.f).GetLocation(), false, nullptr, ETeleportType::TeleportPhysics);
			Note(FString::Printf(TEXT("prop %s (%s), %.0f cm across"), *I->GetName(),
				*GetNameSafe(I->Mesh->GetStaticMesh()), I->Mesh->Bounds.SphereRadius * 2.f));
			return true;
		}, 1.f });
		auto Item = [X]() { return X->Item.Get(); };
		// Hand 12 cm off the surface on the camera side: must NOT take it.
		S.Add({ TEXT("closing the hand 12 cm away takes nothing"), [W, X, Item](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersItemActor* I = Item();
			if (!I) return true;
			if (Once(TEXT("init")))
			{
				FVector On;
				const FVector Eye = C->Camera->GetComponentLocation();
				UFrontiersHandComponent::DistanceToActorCollision(I, Eye, On);
				X->Out = (Eye - On).GetSafeNormal();
				PlaceHand(C, C->RightHand, FTransform(FRotationMatrix::MakeFromX(-X->Out).Rotator(), On + X->Out * 12.f));
				Hold(W, C->IA_GrabRight, true);
				return false;
			}
			if (T < 0.3f) return false;
			if (Once(TEXT("check")))
			{
				const bool bHeld = C->RightHand->GetHeldActor() == I;
				Result(!bHeld, FString::Printf(TEXT("closing 12 cm from the surface %s"), bHeld ? TEXT("took it (grab reach too large)") : TEXT("took nothing")));
				Hold(W, C->IA_GrabRight, false);
			}
			return T > 0.45f;
		}, 2.f });
		S.Add({ TEXT("closing the hand 3 cm from it takes it, no gap"), [W, X, Item](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersItemActor* I = Item();
			if (!I) return true;
			if (Once(TEXT("init")))
			{
				FVector On;
				UFrontiersHandComponent::DistanceToActorCollision(I, C->Camera->GetComponentLocation(), On);
				PlaceHand(C, C->RightHand, FTransform(FRotationMatrix::MakeFromX(-X->Out).Rotator(), On + X->Out * 3.f));
				Hold(W, C->IA_GrabRight, true);
				return false;
			}
			if (T < 0.5f) return false;
			FVector On;
			const float Gap = UFrontiersHandComponent::DistanceToActorCollision(I, C->RightHand->GetComponentLocation(), On);
			const bool bHeld = C->RightHand->GetHeldActor() == I;
			Result(bHeld && Gap <= 2.6f, FString::Printf(TEXT("grabbed on touch: %s; fist centre to surface %.1f cm (0 = inside it; want <= 2.6); fingers %s"),
				bHeld ? TEXT("yes") : TEXT("no"), Gap, *CurlText(C->RightHand)));
			// bring it up for a look
			PlaceHand(C, C->RightHand, InView(C, 32.f, 8.f, -12.f, 20.f));
			return true;
		}, 2.f });
		S.Add({ TEXT("held prop close-up"), [](float T) -> bool
		{
			if (T > 0.6f) { Shot(TEXT("Held")); return true; }
			return false;
		}, 2.f });
		S.Add({ TEXT("opening the hand lets go"), [W, Item](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			if (Once(TEXT("init"))) { Hold(W, C->IA_GrabRight, false); return false; }
			if (T < 0.3f) return false;
			const bool bHeld = Item() && C->RightHand->GetHeldActor() == Item();
			Result(!bHeld, FString::Printf(TEXT("released: %s"), bHeld ? TEXT("no") : TEXT("yes")));
			return true;
		}, 2.f });
		return S;
	}

	// ------------------------------------------------------------------------------------------------------------
	TArray<FStep> DrillSteps(UWorld* W, bool bWantFlint)
	{
		struct FCtx
		{
			TWeakObjectPtr<AFrontiersFirearm> Gun;
			TWeakObjectPtr<AReloadTool> Tool;
			int32 Strokes = 0;
		};
		TSharedRef<FCtx> X = MakeShared<FCtx>();
		auto Gun = [X]() { return X->Gun.Get(); };
		auto Check = [](bool bOk, const FString& Msg) { Result(bOk, Msg); };
		auto Snap = [](const TCHAR* N) { Shot(N); };
		// Spawn a reload tool and close the left hand on it.
		auto TakeTool = [W, X](UClass* Cls, float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			if (Once(TEXT("init")))
			{
				Hold(W, C->IA_GrabLeft, false);
				const FTransform At = InView(C, 30.f, -20.f, -20.f);
				AReloadTool* Tool = W->SpawnActor<AReloadTool>(Cls, At);
				if (Tool) Tool->Mesh->SetSimulatePhysics(false);
				X->Tool = Tool;
				return false;
			}
			AReloadTool* Tool = X->Tool.Get();
			if (!Tool) return true;
			if (Once(TEXT("place"))) { PlaceHand(C, C->LeftHand, FTransform(FRotator::ZeroRotator, Tool->Mesh->Bounds.Origin)); return false; }
			if (T < 0.1f) return false;
			if (Once(TEXT("grab"))) { Hold(W, C->IA_GrabLeft, true); return false; }
			if (T < 0.35f) return false;
			Result(C->LeftHand->GetHeldActor() == Tool, FString::Printf(TEXT("left hand took the %s (fingers %s)"),
				*Tool->GetClass()->GetName(), *CurlText(C->LeftHand)));
			return true;
		};

		TArray<FStep> S;
		S.Add({ TEXT("find a musket"), [W, X, bWantFlint](float) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			float Best = 1e12f;
			for (TActorIterator<AFrontiersFirearm> It(W); It; ++It)
			{
				if (It->Lock != (bWantFlint ? EFirearmLock::Flintlock : EFirearmLock::Matchlock)) continue;
				const float D = FVector::DistSquared(C->GetActorLocation(), It->GetActorLocation());
				if (D < Best) { Best = D; X->Gun = *It; }
			}
			AFrontiersFirearm* G = X->Gun.Get();
			if (!G) { Result(false, FString::Printf(TEXT("no %s in the level"), bWantFlint ? TEXT("flintlock") : TEXT("matchlock"))); return true; }
			G->State = FFirearmState();
			G->State.Condition = 1.f;
			Note(FString::Printf(TEXT("%s at %.0f m, state reset"), *G->GetName(), FMath::Sqrt(Best) / 100.f));
			return true;
		}, 1.f });
		S.Add({ TEXT("right hand takes the wrist"), [W, Gun, Check](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			if (Once(TEXT("init"))) { Hold(W, C->IA_GrabRight, false); PlaceHand(C, C->RightHand, G->WristGrip->GetComponentTransform()); return false; }
			if (Once(TEXT("grab"))) { Hold(W, C->IA_GrabRight, true); return false; }
			if (T < 0.3f) return false;
			const bool bOk = C->RightHand->GetHeldGrip() == G->WristGrip;
			Check(bOk, FString::Printf(TEXT("wrist grip in the right hand: %s, pose %s"), bOk ? TEXT("yes") : TEXT("no"),
				*StaticEnum<EFrontiersHandPose>()->GetNameStringByValue((int64)C->RightHand->GetCurrentPose())));
			return true;
		}, 2.f });
		S.Add({ TEXT("shoulder it and look"), [W, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			PlaceHand(C, C->RightHand, InView(C, 30.f, 14.f, -18.f));
			if (T > 0.9f && Once(TEXT("shot"))) Snap(TEXT("Shouldered"));
			return T > 1.2f;
		}, 3.f });
		S.Add({ TEXT("muzzle up"), [W](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			PlaceHand(C, C->RightHand, InView(C, 35.f, 10.f, -55.f, 80.f));
			return T > 1.0f;
		}, 3.f });
		S.Add({ TEXT("left hand takes a charger"), [TakeTool](float T) { return TakeTool(APowderChargeTool::StaticClass(), T); }, 2.f });
		S.Add({ TEXT("trigger pulls the cap"), [W, X, Check, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AReloadTool* Tool = X->Tool.Get();
			if (!Tool) return true;
			if (Once(TEXT("init"))) { PlaceHand(C, C->LeftHand, InView(C, 28.f, -8.f, -14.f, 30.f)); Tap(W, C->IA_TriggerLeft); return false; }
			if (T < 0.4f) return false;
			if (Once(TEXT("shot"))) { Snap(TEXT("Uncapped")); return false; }
			if (T < 0.6f) return false;
			Check(Tool->bCapOpen, FString::Printf(TEXT("charger cap off: %s"), Tool->bCapOpen ? TEXT("yes") : TEXT("no")));
			return true;
		}, 2.f });
		S.Add({ TEXT("pour into the muzzle"), [W, X, Gun, Check, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AReloadTool* Tool = X->Tool.Get();
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			if (G->State.bPowder)
			{
				Check(true, FString::Printf(TEXT("powder poured in %.2f s"), T));
				return true;
			}
			if (!Tool) { Check(false, TEXT("charger gone before the barrel took a charge")); return true; }
			PlaceHand(C, C->LeftHand, HandForToolTip(C->LeftHand, Tool, G->MuzzleZone->GetComponentLocation() + FVector(0.f, 0.f, 2.5f), FVector(0.f, 0.f, -1.f)));
			if (T > 0.3f && Once(TEXT("shot"))) Snap(TEXT("Pouring"));
			return false;
		}, 3.f });
		S.Add({ TEXT("drop a ball down the muzzle"), [W, X, Gun, Check](float T) -> bool
		{
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			if (Once(TEXT("init")))
			{
				X->Tool = W->SpawnActor<AReloadTool>(AMusketBallTool::StaticClass(), FTransform(G->MuzzleZone->GetComponentLocation() + FVector(0.f, 0.f, 6.f)));
				return false;
			}
			if (G->State.bBall) { Check(true, FString::Printf(TEXT("ball seated after %.2f s"), T)); return true; }
			if (T > 0.8f && X->Tool.IsValid() && Once(TEXT("nudge"))) X->Tool->SetActorLocation(G->MuzzleZone->GetComponentLocation(), false, nullptr, ETeleportType::TeleportPhysics);
			return false;
		}, 2.f });
		S.Add({ TEXT("left hand takes the scouring stick"), [TakeTool](float T) { return TakeTool(ARamrodTool::StaticClass(), T); }, 2.f });
		S.Add({ TEXT("ram it home"), [W, X, Gun, Check, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AReloadTool* Rod = X->Tool.Get();
			AFrontiersFirearm* G = Gun();
			if (!G || !Rod) return true;
			if (G->State.RamStrokes >= G->Tuning.RamStrokesRequired) { Check(true, FString::Printf(TEXT("rammed: %d strokes"), G->State.RamStrokes)); return true; }
			// 0.35 s in the muzzle, 0.35 s out, repeated
			const bool bIn = FMath::Fmod(T, 0.7f) < 0.35f;
			const FVector M = G->MuzzleZone->GetComponentLocation();
			PlaceHand(C, C->LeftHand, HandForToolTip(C->LeftHand, Rod, bIn ? M - FVector(0.f, 0.f, 1.f) : M + FVector(0.f, 0.f, 14.f), FVector(0.f, 0.f, -1.f)));
			if (T > 0.2f && Once(TEXT("shot"))) Snap(TEXT("Ramming"));
			return false;
		}, 4.f });
		S.Add({ TEXT("level the musket, put the stick down"), [W](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			if (Once(TEXT("init"))) Hold(W, C->IA_GrabLeft, false);
			PlaceHand(C, C->RightHand, InView(C, 30.f, 14.f, -25.f));
			return T > 1.0f;
		}, 2.f });
		S.Add({ TEXT("open the pan"), [W, Gun, Check](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			const bool bFlint = G->Lock == EFirearmLock::Flintlock;
			// flintlock: A cocks, A again opens the frizzen; matchlock: A opens the pan cover
			if (Once(TEXT("init"))) { Tap(W, C->IA_PrimaryRight); return false; }
			if (bFlint && T > 0.3f && Once(TEXT("second"))) { Tap(W, C->IA_PrimaryRight); return false; }
			if (T < 0.6f) return false;
			Check(G->State.bPanCoverOpen, FString::Printf(TEXT("pan open: %s%s"), G->State.bPanCoverOpen ? TEXT("yes") : TEXT("no"),
				bFlint ? (G->State.bCocked ? TEXT(", cocked") : TEXT(", NOT cocked")) : TEXT("")));
			return true;
		}, 2.f });
		S.Add({ TEXT("left hand takes the priming flask"), [TakeTool](float T) { return TakeTool(APrimingFlaskTool::StaticClass(), T); }, 2.f });
		S.Add({ TEXT("prime the pan"), [W, X, Gun, Check, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AReloadTool* Flask = X->Tool.Get();
			AFrontiersFirearm* G = Gun();
			if (!G || !Flask) return true;
			if (G->State.bPanPrimed)
			{
				Check(G->PanPowderMesh->IsVisible(), FString::Printf(TEXT("pan primed in %.2f s, priming heap %s"), T, G->PanPowderMesh->IsVisible() ? TEXT("shown") : TEXT("NOT shown")));
				Snap(TEXT("Primed"));
				return true;
			}
			PlaceHand(C, C->LeftHand, HandForToolTip(C->LeftHand, Flask, G->PanZone->GetComponentLocation() + FVector(0.f, 0.f, 2.f), FVector(0.f, 0.f, -1.f)));
			return false;
		}, 3.f });
		S.Add({ TEXT("make ready (match / close the frizzen)"), [W, Gun, Check](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			if (Once(TEXT("init")))
			{
				Hold(W, C->IA_GrabLeft, false);
				if (G->Lock == EFirearmLock::Matchlock) { G->LightMatch(); Note(TEXT("match lit by code (stands in for touching a fire)")); }
				else Tap(W, C->IA_PrimaryRight);	// close the frizzen over the priming
				return false;
			}
			if (T < 0.5f) return false;
			Check(G->IsReadyToFire(), FString::Printf(TEXT("ready to fire: %s (%s)"), G->IsReadyToFire() ? TEXT("yes") : TEXT("no"), *G->DescribeState()));
			return true;
		}, 2.f });
		S.Add({ TEXT("aim and fire"), [W, Gun, Check, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			AFrontiersFirearm* G = Gun();
			if (!G) return true;
			PlaceHand(C, C->RightHand, InView(C, 30.f, 14.f, -18.f));
			if (T > 0.8f && Once(TEXT("fire"))) Tap(W, C->IA_TriggerRight);
			if (T > 0.9f && Once(TEXT("shot"))) Snap(TEXT("Fire"));
			if (T < 2.5f) return false;
			if (!G->State.bPowder && !G->State.bBall) Check(true, TEXT("FIRED (barrel empty after the shot)"));
			else if (!G->State.bPanPrimed) Warn(TEXT("flash in the pan without a shot (the misfire chance), state ") + G->DescribeState());
			else Check(false, TEXT("trigger did nothing: ") + G->DescribeState());
			return true;
		}, 4.f });
		S.Add({ TEXT("let go"), [W](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			Hold(W, C->IA_GrabRight, false);
			Hold(W, C->IA_GrabLeft, false);
			return T > 0.2f;
		}, 1.f });
		return S;
	}

	// ------------------------------------------------------------------------------------------------------------
	TArray<FStep> BuildSteps(UWorld* W)
	{
		struct FCtx { int32 Before = 0; FString Sel; };
		TSharedRef<FCtx> X = MakeShared<FCtx>();
		auto Count = [W]() { int32 N = 0; for (TActorIterator<ABuildableStructure> It(W); It; ++It) ++N; return N; };
		auto Check = [](bool bOk, const FString& Msg) { Result(bOk, Msg); };
		auto Snap = [](const TCHAR* N) { Shot(N); };
		auto Aim = [](AFrontiersVRCharacter* C)
		{
			// right aim pose pointing 35 degrees down ahead of the player, as if pointing at the ground 2-3 m away
			const FTransform H = InView(C, 25.f, 15.f, -30.f, -35.f);
			C->RightAim->SetWorldTransform(H);
			PlaceHand(C, C->RightHand, H);
		};
		TArray<FStep> S;
		S.Add({ TEXT("B opens build mode with a ghost"), [W, X, Count, Check, Aim, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			if (Once(TEXT("init")))
			{
				Hold(W, C->IA_GrabRight, false);
				X->Before = Count();
				if (C->Construction->IsBuildMode()) Tap(W, C->IA_BuildMode);	// start from off
				return false;
			}
			Aim(C);
			if (T > 0.1f && Once(TEXT("b"))) { Tap(W, C->IA_BuildMode); return false; }
			if (T < 0.8f) return false;
			const bool bOn = C->Construction->IsBuildMode();
			Check(bOn && Count() == X->Before + 1, FString::Printf(TEXT("build mode %s, preview actor %s; %s"), bOn ? TEXT("on") : TEXT("OFF"),
				Count() > X->Before ? TEXT("spawned") : TEXT("MISSING"), *C->Construction->Describe(C->Inventory)));
			X->Sel = C->Construction->Describe(C->Inventory);
			Snap(TEXT("Ghost"));
			return true;
		}, 2.f });
		S.Add({ TEXT("A cycles the structure"), [W, X, Check, Aim, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			Aim(C);
			if (Once(TEXT("init"))) { Tap(W, C->IA_PrimaryRight); return false; }
			if (T < 0.6f) return false;
			const FString Now = C->Construction->Describe(C->Inventory);
			Check(Now != X->Sel, FString::Printf(TEXT("selection changed: '%s' -> '%s'"), *X->Sel, *Now));
			Snap(TEXT("Cycled"));
			return true;
		}, 2.f });
		S.Add({ TEXT("trigger places a blueprint"), [W, X, Count, Check, Aim, Snap](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			Aim(C);
			if (Once(TEXT("init"))) { X->Before = Count(); Tap(W, C->IA_TriggerRight); return false; }
			if (T < 0.8f) return false;
			Check(Count() > X->Before, FString::Printf(TEXT("structures %d -> %d (placed a see-through blueprint; it needs logs to finish)"), X->Before, Count()));
			Snap(TEXT("Placed"));
			return true;
		}, 2.f });
		S.Add({ TEXT("B closes build mode"), [W, Check](float T) -> bool
		{
			AFrontiersVRCharacter* C = Pawn(W);
			if (Once(TEXT("init"))) { Tap(W, C->IA_BuildMode); return false; }
			if (T < 0.4f) return false;
			Check(!C->Construction->IsBuildMode(), TEXT("build mode off"));
			return true;
		}, 2.f });
		return S;
	}
}

static FAutoConsoleCommandWithWorld GF1650TestGrab(TEXT("f1650.Test.Grab"), TEXT("Simulated hand: grab precision on a prop"),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (W) F1650Test::Start(W, TEXT("Grab"), F1650Test::GrabSteps(W)); }));

static FAutoConsoleCommandWithWorldAndArgs GF1650TestDrill(TEXT("f1650.Test.Drill"), TEXT("Simulated hands: the whole musket drill [flint]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
	{
		if (W) F1650Test::Start(W, TEXT("Drill"), F1650Test::DrillSteps(W, Args.Num() > 0 && Args[0].StartsWith(TEXT("f"))));
	}));

static FAutoConsoleCommandWithWorld GF1650TestBuild(TEXT("f1650.Test.Build"), TEXT("Simulated controller: build mode, ghost, cycle, place"),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (W) F1650Test::Start(W, TEXT("Build"), F1650Test::BuildSteps(W)); }));

static FAutoConsoleCommandWithWorld GF1650TestAll(TEXT("f1650.Test.All"), TEXT("Grab, Drill and Build tests in a row"),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W)
	{
		if (!W) return;
		TWeakObjectPtr<UWorld> WW(W);
		F1650Test::Start(W, TEXT("Grab"), F1650Test::GrabSteps(W), [WW]()
		{
			if (UWorld* W2 = WW.Get()) F1650Test::Start(W2, TEXT("Drill"), F1650Test::DrillSteps(W2, false), [WW]()
			{
				if (UWorld* W3 = WW.Get()) F1650Test::Start(W3, TEXT("Build"), F1650Test::BuildSteps(W3));
			});
		});
	}));
