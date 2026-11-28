using UnrealBuildTool;

public class Frontiers1650EditorTarget : TargetRules
{
	public Frontiers1650EditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V5;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
		ExtraModuleNames.Add("Frontiers1650");
	}
}
