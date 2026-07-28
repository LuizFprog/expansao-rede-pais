"""
Baixa, filtra e organiza shapefiles para o basemap geográfico dos mapas do PAIS.

Fontes:
  1. IBGE BR_UF_2022 (limites estaduais)
     https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/...
  2. Natural Earth Rivers 10m (hidrografia)
     https://naciscdn.org/naturalearth/10m/physical/ne_10m_rivers_lake_centerlines.zip
  3. Natural Earth Populated Places 10m (cidades)
     https://naciscdn.org/naturalearth/10m/cultural/ne_10m_populated_places.zip
  4. GeoNames Brasil (povoações pequenas)
     https://download.geonames.org/export/dump/BR.zip

Filtros aplicados:
  - Estados   → Amazônia Legal (AC, AM, AP, MA, MT, PA, RO, RR, TO — Lei 12.651/2012)
  - Rios      → bbox amazônica + scalerank <= 9 (descarta riachos)
  - Cidades   → bbox amazônica + Brasil e países vizinhos
  - Povoações → bbox amazônica + feature_class P (populated places)
  - Bacia     → dissolve dos 9 estados da Amazônia Legal em polígono único

Saídas (sobrescreve se existir) em data/shapes/:
  - uf_2022.shp               → limites estaduais da Amazônia Legal
  - hidrografia.shp           → rios principais da bacia
  - cidades.shp               → cidades (Natural Earth) na bbox amazônica
  - geonames_br_amazonia.csv  → povoações pequenas (GeoNames)
  - bacia_amazonica.shp       → contorno da Amazônia Legal (dissolve)
  - README.md                 → registro das fontes e versões

Uso:
  python scripts/download_basemap.py
"""

import os
import ssl
import sys
import shutil
import zipfile
import urllib.request
from pathlib import Path

import geopandas as gpd
from shapely.ops import unary_union

# Contexto SSL usando o pacote de certificados do certifi. Evita o erro
# "CERTIFICATE_VERIFY_FAILED" comum em instalações Python que não têm os
# certificados de CA do sistema (frequente no Windows/macOS), mantendo a
# verificação de certificado ativa (mais seguro que desabilitá-la).
try:
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:  # certifi ausente: usa o armazenamento de CAs do sistema
    _SSL_CONTEXT = ssl.create_default_context()

ROOT = Path(__file__).resolve().parent.parent
SHAPES_DIR = ROOT / "data" / "shapes"
CACHE_DIR = SHAPES_DIR / "_cache"
SHAPES_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Estados da Amazônia Legal (Lei 12.651/2012)
AMAZONIA_LEGAL = {"AC", "AM", "AP", "MA", "MT", "PA", "RO", "RR", "TO"}

# Bounding box da Amazônia brasileira (lon_min, lat_min, lon_max, lat_max)
# Folga lateral para acomodar nós nas bordas e contexto.
AMAZON_BBOX = (-75.0, -12.0, -44.0, 6.0)

# Scalerank do Natural Earth: 0 = maior rio do mundo, ~10 = riachos.
# 6 = só os maiores (Amazonas, Negro, Madeira, Tapajós...).
# 9 = inclui afluentes médios necessários para o cálculo de distância fluvial
# do Sprint 3 (cobre Rio Purus, Juruá, Branco e segmentos do delta do Amazonas).
RIVER_SCALERANK_MAX = 9

SOURCES = {
    "ibge_uf": {
        "url": (
            "https://geoftp.ibge.gov.br/organizacao_do_territorio/"
            "malhas_territoriais/malhas_municipais/municipio_2022/Brasil/BR/"
            "BR_UF_2022.zip"
        ),
        "zip": "BR_UF_2022.zip",
        "shp": "BR_UF_2022.shp",
        "desc": "IBGE — limites de Unidades da Federação (2022)",
    },
    "ne_rivers": {
        "url": (
            "https://naciscdn.org/naturalearth/10m/physical/"
            "ne_10m_rivers_lake_centerlines.zip"
        ),
        "zip": "ne_10m_rivers_lake_centerlines.zip",
        "shp": "ne_10m_rivers_lake_centerlines.shp",
        "desc": "Natural Earth — rios e centerlines de lagos, escala 1:10m",
    },
    "ne_places": {
        "url": (
            "https://naciscdn.org/naturalearth/10m/cultural/"
            "ne_10m_populated_places.zip"
        ),
        "zip": "ne_10m_populated_places.zip",
        "shp": "ne_10m_populated_places.shp",
        "desc": "Natural Earth — cidades populated, 10m (Sprint 3.5)",
    },
    "geonames_br": {
        "url": "https://download.geonames.org/export/dump/BR.zip",
        "zip": "BR_geonames.zip",
        "shp": "BR.txt",
        "desc": "GeoNames Brasil — cobre comunidades pequenas (Sprint 3.6)",
    },
}


