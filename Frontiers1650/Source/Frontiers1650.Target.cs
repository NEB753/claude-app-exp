using UnrealBuildTool;

public class Frontiers1650Target : TargetRules
{
	public Frontiers1650Target(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V5;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
		ExtraModuleNames.Add("Frontiers1650");
	}
}
