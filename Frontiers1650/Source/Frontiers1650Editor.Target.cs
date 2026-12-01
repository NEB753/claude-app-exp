using UnrealBuildTool;

public class Frontiers1650EditorTarget : TargetRules
{
	public Frontiers1650EditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Frontiers1650");
	}
}