def _download(url: str, dest: Path) -> None:
    """Baixa `url` para `dest`. Usa cache (não rebaixa se já existir)."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [cache] {dest.name} já existe ({dest.stat().st_size / 1024:.0f} KB) — pulando download")
        return
    print(f"  baixando {url}")
    print(f"        -> {dest}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120, context=_SSL_CONTEXT) as resp, \
            open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)
    print(f"  ok ({dest.stat().st_size / 1024:.0f} KB)")


def _extract(zip_path: Path, target_dir: Path) -> None:
    """Extrai zip para o diretório-alvo (apenas se ainda não extraído)."""
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(target_dir)


def baixar_e_filtrar_ibge():
    """IBGE UF 2022 — filtra para Amazônia Legal e salva."""
    print("\n[1/3] IBGE — Limites estaduais (BR_UF_2022)")
    cfg = SOURCES["ibge_uf"]
    zip_path = CACHE_DIR / cfg["zip"]
    extract_dir = CACHE_DIR / "ibge_uf"
    extract_dir.mkdir(exist_ok=True)

    _download(cfg["url"], zip_path)
    _extract(zip_path, extract_dir)

    shp = extract_dir / cfg["shp"]
    gdf = gpd.read_file(shp)
    print(f"  carregadas {len(gdf)} UFs do Brasil inteiro")

    # IBGE 2022 usa coluna 'SIGLA_UF' ou 'SIGLA' (varia por versão)
    sigla_col = next((c for c in ("SIGLA_UF", "SIGLA") if c in gdf.columns), None)
    if sigla_col is None:
        sys.exit(f"  erro: coluna de sigla não encontrada. Colunas: {list(gdf.columns)}")

    gdf_amz = gdf[gdf[sigla_col].isin(AMAZONIA_LEGAL)].copy()
    gdf_amz = gdf_amz.to_crs(epsg=4326)  # garante WGS84 (graus)
    print(f"  filtradas {len(gdf_amz)} UFs da Amazônia Legal: "
          f"{sorted(gdf_amz[sigla_col].tolist())}")

    out = SHAPES_DIR / "uf_2022.shp"
    gdf_amz.to_file(out, encoding="utf-8")
    print(f"  -> {out}")
    return gdf_amz


def baixar_e_filtrar_rios():
    """Natural Earth — recorta para bbox amazônica e filtra rios maiores."""
    print("\n[2/3] Natural Earth — Hidrografia (10m scale)")
    cfg = SOURCES["ne_rivers"]
    zip_path = CACHE_DIR / cfg["zip"]
    extract_dir = CACHE_DIR / "ne_rivers"
    extract_dir.mkdir(exist_ok=True)

    _download(cfg["url"], zip_path)
    _extract(zip_path, extract_dir)

    shp = extract_dir / cfg["shp"]
    gdf = gpd.read_file(shp)
    print(f"  carregados {len(gdf)} rios globais")

    # filtra por bbox amazônica
    minx, miny, maxx, maxy = AMAZON_BBOX
    gdf_amz = gdf.cx[minx:maxx, miny:maxy].copy()
    print(f"  na bbox amazônica: {len(gdf_amz)}")

    # filtra por scalerank (rios maiores)
    if "scalerank" in gdf_amz.columns:
        gdf_amz = gdf_amz[gdf_amz["scalerank"] <= RIVER_SCALERANK_MAX]
        print(f"  após filtro scalerank <= {RIVER_SCALERANK_MAX}: {len(gdf_amz)}")

    nomes_principais = sorted({n for n in gdf_amz.get("name", []) if isinstance(n, str)})
    if nomes_principais:
        print(f"  rios nomeados: {', '.join(nomes_principais[:15])}{'…' if len(nomes_principais) > 15 else ''}")

    out = SHAPES_DIR / "hidrografia.shp"
    gdf_amz.to_file(out, encoding="utf-8")
    print(f"  -> {out}")
    return gdf_amz


def baixar_cidades_amazonia():
    """Natural Earth — cidades em ponto. Filtra para bbox amazônica + Brasil."""
    print("\n[3.5/4] Natural Earth — Cidades (populated places, Sprint 3.5)")
    cfg = SOURCES["ne_places"]
    zip_path = CACHE_DIR / cfg["zip"]
    extract_dir = CACHE_DIR / "ne_places"
    extract_dir.mkdir(exist_ok=True)

    _download(cfg["url"], zip_path)
    _extract(zip_path, extract_dir)

    shp = extract_dir / cfg["shp"]
    gdf = gpd.read_file(shp)
    print(f"  carregadas {len(gdf)} cidades globais")

    # filtra por bbox amazônica
    minx, miny, maxx, maxy = AMAZON_BBOX
    gdf_amz = gdf.cx[minx:maxx, miny:maxy].copy()
    # restringir ao Brasil + países vizinhos relevantes (Peru, Colômbia, Bolívia,
    # Guiana, Venezuela, Suriname, Guiana Francesa)
    paises_vizinhos = {'Brazil', 'Peru', 'Colombia', 'Bolivia', 'Venezuela',
                       'Guyana', 'Suriname', 'France'}
    if 'ADM0NAME' in gdf_amz.columns:
        gdf_amz = gdf_amz[gdf_amz['ADM0NAME'].isin(paises_vizinhos)]
    print(f"  na bbox amazônica + países vizinhos: {len(gdf_amz)}")

    out = SHAPES_DIR / "cidades.shp"
    # Natural Earth tem nomes de coluna longos que conflitam com limite de
    # 10 caracteres do shapefile clássico — escolhe colunas-chave
    cols_uteis = ['NAME', 'NAMEASCII', 'ADM0NAME', 'ADM1NAME',
                  'POP_MAX', 'POP_MIN', 'LATITUDE', 'LONGITUDE',
                  'FEATURECLA', 'geometry']
    cols_uteis = [c for c in cols_uteis if c in gdf_amz.columns]
    gdf_amz[cols_uteis].to_file(out, encoding='utf-8')
    print(f"  -> {out}")
    return gdf_amz


def baixar_geonames_brasil():
    """GeoNames Brasil — cobre comunidades pequenas e povoados.

    GeoNames é um banco geográfico aberto que inclui povoações (P.PPL*) com
    granularidade muito maior que Natural Earth — captura vilas e
    comunidades ribeirinhas que NE filtra por ter pop < 10k.

    Saída: data/shapes/geonames_br_amazonia.csv com colunas:
      name, lat, lon, feature_code, population, admin1 (UF)
    """
    print("\n[3.6/4] GeoNames Brasil — Comunidades pequenas (Sprint 3.6)")
    cfg = SOURCES["geonames_br"]
    zip_path = CACHE_DIR / cfg["zip"]
    extract_dir = CACHE_DIR / "geonames_br"
    extract_dir.mkdir(exist_ok=True)

    _download(cfg["url"], zip_path)
    _extract(zip_path, extract_dir)

    txt = extract_dir / "BR.txt"
    if not txt.exists():
        print(f"  ⚠ {txt} não encontrado")
        return

    # GeoNames TSV columns
    # geonameid, name, asciiname, alternatenames, latitude, longitude,
    # feature_class, feature_code, country_code, cc2, admin1_code,
    # admin2_code, admin3_code, admin4_code, population, elevation, dem,
    # timezone, modification_date
    import pandas as pd
    cols = ['geonameid', 'name', 'asciiname', 'alternatenames',
            'latitude', 'longitude', 'feature_class', 'feature_code',
            'country_code', 'cc2', 'admin1', 'admin2', 'admin3', 'admin4',
            'population', 'elevation', 'dem', 'timezone', 'modification_date']
    df = pd.read_csv(txt, sep='\t', names=cols, dtype=str, low_memory=False)
    print(f"  total de registros BR: {len(df)}")

    # filtrar populated places (P.PPL*)
    df = df[df['feature_class'] == 'P'].copy()
    print(f"  populated places: {len(df)}")

    # converter lat/lon e pop
    df['lat'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['lon'] = pd.to_numeric(df['longitude'], errors='coerce')
    df['pop'] = pd.to_numeric(df['population'], errors='coerce').fillna(0).astype(int)

    # filtrar bbox amazônica (admin1 GeoNames usa códigos numéricos, não siglas;
    # bbox é suficiente para cobrir Amazônia Legal)
    minx, miny, maxx, maxy = AMAZON_BBOX
    df = df[(df['lon'] >= minx) & (df['lon'] <= maxx)
            & (df['lat'] >= miny) & (df['lat'] <= maxy)].copy()
    print(f"  na bbox amazônica: {len(df)}")

    # remover entradas claramente espúrias: feature_codes irrelevantes
    # PPL=povoado, PPLA=capital, PPLA2/3/4=subdivisões, PPLF=vila/fazenda
    relevantes = {'PPL', 'PPLA', 'PPLA2', 'PPLA3', 'PPLA4', 'PPLF', 'PPLL'}
    df = df[df['feature_code'].isin(relevantes)].copy()
    print(f"  após filtro de feature_code: {len(df)}")

    out_csv = SHAPES_DIR / "geonames_br_amazonia.csv"
    df[['name', 'lat', 'lon', 'feature_code', 'pop', 'admin1']].to_csv(
        out_csv, index=False, encoding='utf-8',
    )
    print(f"  -> {out_csv}  ({len(df)} povoações)")


def gerar_bacia_dissolve(gdf_uf: gpd.GeoDataFrame):
    """Gera contorno da Amazônia Legal via dissolve dos polígonos estaduais."""
    print("\n[3/3] Bacia — dissolve dos estados da Amazônia Legal")
    geom = unary_union(gdf_uf.geometry.values)
    gdf_bacia = gpd.GeoDataFrame({"nome": ["Amazonia_Legal"]},
                                  geometry=[geom], crs=gdf_uf.crs)
    out = SHAPES_DIR / "bacia_amazonica.shp"
    gdf_bacia.to_file(out, encoding="utf-8")
    print(f"  -> {out}  (área aprox. {geom.area:.2f} graus²)")


def escrever_readme():
    readme = SHAPES_DIR / "README.md"
    txt = """# data/shapes/ — basemap geográfico

