"""Baixa as Terras Indígenas (FUNAI 2023, espelho SiBBr) e as Unidades de Conservação
(CNUC/MMA 2025_08) e grava data/shapes/areas_protegidas.gpkg recortado na Amazônia.
Uso: python scripts/areas_protegidas.py"""

import sys
import urllib.request
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SHAPES = RAIZ / 'data' / 'shapes'
CACHE = SHAPES / '_cache' / 'protegidas'
SAIDA = SHAPES / 'areas_protegidas.gpkg'

URL_CNUC = ('https://dados.mma.gov.br/dataset/44b6dc8a-dc82-4a84-8d95-1b0da7c85dac/resource/'
            '6ba9a557-87e8-4882-acb7-b3e0f0ea192d/download/shp_cnuc_2025_08.zip')
URL_TI = ('https://portal-espacial.sibbr.gov.br/geoserver/ALA/wfs?service=WFS&version=1.0.0'
          '&request=GetFeature&typeName=ALA:ti_4326_iso88591_fgeo&outputFormat=SHAPE-ZIP')

# Pesos ordinais de sensibilidade: TI e UC de proteção integral 3, UC de uso sustentável 2,
# fora delas 1 (o máximo vale onde as categorias se sobrepõem).
PESOS = {'TI': 3.0, 'PI': 3.0, 'US': 2.0}


def _baixar(url, nome):
    """Baixa e descompacta um zip no cache, se ainda não estiver lá."""
    destino = CACHE / nome
    if not destino.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        zp = CACHE / f'{nome}.zip'
        if not zp.exists():
            print(f'  baixando {nome}...')
            urllib.request.urlretrieve(url, zp)
        with zipfile.ZipFile(zp) as z:
            z.extractall(destino)
    return destino


def _corrige(s):
    """Texto do CNUC lido como latin-1 de volta para UTF-8."""
    try:
        return s.encode('latin1').decode('utf-8')
    except (UnicodeError, AttributeError):
        return s


def construir():
    """Gera o GeoPackage com colunas classe, peso, nome e categoria (EPSG:4326)."""
    bacia = gpd.read_file(SHAPES / 'bacia_amazonica.shp').to_crs(4326)
    x0, y0, x1, y1 = bacia.total_bounds
    caixa = (x0 - 1, y0 - 1, x1 + 1, y1 + 1)

    ti = gpd.read_file(next(_baixar(URL_TI, 'ti').glob('*.shp')), bbox=caixa).to_crs(4326)
    ti = gpd.GeoDataFrame(dict(classe='TI', nome=ti['terrai_nom'], categoria=ti['fase_ti']),
                          geometry=ti.geometry, crs=4326)

    uc = gpd.read_file(next(_baixar(URL_CNUC, 'cnuc').glob('cnuc_*[0-9].shp')),
                       encoding='latin1', bbox=caixa).to_crs(4326)
    grupo = uc['grupo'].map(_corrige)
    uc = gpd.GeoDataFrame(dict(classe=grupo.map(lambda g: 'PI' if 'Integral' in g else 'US'),
                               nome=uc['nome_uc'].map(_corrige),
                               categoria=uc['categoria'].map(_corrige)),
                          geometry=uc.geometry, crs=4326)

    areas = pd.concat([ti, uc], ignore_index=True)
    areas['peso'] = areas['classe'].map(PESOS)
    areas['geometry'] = areas.geometry.make_valid().simplify(0.001)
    areas = areas[~areas.geometry.is_empty]
    areas.to_file(SAIDA, driver='GPKG')
    print(f'{SAIDA}: {len(areas)} áreas', areas['classe'].value_counts().to_dict())


if __name__ == '__main__':
    sys.exit(construir())
