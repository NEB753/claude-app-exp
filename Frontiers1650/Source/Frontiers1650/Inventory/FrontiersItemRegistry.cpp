#include "Inventory/FrontiersItemRegistry.h"
#include "Inventory/FrontiersItemActor.h"
#include "Weapons/ReloadTool.h"
#include "Frontiers1650.h"
#include "Core/FrontiersTypes.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	FFrontiersItemInfo MakeItem(FName Id, const TCHAR* Name, EFrontiersItemCategory Cat, float Kg, int32 Stack,
		const TCHAR* MeshPath, FVector Scale)
	{
		FFrontiersItemInfo I;
		I.ItemId = Id;
		I.DisplayName = FText::FromString(Name);
		I.Category = Cat;
		I.UnitWeightKg = Kg;
		I.MaxStack = Stack;
		I.Mesh = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(MeshPath));
		I.MeshScale = Scale;
		return I;
	}
}

void UFrontiersItemRegistry::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	BuildBuiltIns(Items);
	RegisterAssets();
}

UFrontiersItemRegistry* UFrontiersItemRegistry::Get(const UObject* WorldContext)
{
	const UGameInstance* GI = UGameplayStatics::GetGameInstance(WorldContext);
	return GI ? GI->GetSubsystem<UFrontiersItemRegistry>() : nullptr;
}

const FFrontiersItemInfo* UFrontiersItemRegistry::FindBuiltIn(FName ItemId)
{
	static TMap<FName, FFrontiersItemInfo> BuiltIns;
	if (BuiltIns.Num() == 0)
	{
		BuildBuiltIns(BuiltIns);
	}
	return BuiltIns.Find(ItemId);
}

const FFrontiersItemInfo* UFrontiersItemRegistry::FindAny(const UObject* WorldContext, FName ItemId)
{
	if (WorldContext && WorldContext->GetWorld() && WorldContext->GetWorld()->IsGameWorld())
	{
		if (const UFrontiersItemRegistry* Reg = Get(WorldContext))
		{
			if (const FFrontiersItemInfo* I = Reg->Find(ItemId)) return I;
		}
	}
	return FindBuiltIn(ItemId);
}

void UFrontiersItemRegistry::BuildBuiltIns(TMap<FName, FFrontiersItemInfo>& Out)
{
	auto RegisterItem = [&Out](const FFrontiersItemInfo& I) { Out.Add(I.ItemId, I); };
	using namespace FrontiersItems;
	const TCHAR* Cyl = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
	const TCHAR* Sph = TEXT("/Engine/BasicShapes/Sphere.Sphere");
	const TCHAR* Cube = TEXT("/Engine/BasicShapes/Cube.Cube");

	// Split firewood / building log. ~1 m long, 15 cm across: small enough to carry one-handed in VR.
	FFrontiersItemInfo LogItem = MakeItem(Log, TEXT("Log"), EFrontiersItemCategory::Resource, 4.f, 10, Cyl, FVector(0.15f, 0.15f, 1.0f));
	LogItem.FuelSeconds = 180.f;
	RegisterItem(LogItem);

	FFrontiersItemInfo BerryItem = MakeItem(Berries, TEXT("Handful of berries"), EFrontiersItemCategory::Food, 0.1f, 20, Sph, FVector(0.08f));
	BerryItem.Nutrition = 4.f; BerryItem.Hydration = 2.f;
	RegisterItem(BerryItem);

	// Groundnut (Apios americana): a documented Indigenous and colonial food in the Northeast.
	FFrontiersItemInfo NutItem = MakeItem(Groundnut, TEXT("Groundnut"), EFrontiersItemCategory::Food, 0.1f, 20, Sph, FVector(0.06f, 0.06f, 0.045f));
	NutItem.Nutrition = 7.f;
	RegisterItem(NutItem);

	FFrontiersItemInfo FishR = MakeItem(FishRaw, TEXT("Raw fish"), EFrontiersItemCategory::Food, 0.8f, 4, Sph, FVector(0.35f, 0.1f, 0.12f));
	FishR.Nutrition = 4.f; FishR.HealthEffect = -6.f; FishR.CookedItemId = FishCooked; FishR.CookSeconds = 25.f;
	RegisterItem(FishR);
	FFrontiersItemInfo FishC = MakeItem(FishCooked, TEXT("Cooked fish"), EFrontiersItemCategory::Food, 0.7f, 4, Sph, FVector(0.35f, 0.1f, 0.12f));
	FishC.Nutrition = 20.f; FishC.Hydration = 2.f;
	RegisterItem(FishC);

	FFrontiersItemInfo VenR = MakeItem(VenisonRaw, TEXT("Raw venison"), EFrontiersItemCategory::Food, 1.f, 4, Cube, FVector(0.2f, 0.12f, 0.08f));
	VenR.Nutrition = 5.f; VenR.HealthEffect = -8.f; VenR.CookedItemId = VenisonCooked; VenR.CookSeconds = 35.f;
	RegisterItem(VenR);
	FFrontiersItemInfo VenC = MakeItem(VenisonCooked, TEXT("Roast venison"), EFrontiersItemCategory::Food, 0.9f, 4, Cube, FVector(0.2f, 0.12f, 0.08f));
	VenC.Nutrition = 30.f;
	RegisterItem(VenC);

	// Ammunition: a measured powder charge in a wooden bottle (bandolier "charger"), and a lead ball.
	FFrontiersItemInfo Charge = MakeItem(PowderCharge, TEXT("Powder charge"), EFrontiersItemCategory::Ammunition, 0.04f, 12, Cyl, FVector(0.03f, 0.03f, 0.08f));
	Charge.PickupClass = TSoftClassPtr<AActor>(FSoftObjectPath(APowderChargeTool::StaticClass()));
	RegisterItem(Charge);
	FFrontiersItemInfo Ball = MakeItem(MusketBall, TEXT("Lead ball"), EFrontiersItemCategory::Ammunition, 0.035f, 30, Sph, FVector(0.019f));
	Ball.PickupClass = TSoftClassPtr<AActor>(FSoftObjectPath(AMusketBallTool::StaticClass()));
	RegisterItem(Ball);
	FFrontiersItemInfo Match = MakeItem(MatchCord, TEXT("Match cord"), EFrontiersItemCategory::Ammunition, 0.05f, 5, Cyl, FVector(0.01f, 0.01f, 0.6f));
	RegisterItem(Match);
}

