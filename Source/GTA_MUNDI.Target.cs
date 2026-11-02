using UnrealBuildTool;
public class GTA_MUNDITarget : TargetRules {
 public GTA_MUNDITarget(TargetInfo Target) : base(Target) {
 Type = TargetType.Game;
 DefaultBuildSettings = BuildSettingsVersion.V5;
 IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
 bUseAdaptiveUnityBuild = false;
 ExtraModuleNames.Add("GTA_MUNDI");
 }
}
