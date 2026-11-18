"""Import the licensed protagonist, PBR materials and locomotion in UE 5.5."""
import json
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.project_dir()).resolve()
RAW = ROOT/'Data/raw/characters/rocketbox'
DEST = '/Game/Protagonist'
TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
MAT = u.MaterialEditingLibrary
LIB.make_directory(DEST)


def import_task(filename, destination, name, options=None, force=False):
    if not force and LIB.does_asset_exist(destination+'/'+name):
        return LIB.load_asset(destination+'/'+name)
    task = u.AssetImportTask()
    for key, value in dict(filename=str(filename), destination_path=destination,
                           destination_name=name, automated=True, save=True,
                           replace_existing=force).items():
        task.set_editor_property(key, value)
    if options:
        task.set_editor_property('options', options)
    TOOLS.import_asset_tasks([task])
    u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    paths = task.get_editor_property('imported_object_paths')
    u.log('PROTAGONIST_IMPORTED '+str(paths))
    asset = LIB.load_asset(destination+'/'+name)
    if not asset:
        raise RuntimeError('Asset import failed: '+name)
    return asset


def scalar(material, value, prop):
    node = MAT.create_material_expression(material, u.MaterialExpressionConstant)
    node.set_editor_property('r', value)
    assert MAT.connect_material_property(node, '', prop)


textures = {}
for source in sorted((RAW/'Textures').glob('*.tga')):
    texture = import_task(source, DEST+'/Textures', 'T_'+source.stem)
    if '_normal' in source.stem:
        texture.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property('srgb', False)
    elif '_specular' in source.stem:
        texture.set_editor_property('srgb', False)
    texture.set_editor_property('max_texture_size', 2048)
    LIB.save_loaded_asset(texture, only_if_is_dirty=False)
    textures[source.stem] = texture

materials = {}
for part in ('body', 'head', 'opacity'):
    name = 'M_Protagonist_'+part.title()
    material = LIB.load_asset(DEST+'/Materials/'+name) if LIB.does_asset_exist(DEST+'/Materials/'+name) else None
    if material is None:
        material = TOOLS.create_asset(name, DEST+'/Materials', u.Material, u.MaterialFactoryNew())
    MAT.delete_all_material_expressions(material)
    color = MAT.create_material_expression(material, u.MaterialExpressionTextureSample)
    color.set_editor_property('texture', textures['m013_'+part+'_color'])
    assert MAT.connect_material_property(color, 'RGB', u.MaterialProperty.MP_BASE_COLOR)
    scalar(material, 0.0, u.MaterialProperty.MP_METALLIC)
    scalar(material, 0.32 if part == 'head' else 0.25, u.MaterialProperty.MP_SPECULAR)
    scalar(material, 0.62 if part == 'head' else 0.83, u.MaterialProperty.MP_ROUGHNESS)
    if part == 'opacity':
        material.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
        material.set_editor_property('two_sided', True)
        material.set_editor_property('opacity_mask_clip_value', 0.35)
        assert MAT.connect_material_property(color, 'A', u.MaterialProperty.MP_OPACITY_MASK)
    else:
        normal = MAT.create_material_expression(material, u.MaterialExpressionTextureSample)
        normal.set_editor_property('texture', textures['m013_'+part+'_normal'])
        normal.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        assert MAT.connect_material_property(normal, 'RGB', u.MaterialProperty.MP_NORMAL)
    material.set_editor_property('used_with_skeletal_mesh', True)
    MAT.recompile_material(material)
    LIB.save_loaded_asset(material, only_if_is_dirty=False)
    materials[part] = material

options = u.FbxImportUI()
for key, value in dict(import_mesh=True, import_as_skeletal=True,
                       mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,
                       automated_import_should_detect_type=False,
                       import_animations=False, import_materials=False,
                       import_textures=False, create_physics_asset=False).items():
    options.set_editor_property(key, value)
