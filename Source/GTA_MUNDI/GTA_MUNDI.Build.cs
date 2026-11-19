using UnrealBuildTool;
public class GTA_MUNDI : ModuleRules {
 public GTA_MUNDI(ReadOnlyTargetRules Target) : base(Target) {
 PCHUsage = PCHUsageMode.NoPCHs;
 bUseUnity = true;
 MinSourceFilesForUnityBuildOverride = 1;
 bEnableExceptions = true;
 PublicDependencyModuleNames.AddRange(new string[] {"Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent", "Json", "JsonUtilities", "HTTP", "ImageWrapper"});
 }
}
