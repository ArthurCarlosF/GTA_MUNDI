# Créditos dos dados

Pavimentação e geometria viária: Prefeitura de Contagem / GeoContagem, camadas públicas Pavimentação, Malha Viária e Canteiro Central; catálogo municipal CC BY 4.0. Prefeitura de Belo Horizonte / Prodabel: Trecho com Pavimentação ativo (20261001), Circulação Viária e Meio Fio (20261103), Canteiro Central e Faixa de Rodagem Rodovia (20261001), Fiscalização Eletrônica (20261103), Creative Commons Attribution conforme os catálogos. URLs, hashes e interpretação dos campos em `Data/references/roads_sources.json`; pesquisa e exclusões em `Data/references/road_source_inventory.json`. Largura do logradouro não é largura da pista. A data de exportação não é a data de levantamento; datas por registro são preservadas. Geometria derivada mantém atribuição OSM/ODbL; estimativas e divergências ficam identificadas.

Referências locais de pavimento e pintura: © Grab and KartaView Contributors, CC BY-SA 4.0, https://kartaview.org/terms e https://creativecommons.org/licenses/by-sa/4.0/ . Observações visuais datadas, IDs, autores quando disponibilizados e URLs originais em `Data/references/road_photo_observations.json`. As interpretações e adaptações de pintura são disponibilizadas sob a mesma licença; dimensões, fase e posicionamento das marcas são representativos. Fotografias originais somente em cache interno de revisão, sem incorporação como textura ou fotografia distribuída. Não comprovam o estado atual de uma rua inteira.

Materiais representativos de pavimento: texturas Gravel, Concrete Poured, CobbleStone Smooth, Wood Pine e Metal Steel do Epic Games Starter Content incluído com Unreal Engine 5.5.4, utilizadas conforme a licença da Engine. Preparação em `Tools/create_road_materials.py`. São materiais de categoria, sem fotografia extraída do Google e sem afirmar que reproduzem o acabamento individual de uma rua real.

Minimapa aéreo: fotos de agosto de 2023 da Prefeitura Municipal de Contagem / GeoContagem, sensor ADS100, exibidas pelo serviço público `Hosted/Imagem_2023/MapServer`; complemento da Prefeitura de Belo Horizonte / Prodabel, `Ortofoto2015`, exibido pelo WMS público. Fontes: https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/Hosted/Imagem_2023/MapServer e https://geoservicos.pbh.gov.br/ortofoto/ORTOFOTO/wms . O catálogo e os limites de uso conhecidos são registrados em `Data/references/aerial_sources.json`. Atribuição também aparece no minimapa. As fotografias são carregadas por HTTPS e mantidas somente num cache de memória limitado durante a sessão; não há exportação em massa nem imagens empacotadas para redistribuição. As datas e cores podem diferir do Google Maps; nenhuma imagem do Google foi usada.

Protagonista humano e três animações de locomoção: Microsoft Rocketbox Avatar Library, `Male_Adult_07_facial`, Copyright (c) 2020 Microsoft, licença MIT. Fonte: https://github.com/microsoft/Microsoft-Rocketbox . A licença integral está em `Data/licenses/Microsoft_Rocketbox_LICENSE.txt` e acompanha a distribuição Windows. Texturas de pele, tecido e cabelo adaptadas a materiais da Unreal; modelo de 1,82 m com esqueleto e formas faciais. Nenhum modelo, rosto, textura ou animação de GTA foi utilizado. Fontes fixadas e hashes em `Data/references/protagonist_sources.json`; reprodução por `Tools/fetch_protagonist.py` e `Tools/import_protagonist.py`.

Personagem Manny e animações: conteúdo oficial dos templates da Epic Games, incluído na instalação Unreal Engine 5.5.4. Uso neste projeto Unreal conforme termos da Engine: https://www.unrealengine.com/eula/unreal . Os arquivos não foram criados originalmente por este projeto; a preparação é reproduzida por Tools/Environment/install_template_assets.ps1.

