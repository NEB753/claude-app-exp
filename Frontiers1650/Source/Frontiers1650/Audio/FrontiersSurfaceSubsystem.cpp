#include "Audio/FrontiersSurfaceSubsystem.h"

#include "Engine/World.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

UFrontiersSurfaceSubsystem* UFrontiersSurfaceSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UFrontiersSurfaceSubsystem>() : nullptr;
}

void UFrontiersSurfaceSubsystem::LoadIfNeeded()
{
	if (bTriedLoad)
	{
		return;
	}
	bTriedLoad = true;
	const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/SurfaceMap.f1sm"));
	TArray<uint8> File;
	if (!FFileHelper::LoadFileToArray(File, *Path, FILEREAD_Silent))
	{
		UE_LOG(LogTemp, Warning, TEXT("Surface map not found (%s): footsteps use physical materials only"), *Path);
		return;
	}
	// 'F1SM', int32 version, float x0, float y0, float cell, int32 w, int32 h, int32 zlib bytes, data (little-endian)
	constexpr int32 HeaderBytes = 4 + 4 * 7;
	if (File.Num() < HeaderBytes || FMemory::Memcmp(File.GetData(), "F1SM", 4) != 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("Surface map %s: bad header"), *Path);
		return;
	}
	auto ReadI = [&File](int32 Offset) { int32 V; FMemory::Memcpy(&V, File.GetData() + Offset, 4); return V; };
	auto ReadF = [&File](int32 Offset) { float V; FMemory::Memcpy(&V, File.GetData() + Offset, 4); return V; };
	const int32 Version = ReadI(4);
	const float X0 = ReadF(8), Y0 = ReadF(12), Cell = ReadF(16);
	const int32 W = ReadI(20), H = ReadI(24), ZBytes = ReadI(28);
	if (Version != 1 || W <= 0 || H <= 0 || Cell <= 0.f || ZBytes <= 0 || HeaderBytes + ZBytes > File.Num())
	{
		UE_LOG(LogTemp, Warning, TEXT("Surface map %s: unsupported (version %d, %dx%d)"), *Path, Version, W, H);
		return;
	}
	TArray<uint8> Raw;
	Raw.SetNumUninitialized(W * H);
	if (!FCompression::UncompressMemory(NAME_Zlib, Raw.GetData(), Raw.Num(), File.GetData() + HeaderBytes, ZBytes))
	{
		UE_LOG(LogTemp, Warning, TEXT("Surface map %s: decompression failed"), *Path);
		return;
	}
	Cells = MoveTemp(Raw);
	Origin = FVector2f(X0, Y0);
	CellCm = Cell;
	Width = W;
	Height = H;
	UE_LOG(LogTemp, Log, TEXT("Surface map: %dx%d cells of %.0f cm"), W, H, Cell);
}

bool UFrontiersSurfaceSubsystem::SampleMap(const FVector& P, EFrontiersSurface& Out)
{
	LoadIfNeeded();
	if (Cells.Num() == 0)
	{
		return false;
	}
	const int32 C = FMath::FloorToInt((static_cast<float>(P.X) - Origin.X) / CellCm);
	const int32 R = FMath::FloorToInt((static_cast<float>(P.Y) - Origin.Y) / CellCm);
	if (C < 0 || R < 0 || C >= Width || R >= Height)
	{
		return false;
	}
	const uint8 V = Cells[R * Width + C];
	if (V >= static_cast<uint8>(EFrontiersSurface::MAX))
	{
		return false;
	}
	Out = static_cast<EFrontiersSurface>(V);
	return true;
}

bool UFrontiersSurfaceSubsystem::FromPhysicalSurface(uint8 PhysicalSurface, EFrontiersSurface& Out)
{
	// SurfaceType_Default = 0; SurfaceType1..9 = Dirt..Shell
	if (PhysicalSurface == 0 || PhysicalSurface > static_cast<uint8>(EFrontiersSurface::MAX))
	{
		return false;
	}
	Out = static_cast<EFrontiersSurface>(PhysicalSurface - 1);
	return true;
}

EFrontiersSurface UFrontiersSurfaceSubsystem::GetSurfaceAt(const FVector& WorldLocation)
{
	EFrontiersSurface S = EFrontiersSurface::Dirt;
	SampleMap(WorldLocation, S);
	return S;
}
