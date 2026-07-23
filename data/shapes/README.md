# data/shapes/ — basemap geográfico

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
