#include "World/FrontiersPickupSubsystem.h"
#include "World/FrontiersInstanceField.h"

int32 UFrontiersPickupSubsystem::WakeNear(const FVector& Location, float Radius)
{
	int32 N = 0;
	for (int32 i = Fields.Num() - 1; i >= 0; --i)
	{
		if (AFrontiersInstanceField* F = Fields[i].Get())
		{
			N += F->WakePickupsNear(Location, Radius);
		}
		else
		{
			Fields.RemoveAtSwap(i);
		}
	}
	return N;
}