skeletal_options = options.get_editor_property('skeletal_mesh_import_data')
skeletal_options.set_editor_property('import_morph_targets', True)
skeletal_options.set_editor_property('normal_import_method', u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
mesh = import_task(RAW/'Export/Male_Adult_07_facial.fbx', DEST, 'SK_Protagonist', options)
if mesh.get_editor_property('skeleton') is None:
    mesh = import_task(RAW/'Export/Male_Adult_07_facial.fbx', DEST, 'SK_Protagonist', options, force=True)
slots = mesh.get_editor_property('materials')
for index, slot in enumerate(slots):
    slot_name = str(slot.get_editor_property('material_slot_name')).lower()
    part = 'opacity' if 'opacity' in slot_name else 'head' if 'head' in slot_name else 'body'
    slot.set_editor_property('material_interface', materials[part])
    slots[index] = slot
    u.log('PROTAGONIST_MATERIAL '+str(index)+' '+slot_name+' '+part)
mesh.set_editor_property('materials', slots)
LIB.save_loaded_asset(mesh, only_if_is_dirty=False)
skeleton = mesh.get_editor_property('skeleton')
if skeleton is None:
    raise RuntimeError('The imported human has no skeleton')
LIB.save_loaded_asset(skeleton)

animations = []
for name in ('Idle', 'Walk', 'Run'):
    opts = u.FbxImportUI()
    for key, value in dict(import_mesh=False, import_as_skeletal=True,
                           mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,
                           automated_import_should_detect_type=False,
                           import_animations=True, import_materials=False,
                           import_textures=False, skeleton=skeleton).items():
        opts.set_editor_property(key, value)
    data = opts.get_editor_property('anim_sequence_import_data')
    data.set_editor_property('use_default_sample_rate', True)
    sequence = import_task(RAW/('Animations/'+name+'.fbx'), DEST+'/Animations', 'A_Protagonist_'+name, opts)
    sequence.set_editor_property('enable_root_motion', False)
    sequence.set_editor_property('force_root_lock', True)
    sequence.set_editor_property('root_motion_root_lock', u.RootMotionRootLock.ANIM_FIRST_FRAME)
    LIB.save_loaded_asset(sequence, only_if_is_dirty=False)
    animations.append(sequence)

blend = LIB.load_asset(DEST+'/Animations/BS_Protagonist') if LIB.does_asset_exist(DEST+'/Animations/BS_Protagonist') else None
if blend is None:
    factory = u.BlendSpaceFactory1D()
    factory.set_editor_property('target_skeleton', skeleton)
    factory.set_editor_property('preview_skeletal_mesh', mesh)
    blend = TOOLS.create_asset('BS_Protagonist', DEST+'/Animations', u.BlendSpace1D, factory)
    parameters = blend.get_editor_property('blend_parameters')
    parameter = parameters[0]
    parameter.set_editor_property('display_name', 'Speed')
    parameter.set_editor_property('min', 0.0)
    parameter.set_editor_property('max', 850.0)
    parameter.set_editor_property('grid_num', 17)
    parameters[0] = parameter
    blend.set_editor_property('blend_parameters', parameters)
    samples = []
    for sequence, speed in zip(animations, (0.0, 450.0, 850.0)):
        sample = u.BlendSample()
        sample.set_editor_property('animation', sequence)
        sample.set_editor_property('sample_value', u.Vector(speed, 0, 0))
        sample.set_editor_property('rate_scale', 1.0)
        samples.append(sample)
    blend.set_editor_property('sample_data', samples)
    LIB.save_loaded_asset(blend, only_if_is_dirty=False)

assert u.PlanetProtagonist.rebuild_editor_locomotion(blend), 'Locomotion has no valid samples'
LIB.save_loaded_asset(blend, only_if_is_dirty=False)

bounds = mesh.get_bounds()
report = {'mesh': mesh.get_path_name(), 'skeleton': skeleton.get_path_name(),
          'materials': [s.get_editor_property('material_interface').get_path_name() for s in mesh.get_editor_property('materials')],
          'animations': [a.get_path_name() for a in animations], 'blendspace': blend.get_path_name(),
          'bounds_cm': {'origin': [bounds.origin.x, bounds.origin.y, bounds.origin.z],
                        'half_extent': [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z]},
          'license': 'MIT / Copyright (c) 2020 Microsoft'}
(ROOT/'Artifacts/protagonist_import.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
u.log('PROTAGONIST_IMPORT_SUCCESS '+json.dumps(report))
