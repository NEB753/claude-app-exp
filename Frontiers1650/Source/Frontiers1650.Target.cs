using UnrealBuildTool;

public class Frontiers1650Target : TargetRules
{
	public Frontiers1650Target(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Frontiers1650");
	}
}
