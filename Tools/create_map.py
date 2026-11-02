import unreal
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
unreal.EditorAssetLibrary.make_directory('/Game/Materials')
path='/Game/Materials/M_World'
material=unreal.EditorAssetLibrary.load_asset(path)
if material is None:
    material=asset_tools.create_asset('M_World','/Game/Materials',unreal.Material,unreal.MaterialFactoryNew())
    material.set_editor_property('two_sided', True)
    vertex=unreal.MaterialEditingLibrary.create_material_expression(material,unreal.MaterialExpressionVertexColor)
    unreal.MaterialEditingLibrary.connect_material_property(vertex,'RGB',unreal.MaterialProperty.MP_BASE_COLOR)
    rough=unreal.MaterialEditingLibrary.create_material_expression(material,unreal.MaterialExpressionConstant)
    rough.set_editor_property('r',.88)
    unreal.MaterialEditingLibrary.connect_material_property(rough,'',unreal.MaterialProperty.MP_ROUGHNESS)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
unreal.EditorLevelLibrary.new_level('/Game/Maps/Bootstrap')
unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,250),unreal.Rotator(0,0,0))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
