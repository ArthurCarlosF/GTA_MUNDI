using UnrealBuildTool;
public class GTA_MUNDIEditorTarget : TargetRules {
 public GTA_MUNDIEditorTarget(TargetInfo Target) : base(Target) {
 Type = TargetType.Editor;
 DefaultBuildSettings = BuildSettingsVersion.V5;
 IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
 bUseAdaptiveUnityBuild = false;
 ExtraModuleNames.Add("GTA_MUNDI");
 }
}