Arquivos gerados por `scripts/download_basemap.py` e versionados no repositório
para permitir a reprodução do experimento sem depender de downloads externos.
**Não editar manualmente** — são sobrescritos ao regenerar.

## Conteúdo

| Arquivo | Conteúdo | Fonte |
|---|---|---|
| `uf_2022.shp` | Limites dos 9 estados da Amazônia Legal | IBGE — Malhas Territoriais 2022 |
| `hidrografia.shp` | Rios principais da bacia amazônica (scalerank ≤ 9) | Natural Earth 10m |
| `cidades.shp` | Cidades na bbox amazônica (Brasil e países vizinhos) | Natural Earth 10m |
| `geonames_br_amazonia.csv` | Povoações pequenas (P.PPL*) na bbox amazônica | GeoNames Brasil |
| `bacia_amazonica.shp` | Contorno da Amazônia Legal (dissolve dos estados) | derivado de `uf_2022.shp` |

## Como regenerar

Os arquivos já vêm versionados; rode o comando abaixo apenas para atualizá-los
a partir das fontes originais.

```bash
python scripts/download_basemap.py
```

O cache de zips fica em `_cache/` (fora do versionamento) e pode ser apagado sem
efeitos colaterais (o script rebaixará).

## Definições

**Amazônia Legal** (Lei 12.651/2012, art. 3º, II): AC, AM, AP, MA, MT, PA, RO, RR, TO.

**Bounding box** de recorte: `(-75°, -12°, -44°, 6°)` em WGS84.

**Scalerank** do Natural Earth: 0 = maior rio do mundo, ~10 = riachos.
Mantemos `<= 9`, o que inclui Amazonas, Negro, Madeira, Purus, Juruá, Branco,
Tapajós, Xingu, Tocantins e afluentes médios necessários ao cálculo de
distância fluvial.
"""
    readme.write_text(txt, encoding="utf-8")
    print(f"\n[README] -> {readme}")


def main():
    print("=" * 64)
    print(" Download e organização de shapefiles do basemap")
    print("=" * 64)
    print(f"  destino: {SHAPES_DIR}")

    gdf_uf = baixar_e_filtrar_ibge()
    baixar_e_filtrar_rios()
    baixar_cidades_amazonia()
    baixar_geonames_brasil()
    gerar_bacia_dissolve(gdf_uf)
    escrever_readme()

    print("\n" + "=" * 64)
    print(" Pronto. Re-rode `python main.py` para ver o basemap nos mapas.")
    print("=" * 64)


if __name__ == "__main__":
    main()
