#include "Save/FrontiersSaveSubsystem.h"
#include "Save/FrontiersSaveable.h"
#include "Core/FrontiersTypes.h"
#include "Core/FrontiersVRCharacter.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Interaction/HolsterComponent.h"
#include "Frontiers1650.h"

#include "Camera/CameraComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/MemoryWriter.h"
#include "Serialization/ObjectAndNameAsStringProxyArchive.h"

const FString UFrontiersSaveSubsystem::QuickSlot(TEXT("Quick"));
const FString UFrontiersSaveSubsystem::AutoSlot(TEXT("Auto"));

namespace
{
	bool HasSaveGameProperties(const UClass* Cls)
	{
		for (TFieldIterator<FProperty> It(Cls); It; ++It)
		{
			if (It->HasAnyPropertyFlags(CPF_SaveGame)) return true;
		}
		return false;
	}
}

UFrontiersSaveSubsystem* UFrontiersSaveSubsystem::Get(const UObject* WorldContext)
{
	const UGameInstance* GI = UGameplayStatics::GetGameInstance(WorldContext);
	return GI ? GI->GetSubsystem<UFrontiersSaveSubsystem>() : nullptr;
}

void UFrontiersSaveSubsystem::WriteObject(UObject* Obj, TArray<uint8>& OutBytes)
{
	OutBytes.Reset();
	FMemoryWriter Writer(OutBytes, true);
	FObjectAndNameAsStringProxyArchive Ar(Writer, true);
	Ar.ArIsSaveGame = true;
	Obj->Serialize(Ar);
}

void UFrontiersSaveSubsystem::ReadObject(UObject* Obj, const TArray<uint8>& Bytes)
{
	if (Bytes.Num() == 0) return;
	FMemoryReader Reader(Bytes, true);
	FObjectAndNameAsStringProxyArchive Ar(Reader, true);
	Ar.ArIsSaveGame = true;
	Obj->Serialize(Ar);
}

void UFrontiersSaveSubsystem::NotifyPlacedActorDestroyed(AActor* Actor)
{
	if (Actor && !bLoading && !Actor->Tags.Contains(FrontiersTags::Dynamic))
	{
		DestroyedPlaced.Add(Actor->GetFName());
	}
}

void UFrontiersSaveSubsystem::CaptureActor(AActor* Actor, FActorSaveRecord& Rec, bool bDynamic) const
{
	if (IFrontiersSaveable* S = Cast<IFrontiersSaveable>(Actor)) S->PreSaveSnapshot();

	Rec.ActorName = Actor->GetFName();
	Rec.ActorClass = bDynamic ? FSoftClassPath(Actor->GetClass()) : FSoftClassPath();
	Rec.Transform = Actor->GetActorTransform();
	WriteObject(Actor, Rec.ActorData);

	if (USceneComponent* Root = Actor->GetRootComponent())
	{
		if (const UHolsterComponent* H = Cast<UHolsterComponent>(Root->GetAttachParent()))
		{
			Rec.HolsterName = H->GetFName();
		}
	}

	TInlineComponentArray<UActorComponent*> Comps(Actor);
	for (UActorComponent* C : Comps)
	{
		if (!HasSaveGameProperties(C->GetClass())) continue;
		FComponentSaveRecord& CR = Rec.Components.AddDefaulted_GetRef();
		CR.ComponentName = C->GetFName();
		WriteObject(C, CR.Data);
	}
}

void UFrontiersSaveSubsystem::RestoreActor(AActor* Actor, const FActorSaveRecord& Rec, bool bApplyTransform) const
{
	ReadObject(Actor, Rec.ActorData);

	TInlineComponentArray<UActorComponent*> Comps(Actor);
	for (const FComponentSaveRecord& CR : Rec.Components)
	{
		for (UActorComponent* C : Comps)
		{
			if (C->GetFName() == CR.ComponentName)
			{
				ReadObject(C, CR.Data);
				break;
			}
		}
	}

	if (bApplyTransform && Actor->GetRootComponent() && Actor->GetRootComponent()->Mobility == EComponentMobility::Movable)
	{
		Actor->SetActorTransform(Rec.Transform, false, nullptr, ETeleportType::ResetPhysics);
		if (UPrimitiveComponent* P = Cast<UPrimitiveComponent>(Actor->GetRootComponent()))
		{
			if (P->IsSimulatingPhysics())
			{
				P->SetPhysicsLinearVelocity(FVector::ZeroVector);
				P->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
			}
		}
	}

	if (IFrontiersSaveable* S = Cast<IFrontiersSaveable>(Actor)) S->PostRestoreFromSave();
}

bool UFrontiersSaveSubsystem::HasSave(const FString& Slot) const
{
	return UGameplayStatics::DoesSaveGameExist(Slot, 0);
}

FString UFrontiersSaveSubsystem::GetMostRecentSlot() const
{
	FString Best;
	FDateTime BestTime = FDateTime::MinValue();
	for (const FString& Slot : { QuickSlot, AutoSlot })
	{
		if (!HasSave(Slot)) continue;
		const UFrontiersSaveGame* Save = Cast<UFrontiersSaveGame>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
		if (Save && (Best.IsEmpty() || Save->SavedAt > BestTime))
		{
			Best = Slot;
			BestTime = Save->SavedAt;
		}
	}
	return Best;
}

