"""Copernicus GLO-30 public DSM, no AWS account/credentials needed."""
import hashlib,json,urllib.request
from disk_guard import ROOT,check
folder=ROOT/'Data/raw/dem';folder.mkdir(parents=True,exist_ok=True)
records=[]
for lat in (20,21):
 for lon in (44,45):
    tile=f'Copernicus_DSM_COG_10_S{lat}_00_W0{lon}_00_DEM'
    url=f'https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif'
    out=folder/(tile+'.tif')
    if not out.exists():
        check(200*1024**2)
        with urllib.request.urlopen(url,timeout=60) as response,out.open('wb') as target:
            while block:=response.read(1024**2):check(4*len(block));target.write(block)
    records.append({'name':out.name,'url':url,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()})
    print(out.name,out.stat().st_size,flush=True)
license_url='https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf'
license_path=ROOT/'Data/Copernicus_DEM_License.pdf'
if not license_path.exists():
 with urllib.request.urlopen(license_url,timeout=30) as response:license_path.write_bytes(response.read())
geoid_url='https://cdn.proj.org/us_nga_egm08_25.tif'
geoid_path=folder/'us_nga_egm08_25.tif'
if not geoid_path.exists():
 check(100*1024**2)
 with urllib.request.urlopen(geoid_url,timeout=60) as response,geoid_path.open('wb') as target:
  while block:=response.read(1024**2):check(4*len(block));target.write(block)
records.append({'name':geoid_path.name,'url':geoid_url,'sha256':hashlib.sha256(geoid_path.read_bytes()).hexdigest(),'purpose':'EGM2008 geoid undulation; h_ellipsoid = H_orthometric + N'})
(ROOT/'Data/dem_provenance.json').write_text(json.dumps({'source':'Copernicus DEM GLO-30 public 2021 release','license':license_url,'vertical_datum':'EGM2008 orthometric heights','type':'Digital surface model, includes vegetation/buildings; not bare-earth survey','tiles':records},indent=2),encoding='utf-8')
