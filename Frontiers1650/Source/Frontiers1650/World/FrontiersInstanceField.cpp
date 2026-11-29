#include "World/FrontiersInstanceField.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

AFrontiersInstanceField::AFrontiersInstanceField()
{
	PrimaryActorTick.bCanEverTick = false;
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	SetRootComponent(Root);
}

bool AFrontiersInstanceField::LoadCsv(const FString& InPath, TArray<FTransform>& Out)
{
	FString Path = InPath;
	if (FPaths::IsRelative(Path))
	{
		Path = FPaths::Combine(FPaths::ProjectDir(), Path);
	}
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *Path))
	{
		UE_LOG(LogTemp, Warning, TEXT("InstanceField: cannot read %s"), *Path);
		return false;
	}
	Out.Reserve(Out.Num() + Lines.Num());
	TArray<FString> Cells;
	for (int32 i = 1; i < Lines.Num(); ++i) // skip header
	{
		Cells.Reset();
		Lines[i].ParseIntoArray(Cells, TEXT(","), true);
		if (Cells.Num() < 5)
		{
			continue;
		}
		const FVector Loc(FCString::Atof(*Cells[0]), FCString::Atof(*Cells[1]), FCString::Atof(*Cells[2]));
		const FRotator Rot(0.f, FCString::Atof(*Cells[3]), 0.f);
		const float S = FCString::Atof(*Cells[4]);
		Out.Emplace(Rot.Quaternion(), Loc, FVector(S));
	}
	return true;
}

int32 AFrontiersInstanceField::Rebuild()
{
	for (UHierarchicalInstancedStaticMeshComponent* H : Built)
	{
		if (H)
		{
			RemoveInstanceComponent(H);
			H->DestroyComponent();
		}
	}
	Built.Reset();

	int32 Total = 0;
	for (const FFrontiersInstanceSet& Set : Sets)
	{
		if (!Set.Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("InstanceField: set %s has no mesh"), *Set.Name.ToString());
			continue;
		}
		TArray<FTransform> Xforms;
		if (!LoadCsv(Set.CsvPath, Xforms) || Xforms.Num() == 0)
		{
			continue;
		}
		const FName CompName = MakeUniqueObjectName(this, UHierarchicalInstancedStaticMeshComponent::StaticClass(),
			*FString::Printf(TEXT("HISM_%s"), *Set.Name.ToString()));
		UHierarchicalInstancedStaticMeshComponent* H = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, CompName, RF_Transactional);
		H->CreationMethod = EComponentCreationMethod::Instance;
		H->SetMobility(EComponentMobility::Static);
		H->SetupAttachment(GetRootComponent());
		H->SetStaticMesh(Set.Mesh);
		H->SetCullDistances(FMath::RoundToInt(Set.CullStart), FMath::RoundToInt(Set.CullEnd));
		H->SetCollisionEnabled(Set.bCollision ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		if (Set.bCollision)
		{
			H->SetCollisionProfileName(TEXT("BlockAll"));
		}
		H->SetCanEverAffectNavigation(Set.bCollision);
		H->SetCastShadow(Set.bCastShadow);
		H->bAffectDistanceFieldLighting = false;
		AddInstanceComponent(H);
		H->RegisterComponent();
		H->AddInstances(Xforms, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ true);
		Built.Add(H);
		Total += Xforms.Num();
		UE_LOG(LogTemp, Log, TEXT("InstanceField: %s -> %d instances"), *Set.Name.ToString(), Xforms.Num());
	}
	return Total;
}

int32 AFrontiersInstanceField::GetInstanceCount() const
{
	int32 N = 0;
	for (const UHierarchicalInstancedStaticMeshComponent* H : Built)
	{
		N += H ? H->GetInstanceCount() : 0;
	}
	return N;
}
