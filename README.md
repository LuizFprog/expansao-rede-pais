# Expansão da Rede de Backhaul Subfluvial na Amazônia (PAIS)

Ferramenta de apoio ao planejamento da expansão da rede de fibra óptica
subfluvial do **Programa Amazônia Integrada e Sustentável (PAIS)**. A partir
de bases geoespaciais públicas, o modelo estima distâncias fluviais reais,
identifica comunidades ribeirinhas ainda não atendidas, prioriza-as por
viabilidade e as organiza em uma topologia *hub-and-spoke* definida por um
modelo gravitacional.

Trabalho de Conclusão de Curso — Universidade Federal Rural de Pernambuco
(UFRPE). Autor: Luiz Filipe Albuquerque Gomes. Orientador: Prof. Dr. Danilo
Ricardo Barbosa de Araújo.

## Como funciona

O pipeline (`main.py`) executa, em sequência:

1. **Dados** — carrega a topologia do PAIS (64 localidades, 67 trechos) e as
   bases geográficas (Natural Earth, GeoNames, IBGE).
2. **Grafo dos rios** — modela a hidrografia amazônica como um grafo ponderado
   (~19 mil vértices) e calcula distâncias fluviais reais com o algoritmo de
   Dijkstra.
3. **Comunidades candidatas** — identifica localidades fora do PAIS,
   classifica-as por viabilidade (distância ao rio) e as pontua.
4. **Priorização** — treina um classificador *Random Forest* que ordena as
   candidatas por prioridade.
5. **Topologia** — organiza as candidatas em uma topologia *hub-and-spoke*: a
   atração gravitacional (população × população / distância²) elege os
   concentradores (*hubs*), aos quais as demais comunidades se ligam, e cada
   hub conecta-se à rede PAIS existente pelo leito do rio.

## Instalação

Requer Python 3.10+.

```bash
pip install -r requirements.txt
```

As bases geográficas (shapefiles) já vêm versionadas no repositório, então não é
preciso baixar nada para rodar. O comando abaixo é **opcional**, apenas para
atualizar as bases a partir das fontes originais (IBGE, Natural Earth, GeoNames):

```bash
python scripts/download_basemap.py   # opcional — atualiza os shapefiles de base
```

## Execução

No Windows PowerShell, os ambientes UTF-8 são necessários para a saída
acentuada:

```bash
$env:PYTHONIOENCODING="utf-8"; $env:PYTHONUTF8="1"; python main.py
```

Todos os resultados são gravados em `outputs/`.

## Estrutura

```
config.py                # parâmetros do pipeline
data/                    # nós, arestas e bases geográficas
graph/builder.py         # construção do grafo do PAIS
analysis/
  communities.py         # sub-regiões (Louvain, descritivo)
  expansion.py           # identificação e viabilidade das candidatas
  ai_classifier.py       # classificador Random Forest
  hub_spoke.py           # árvore de conexões gravitacional
visualization/
  maps.py                # mapas geográficos
  ia_charts.py           # gráficos do classificador
scripts/
  build_dashboard.py     # dashboard interativo (Folium)
  download_basemap.py    # download das bases geográficas
main.py                  # orquestra o pipeline
```

## Saídas principais (`outputs/`)

- Mapas: rede atual por infovia, comunidades candidatas, rede de conexões.
- Gráficos do classificador: importância das variáveis, matriz de confusão,
  validação cruzada.
- `pais_propostas_expansao.csv` — candidatas com viabilidade, prioridade e
  papel na topologia.
- Dashboard interativo em `docs/pais_dashboard.html`
  (gerar com `python scripts/build_dashboard.py`).