bool UFrontiersSaveSubsystem::SaveToSlot(const FString& Slot)
{
	UWorld* World = GetWorld();
	if (!World) return false;

	UFrontiersSaveGame* Save = Cast<UFrontiersSaveGame>(UGameplayStatics::CreateSaveGameObject(UFrontiersSaveGame::StaticClass()));
	Save->MapName = World->GetMapName();
	Save->SavedAt = FDateTime::UtcNow();
	Save->DestroyedPlacedActors = DestroyedPlaced.Array();

	if (AFrontiersVRCharacter* Player = Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(World, 0)))
	{
		CaptureActor(Player, Save->Player, false);
		// Store the floor point under the head and the head yaw, which is what the player perceives.
		const FVector Floor = Player->GetActorLocation() - FVector(0, 0, Player->GetSimpleCollisionHalfHeight());
		Save->Player.Transform = FTransform(FRotator(0.f, Player->Camera->GetComponentRotation().Yaw, 0.f), Floor);
	}

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* A = *It;
		if (!IsValid(A) || !A->Implements<UFrontiersSaveable>() || A->IsA<AFrontiersVRCharacter>()) continue;
		const bool bDynamic = A->Tags.Contains(FrontiersTags::Dynamic);
		FActorSaveRecord& Rec = bDynamic ? Save->DynamicActors.AddDefaulted_GetRef() : Save->PlacedActors.AddDefaulted_GetRef();
		CaptureActor(A, Rec, bDynamic);
	}

	const bool bOk = UGameplayStatics::SaveGameToSlot(Save, Slot, 0);
	UE_LOG(LogFrontiers, Log, TEXT("Save '%s': %s (%d placed, %d dynamic, %d consumed)"), *Slot, bOk ? TEXT("ok") : TEXT("FAILED"),
		Save->PlacedActors.Num(), Save->DynamicActors.Num(), Save->DestroyedPlacedActors.Num());
	OnSaved.Broadcast(Slot, bOk);
	return bOk;
}

bool UFrontiersSaveSubsystem::LoadFromSlot(const FString& Slot)
{
	UWorld* World = GetWorld();
	if (!World || !HasSave(Slot)) return false;

	UFrontiersSaveGame* Save = Cast<UFrontiersSaveGame>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
	if (!Save)
	{
		OnLoaded.Broadcast(Slot, false);
		return false;
	}
	if (Save->Version > UFrontiersSaveGame::CurrentVersion)
	{
		UE_LOG(LogFrontiers, Warning, TEXT("Save '%s' is from a newer version (%d)"), *Slot, Save->Version);
		OnLoaded.Broadcast(Slot, false);
		return false;
	}
	if (Save->MapName != World->GetMapName())
	{
		UE_LOG(LogFrontiers, Warning, TEXT("Save '%s' belongs to map %s, current is %s; loading anyway"), *Slot, *Save->MapName, *World->GetMapName());
	}

	TGuardValue<bool> LoadingGuard(bLoading, true);

	AFrontiersVRCharacter* Player = Cast<AFrontiersVRCharacter>(UGameplayStatics::GetPlayerPawn(World, 0));
	if (Player)
	{
		Player->LeftHand->Release(false);
		Player->RightHand->Release(false);
	}

	// 1) Clear runtime-spawned actors and index placed ones.
	TMap<FName, AActor*> Placed;
	TArray<AActor*> ToDestroy;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* A = *It;
		if (!IsValid(A) || !A->Implements<UFrontiersSaveable>() || A->IsA<AFrontiersVRCharacter>()) continue;
		if (A->Tags.Contains(FrontiersTags::Dynamic)) ToDestroy.Add(A);
		else Placed.Add(A->GetFName(), A);
	}
	for (AActor* A : ToDestroy) A->Destroy();

	// 2) Placed actors that were used up stay gone.
	DestroyedPlaced = TSet<FName>(Save->DestroyedPlacedActors);
	for (const FName& N : Save->DestroyedPlacedActors)
	{
		if (AActor** Found = Placed.Find(N))
		{
			(*Found)->Destroy();
			Placed.Remove(N);
		}
	}

	// 3) Placed actors get their state back.
	TArray<TPair<AActor*, FName>> ToHolster;
	for (const FActorSaveRecord& Rec : Save->PlacedActors)
	{
		if (AActor** Found = Placed.Find(Rec.ActorName))
		{
			RestoreActor(*Found, Rec, true);
			if (!Rec.HolsterName.IsNone()) ToHolster.Emplace(*Found, Rec.HolsterName);
		}
	}

	// 4) Dynamic actors are respawned.
	for (const FActorSaveRecord& Rec : Save->DynamicActors)
	{
		UClass* Cls = Rec.ActorClass.TryLoadClass<AActor>();
		if (!Cls) continue;
		AActor* A = World->SpawnActorDeferred<AActor>(Cls, Rec.Transform, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!A) continue;
		A->Tags.AddUnique(FrontiersTags::Dynamic);
		ReadObject(A, Rec.ActorData); // before BeginPlay so construction sees the saved ids
		A->FinishSpawning(Rec.Transform);
		RestoreActor(A, Rec, true);
		if (!Rec.HolsterName.IsNone()) ToHolster.Emplace(A, Rec.HolsterName);
	}

	// 5) Player last, then put holstered items back on the body.
	if (Player)
	{
		RestoreActor(Player, Save->Player, false);
		Player->TeleportPlayerTo(Save->Player.Transform.GetLocation(), Save->Player.Transform.Rotator().Yaw, true);

		TInlineComponentArray<UHolsterComponent*> Holsters(Player);
		for (const TPair<AActor*, FName>& P : ToHolster)
		{
			for (UHolsterComponent* H : Holsters)
			{
				if (H->GetFName() == P.Value) { H->Store(P.Key); break; }
			}
		}
	}

	UE_LOG(LogFrontiers, Log, TEXT("Loaded '%s' (%d placed, %d dynamic)"), *Slot, Save->PlacedActors.Num(), Save->DynamicActors.Num());
	OnLoaded.Broadcast(Slot, true);
	return true;
}
