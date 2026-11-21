"""Create pavement category materials from licensed Epic Starter Content textures.

Texture appearance is representative, not a photographic survey of each street.
"""
from pathlib import Path
import shutil
import unreal as u

ROOT=Path(u.Paths.project_dir()).resolve()
SOURCE=Path('D:/UE_5.5/Samples/StarterContent/Content/StarterContent/Textures')
TEXTURES=ROOT/'Content/StarterContent/Textures'
TEXTURES.mkdir(parents=True,exist_ok=True)
for prefix in ('T_Ground_Gravel','T_Concrete_Poured','T_CobbleStone_Smooth','T_Wood_Pine','T_Metal_Steel'):
    for suffix in ('_D','_N'):
        filename=prefix+suffix+'.uasset';source=SOURCE/filename
        if source.exists() and not (TEXTURES/filename).exists():shutil.copy2(source,TEXTURES/filename)
u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game/StarterContent/Textures'],force_rescan=True)
TOOLS=u.AssetToolsHelpers.get_asset_tools();LIB=u.EditorAssetLibrary;MAT=u.MaterialEditingLibrary
LIB.make_directory('/Game/Roads/Materials')
SETTINGS={
 'Asphalt':('T_Ground_Gravel',16.,(.065,.07,.075),.23,.96,0.),
 'Concrete':('T_Concrete_Poured',.65,(.42,.40,.37),.42,.88,0.),
 'Curb':('T_Concrete_Poured',1.,(.68,.67,.62),.22,.94,0.),
 'Paint_White':('T_Concrete_Poured',1.,(.94,.94,.88),0.,.8,0.),
 'Paint_Yellow':('T_Concrete_Poured',1.,(.95,.66,.035),0.,.8,0.),
 'Gravel':('T_Ground_Gravel',2.,(.52,.45,.35),.65,.98,0.),
 'Dirt':('T_Ground_Gravel',3.,(.30,.16,.075),.13,.99,0.),
 'Unpaved':('T_Ground_Gravel',2.5,(.33,.24,.15),.25,.99,0.),
 'Cobble':('T_CobbleStone_Smooth',3.,(.38,.36,.33),.7,.9,0.),
 'Pavers':('T_CobbleStone_Smooth',4.,(.5,.47,.42),.5,.9,0.),
 'Paved':('T_Concrete_Poured',1.,(.23,.24,.25),.15,.94,0.),
 'Unknown':('T_Concrete_Poured',1.,(.28,.29,.30),.1,.96,0.),
 'Metal':('T_Metal_Steel',1.,(.4,.43,.45),.3,.55,.7),
 'Wood':('T_Wood_Pine',1.,(.32,.23,.14),.4,.93,0.),
}

def node(mat,kind,**properties):
    n=MAT.create_material_expression(mat,kind)
    for k,v in properties.items():n.set_editor_property(k,v)
    return n

def connect(a,out,b,input_name):
    if not MAT.connect_material_expressions(a,out,b,input_name):raise RuntimeError('Material expression connection failed')

for category,(prefix,tiling,tint,strength,roughness,metallic) in SETTINGS.items():
    path='/Game/Roads/Materials/M_Road_'+category
    material=LIB.load_asset(path) if LIB.does_asset_exist(path) else TOOLS.create_asset('M_Road_'+category,'/Game/Roads/Materials',u.Material,u.MaterialFactoryNew())
    MAT.delete_all_material_expressions(material)
    material.set_editor_property('two_sided',False)
    uv=node(material,u.MaterialExpressionTextureCoordinate,u_tiling=tiling,v_tiling=tiling)
    base=LIB.load_asset('/Game/StarterContent/Textures/'+prefix+'_D') if LIB.does_asset_exist('/Game/StarterContent/Textures/'+prefix+'_D') else LIB.load_asset('/Game/StarterContent/Textures/T_Ground_Gravel_D')
    normal=LIB.load_asset('/Game/StarterContent/Textures/'+prefix+'_N') if LIB.does_asset_exist('/Game/StarterContent/Textures/'+prefix+'_N') else LIB.load_asset('/Game/StarterContent/Textures/T_Ground_Gravel_N')
    diffuse=node(material,u.MaterialExpressionTextureSample,texture=base)
    connect(uv,'',diffuse,'UVs')
    desaturate=node(material,u.MaterialExpressionDesaturation)
    connect(diffuse,'RGB',desaturate,'')
    fraction=node(material,u.MaterialExpressionConstant,r=1.)
    connect(fraction,'',desaturate,'Fraction')
    color=node(material,u.MaterialExpressionConstant3Vector,constant=u.LinearColor(*tint,1.))
    multiply=node(material,u.MaterialExpressionMultiply)
    connect(desaturate,'',multiply,'A');connect(color,'',multiply,'B')
    assert MAT.connect_material_property(multiply,'',u.MaterialProperty.MP_BASE_COLOR)
    normal_sample=node(material,u.MaterialExpressionTextureSample,texture=normal,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    connect(uv,'',normal_sample,'UVs')
    flat=node(material,u.MaterialExpressionConstant3Vector,constant=u.LinearColor(0,0,1,1))
    blend=node(material,u.MaterialExpressionLinearInterpolate,const_alpha=strength)
    connect(flat,'',blend,'A');connect(normal_sample,'RGB',blend,'B')
    assert MAT.connect_material_property(blend,'',u.MaterialProperty.MP_NORMAL)
    for prop,value in ((u.MaterialProperty.MP_ROUGHNESS,roughness),(u.MaterialProperty.MP_METALLIC,metallic),(u.MaterialProperty.MP_SPECULAR,.22)):
        scalar=node(material,u.MaterialExpressionConstant,r=value)
        assert MAT.connect_material_property(scalar,'',prop)
    MAT.recompile_material(material);LIB.save_loaded_asset(material,only_if_is_dirty=False)
    u.log('ROAD_MATERIAL_READY '+category)
u.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
u.log('ROAD_MATERIALS_SUCCESS')
