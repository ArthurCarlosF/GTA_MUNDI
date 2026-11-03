import unreal
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
unreal.EditorAssetLibrary.make_directory('/Game/Materials')
path='/Game/Materials/M_World'
material=unreal.EditorAssetLibrary.load_asset(path)
if material is None:
    material=asset_tools.create_asset('M_World','/Game/Materials',unreal.Material,unreal.MaterialFactoryNew())
    material.set_editor_property('two_sided', True)
if unreal.MaterialEditingLibrary.get_material_property_input_node(material,unreal.MaterialProperty.MP_BASE_COLOR) is None:
    vertex=unreal.MaterialEditingLibrary.create_material_expression(material,unreal.MaterialExpressionVertexColor)
    if not unreal.MaterialEditingLibrary.connect_material_property(vertex,'',unreal.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError('Could not connect geographic vertex colors')
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log('M_World base color connected to actual mesh vertex colors')
if unreal.MaterialEditingLibrary.get_material_property_input_node(material,unreal.MaterialProperty.MP_ROUGHNESS) is None:
    rough=unreal.MaterialEditingLibrary.create_material_expression(material,unreal.MaterialExpressionConstant)
    rough.set_editor_property('r',.88)
    if not unreal.MaterialEditingLibrary.connect_material_property(rough,'',unreal.MaterialProperty.MP_ROUGHNESS):
        raise RuntimeError('Could not connect geographic material roughness')
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
unreal.EditorAssetLibrary.make_directory('/Game/Maps')
if unreal.EditorAssetLibrary.does_asset_exist('/Game/Maps/Bootstrap'):
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/Maps/Bootstrap')
elif not unreal.EditorLevelLibrary.new_level('/Game/Maps/Bootstrap'):
    raise RuntimeError('Could not create Bootstrap map')
if not any(isinstance(a,unreal.PlayerStart) for a in unreal.EditorLevelLibrary.get_all_level_actors()):
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,250),unreal.Rotator(0,0,0))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