Map data © OpenStreetMap contributors. Dados derivados da base OpenStreetMap sob Open Database License (ODbL) 1.0.
https://www.openstreetmap.org/copyright
https://opendatacommons.org/licenses/odbl/1-0/

Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018.
Fonte: Copernicus DEM GLO-30 public, release 2021, acessado em 2026-11-02 pelo registro AWS Open Data.
https://registry.opendata.aws/copernicus-dem/
Licença copiada em Data/Copernicus_DEM_License.pdf e referenciada em Data/dem_provenance.json.

Geóide EGM2008: NGA, distribuição em GeoTIFF pelo PROJ CDN. Correção vertical de ortométrica para elipsoidal.
https://cdn.proj.org/us_nga_egm08_25.tif
https://earth-info.nga.mil/

Ruas e contornos seguem a completude do OSM. Alturas e larguras sem informações são estimadas. O DSM inclui estruturas/vegetação e não fornece fachadas. Não foram usadas imagens ou modelos do Google Maps/Street View.

O código do jogo é separado dessas bases de dados. Bibliotecas de ferramentas offline (PROJ/pyproj, rasterio/GDAL, scipy, numpy e shapely/GEOS) mantêm suas licenças próprias nos pacotes em Dependencies/python.

Referência visual ViaShopping: Andrevruas, Viashopping1.jpg, fotografia de 14/08/2026, Wikimedia Commons, CC BY-SA 4.0. Fonte: https://commons.wikimedia.org/wiki/File:Viashopping1.jpg . Licença: https://creativecommons.org/licenses/by-sa/4.0/ . Fotografia original preservada em Data/references; não incorporada como textura. Levantamento e limites registrados em Data/references/survey.json.

Chaminés da Itaú: posições e alturas das quatro feições OSM identificadas no levantamento, faixa de altura e patrimônio confirmados pela Prefeitura de Contagem: https://portal.contagem.mg.gov.br/portal/turismo/0/9/66979/chamines-da-itau . Diâmetros e acabamento da modelagem são aproximações.

Camada municipal de edificações: Prefeitura de Belo Horizonte / Prodabel, Edificação — 20230502_edificacao, Creative Commons Attribution conforme a página oficial: https://ckan.pbh.gov.br/dataset/edificacao_1/resource/fb07f4e1-6b08-49e4-bd26-ff83c4d7be67 . Reprojeção SIRGAS 2000 / UTM 23S (EPSG:31983) para WGS84; contornos extrudados com altura relativa média MDE menos média MDT. Aparência de paredes e telhados não foi medida. Catálogo geográfico oficial: https://prefeitura.pbh.gov.br/bhgeo/acesso-aos-dados .

GeoContagem, Prefeitura Municipal de Contagem. A camada Edificação fornece contornos e o campo `ALTURA` em um recorte consultado em WGS84. O Portal de Dados Abertos inclui o catálogo vetorial e declara a licença CC BY 4.0. O projeto filtra sobreposições e converte os contornos em volumes com paredes e telhados de aparência estimada. [Portal de Dados Abertos](https://contaspublicas.contagem.mg.gov.br/dadosAbertos) · [Camada Edificação](https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/SIGM_BD_Publico/Parcelamento_Territorial_Publico/FeatureServer/6) · [Licença CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)


Pesquisa de conexões físicas em desenvolvimento: Prefeitura de Belo Horizonte/Prodabel, acervo cartográfico público2015 (MDT, MDS e curvas de nível), obras de arte em logradouro público; Prefeitura de Contagem/GeoContagem, contornos de escadas/rampas/passarelas, viadutos, túneis, pontes e marcos. Acervo:https://prefeitura.pbh.gov.br/bhgeo/acervo-cartografico . Data/references/connections_sources.json registra proveniência/hashes e limites. Fotografias históricas de referência Grab/KartaView, CC BY-SA4.0, revisadas e atribuídas em connection_photo_review.json; não incorporadas como texturas. Alturas de piso, conversão de datum, interpretação de telhado e detalhes estruturais continuam estimados; camada ainda não distribuída/validada.