void UFrontiersItemRegistry::RegisterAssets()
{
	FAssetRegistryModule& ARM = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry"));
	TArray<FAssetData> Assets;
	ARM.Get().GetAssetsByClass(UFrontiersItemDefinition::StaticClass()->GetClassPathName(), Assets, true);
	for (const FAssetData& AD : Assets)
	{
		if (const UFrontiersItemDefinition* Def = Cast<UFrontiersItemDefinition>(AD.GetAsset()))
		{
			if (!Def->Info.ItemId.IsNone())
			{
				RegisterItem(Def->Info);
			}
		}
	}
	UE_LOG(LogFrontiers, Log, TEXT("Item registry: %d items (%d from assets)"), Items.Num(), Assets.Num());
}

void UFrontiersItemRegistry::RegisterItem(const FFrontiersItemInfo& Info)
{
	Items.Add(Info.ItemId, Info);
}

bool UFrontiersItemRegistry::FindItem(FName ItemId, FFrontiersItemInfo& OutInfo) const
{
	if (const FFrontiersItemInfo* I = Items.Find(ItemId))
	{
		OutInfo = *I;
		return true;
	}
	return false;
}

AActor* UFrontiersItemRegistry::SpawnItemActor(FName ItemId, int32 Count, const FTransform& Transform)
{
	UWorld* World = GetWorld();
	const FFrontiersItemInfo* Info = Items.Find(ItemId);
	if (!World || !Info)
	{
		UE_LOG(LogFrontiers, Warning, TEXT("SpawnItemActor: unknown item %s"), *ItemId.ToString());
		return nullptr;
	}

	UClass* Cls = Info->PickupClass.IsNull() ? AFrontiersItemActor::StaticClass() : Info->PickupClass.LoadSynchronous();
	if (!Cls) Cls = AFrontiersItemActor::StaticClass();

	AActor* Spawned = World->SpawnActorDeferred<AActor>(Cls, Transform, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Spawned) return nullptr;
	if (AFrontiersItemActor* Item = Cast<AFrontiersItemActor>(Spawned))
	{
		Item->ItemId = ItemId;
		Item->Count = FMath::Max(1, Count);
	}
	Spawned->Tags.AddUnique(FrontiersTags::Dynamic);
	Spawned->FinishSpawning(Transform);
	return Spawned;
}
