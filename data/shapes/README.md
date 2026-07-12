# data/shapes/ — basemap geográfico

Arquivos gerados por `scripts/download_basemap.py`. **Não editar manualmente.**

## Conteúdo

| Arquivo | Conteúdo | Fonte |
|---|---|---|
| `uf_2022.shp` | Limites dos 9 estados da Amazônia Legal | IBGE — Malhas Territoriais 2022 |
| `hidrografia.shp` | Rios principais da bacia amazônica (scalerank ≤ 6) | Natural Earth 10m |
| `bacia_amazonica.shp` | Contorno da Amazônia Legal (dissolve dos estados) | derivado de `uf_2022.shp` |

## Como regenerar

```bash
python scripts/download_basemap.py
```

O cache de zips fica em `_cache/` e pode ser apagado sem efeitos colaterais (o
script rebaixará).

## Definições

**Amazônia Legal** (Lei 12.651/2012, art. 3º, II): AC, AM, AP, MA, MT, PA, RO, RR, TO.

**Bounding box** de recorte para rios: `(-75°, -12°, -44°, 6°)` em WGS84.

**Scalerank** do Natural Earth: 0 = maior rio do mundo, ~10 = riachos.
Mantemos `<= 6`, o que inclui Amazonas, Negro, Madeira, Purus, Juruá, Branco,
Tapajós, Xingu, Tocantins e principais afluentes.
