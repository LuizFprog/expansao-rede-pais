"""
Gera o SHORT PAPER no formato IEEE (2 colunas, US Letter), conforme o
template do evento (Encom). Saídas: short_paper.pdf e short_paper.docx.

- Título em largura total; corpo em duas colunas.
- Seções em algarismos romanos (I, II, ...).
- Citações numéricas [n]; referências IEEE por ordem de aparição.
- Segunda metade dos resultados e conclusão já preenchidas (rascunho).
"""

import re
from pathlib import Path

ROOT     = Path(__file__).resolve().parent.parent
OUT_PDF  = ROOT / "short_paper.pdf"
OUT_DOCX = ROOT / "short_paper.docx"
OUTPUTS  = ROOT / "outputs"

TITULO = ("Um Framework de Apoio à Expansão da Rede de Backhaul Subfluvial "
          "na Amazônia Baseado em Dados Geoespaciais e Modelos Gravitacionais")
AUTOR  = "Luiz Filipe Albuquerque Gomes"
ORIENT = "Orientador: Prof. Dr. Danilo Ricardo Barbosa de Araújo"
INST   = "Universidade Federal Rural de Pernambuco (UFRPE)"

RESUMO = (
    "A região amazônica carece de infraestrutura de rede adequada, sobretudo "
    "por suas características geográficas. Programas como o Programa Amazônia "
    "Integrada e Sustentável (PAIS) buscam construir uma infraestrutura de "
    "backhaul subfluvial pelos rios da região, mas ainda não há métodos "
    "sistemáticos para avaliar como esse planejamento pode ser expandido. "
    "Este trabalho propõe um framework de apoio a essa expansão. A rede "
    "hidrográfica é modelada como um grafo, sobre o qual se estimam "
    "distâncias fluviais reais entre localidades; a partir de bases públicas "
    "de rios, cidades e populações, identificam-se automaticamente "
    "comunidades ribeirinhas ainda não atendidas, que são pontuadas por "
    "viabilidade e organizadas em uma topologia hub-and-spoke definida por um "
    "modelo gravitacional. Um classificador auxilia na priorização das "
    "candidatas. Foram identificadas 75 comunidades e todas foram conectadas "
    "à rede existente, resultando em um instrumento de apoio ao planejamento "
    "de novas etapas do programa."
)
PALAVRAS = ("Backhaul subfluvial, Amazônia, análise geoespacial, modelo "
            "gravitacional, planejamento de redes.")
ABSTRACT = (
    "The Amazon region lacks adequate network infrastructure, mainly due to "
    "its geographical characteristics. Programs such as the Programa Amazônia "
    "Integrada e Sustentável (PAIS) aim to build a subfluvial backhaul "
    "infrastructure along the region's rivers, but there are still no "
    "systematic methods to assess how this planning can be expanded. This "
    "work proposes a framework to support such expansion. The hydrographic "
    "network is modeled as a graph, over which real fluvial distances between "
    "localities are estimated; from public datasets of rivers, cities and "
    "populations, riverine communities not yet served are automatically "
    "identified, scored by feasibility and organized into a hub-and-spoke "
    "topology defined by a gravity model. A classifier assists in "
    "prioritizing the candidates. A total of 75 communities were identified "
    "and all were connected to the existing network, resulting in a planning "
    "support tool for new stages of the program."
)
KEYWORDS = ("Subfluvial backhaul, Amazon, geospatial analysis, gravity "
            "model, network planning.")

# (kind, payload). kinds: h1, body, fig, gap
CONTENT = [
    ('h1', "I. INTRODUÇÃO"),
    ('body',
     "A conectividade digital tornou-se um vetor de inclusão social e de "
     "desenvolvimento econômico, mas na região amazônica ela ainda esbarra em "
     "barreiras que aprofundam a exclusão digital de suas populações. A densa "
     "floresta, as grandes distâncias e a dispersão das comunidades ao longo "
     "dos rios encarecem a instalação de redes terrestres convencionais, com "
     "frequência inviáveis; as soluções por satélite, por sua vez, esbarram "
     "em capacidade limitada, latência alta e custo elevado por usuário, o "
     "que restringe seu uso como backhaul de larga escala [1]. Diante disso, "
     "o Programa Amazônia Integrada e Sustentável (PAIS) propõe levar fibra "
     "óptica à região aproveitando o leito dos rios, estratégia conhecida "
     "como backhaul subfluvial, na qual o cabo de transporte é instalado "
     "submerso ao longo do fundo dos rios [2]. Em seu planejamento atual, o "
     "programa prevê cerca de 10,9 mil quilômetros de cabos conectando 64 "
     "localidades, ainda em grande parte em fase de implantação [3]."),
    ('body',
     "Apesar do avanço, o planejamento atual do PAIS contempla um conjunto "
     "limitado de localidades e não dispõe de métodos sistemáticos para "
     "avaliar como a rede pode ser estendida às comunidades ribeirinhas que "
     "hoje ficam de fora. A decisão de onde e como expandir permanece, em boa "
     "parte, manual. Técnicas de análise geoespacial, de planejamento "
     "automatizado e de priorização de localidades, já consolidadas em outros "
     "domínios de infraestrutura, ainda são pouco exploradas no contexto do "
     "backhaul subfluvial amazônico. É essa lacuna que este trabalho busca "
     "preencher."),
    ('body',
     "Este trabalho propõe um framework de apoio à expansão do PAIS que, a "
     "partir de bases públicas de rios, cidades e populações, identifica "
     "comunidades viáveis fora da cobertura atual e organiza sua conexão à "
     "rede existente. As principais contribuições são: (i) a construção de um "
     "grafo da rede hidrográfica amazônica; (ii) a estimativa de distâncias "
     "fluviais reais entre localidades, e não em linha reta; (iii) a "
     "identificação automática das comunidades candidatas à expansão; (iv) o "
     "uso de um modelo gravitacional para organizar as conexões em uma "
     "topologia hub-and-spoke; e (v) uma ferramenta de visualização "
     "cartográfica dos resultados. Toda a implementação é aberta e "
     "reprodutível, com o código disponível em "
     "github.com/LuizFprog/expansao-rede-pais."),

    ('h1', "II. FUNDAMENTAÇÃO E TRABALHOS RELACIONADOS"),
    ('body',
     "O backhaul é a parte da rede que transporta o tráfego agregado das "
     "localidades até o núcleo, sendo o elo mais crítico em áreas remotas "
     "[4]. O cálculo de distâncias ao longo dos rios apoia-se na teoria de "
     "grafos e no algoritmo de Dijkstra, que encontra o caminho de menor "
     "custo entre dois pontos em uma rede ponderada [5]. A priorização das "
     "comunidades emprega o Random Forest [6], um conjunto de árvores de "
     "decisão cuja resposta é definida por votação, implementado com a "
     "biblioteca scikit-learn [7]. A organização das conexões recorre ao "
     "modelo gravitacional [8], que estima a atração entre localidades a "
     "partir de suas populações e distâncias, e à topologia hub-and-spoke, em "
     "que nós centrais concentram a conexão de nós periféricos."),
    ('body',
     "Diversos estudos abordam a conectividade de regiões remotas. Souza et "
     "al. [9] propõem um modelo tecno-econômico para redes de banda larga em "
     "áreas rurais, com estudo de caso na Amazônia; Santos [10] investiga "
     "redes de Internet das Coisas nos rios da região; e Cavalcante et al. "
     "[4] discutem modelos de negócio para o 5G rural. Alternativas de acesso "
     "incluem satélites de órbita baixa [11] e enlaces por boia em áreas "
     "costeiras [12]. No campo da inteligência artificial aplicada a "
     "cabeamento, Kurrapati [13] otimiza rotas de cabos por aprendizado de "
     "máquina. Nenhum desses trabalhos, porém, trata da expansão do backhaul "
     "subfluvial do PAIS combinando distâncias fluviais reais, priorização "
     "por aprendizado de máquina e organização hub-and-spoke, lacuna que este "
     "trabalho busca preencher."),
    ('tab', ("tabela_trabalhos_relacionados.png",
             "Tabela I. Comparação com trabalhos relacionados. Este trabalho é "
             "o único que modela a rede fluvial e planeja a expansão.")),

    ('h1', "III. METODOLOGIA"),
    ('body',
     "O framework organiza-se em etapas encadeadas, resumidas na Fig. 1: "
     "integração das bases de dados, construção do grafo fluvial, "
     "identificação das comunidades candidatas, pontuação e priorização, e "
     "organização em uma topologia hub-and-spoke. Cada etapa é detalhada a "
     "seguir e foi implementada em scripts abertos, o que torna o processo "
     "auditável e reprodutível."),
    ('fig', ("fig_metodologia.png",
             "Fig. 1. Etapas do framework de apoio à expansão.")),
    ('body',
     "O framework integra quatro bases de dados públicas: a topologia do PAIS, "
     "obtida do Plano Estratégico de Redes de Transporte de Telecomunicações "
     "(PERT), do Ministério das Comunicações [3]; a hidrografia e as cidades "
     "do Natural Earth; as povoações do GeoNames nos nove estados da Amazônia "
     "Legal; e os limites estaduais do IBGE. As camadas geográficas são "
     "baixadas e recortadas para a Amazônia Legal por um script automatizado, "
     "que uniformiza as projeções e produz as bases de trabalho. As cidades do "
     "Natural Earth e as povoações do GeoNames são então unificadas em um "
     "único conjunto de localidades, removendo-se as duplicatas que aparecem "
     "nas duas fontes a menos de 10 km uma da outra."),
    ('body',
     "A rede de rios é representada como um grafo ponderado, com cerca de 19 "
     "mil pontos, no qual os vértices são as coordenadas da hidrografia e o "
     "peso de cada aresta é a distância real entre pontos vizinhos do rio. "
     "Como as bases não compartilham vértices nas confluências, um passo de "
     "pós-processamento conecta os componentes próximos, a até 15 km, por "
     "busca de vizinhos mais próximos, tornando o grafo navegável de uma "
     "sub-bacia à outra. Cada localidade é ancorada ao ponto de rio mais "
     "próximo e o algoritmo de Dijkstra fornece a distância fluvial real entre "
     "quaisquer duas localidades, em vez da distância em linha reta."),
    ('body',
     "Para identificar as comunidades candidatas, o conjunto unificado de "
     "localidades é filtrado: mantêm-se as cidades do Natural Earth com pelo "
     "menos 25 mil habitantes e as povoações do GeoNames com pelo menos 5 mil, "
     "excluindo-se as já atendidas pelo PAIS ou a menos de 30 km dele. "
     "Descartam-se ainda as propostas com distância fluvial superior a 600 km "
     "ou que dupliquem mais de 30% de um trecho de cabo existente. Esses "
     "limiares refletem o papel de cada filtro: o piso de 5 mil habitantes "
     "inclui os povoados ribeirinhos relevantes e mantém população positiva, "
     "necessária ao modelo gravitacional; a distância de 30 km separa as "
     "comunidades já no raio de atendimento; o teto de 600 km corresponde ao "
     "alcance realista de um lançamento de cabo; e o limite de 30% de "
     "sobreposição evita propor a duplicação de um trecho existente. Cada "
     "comunidade remanescente é classificada por viabilidade segundo a "
     "distância ao rio (viável, intermediária, difícil ou inviável) e recebe "
     "uma pontuação de expansão que combina população, proximidade do rio e "
     "distância fluvial."),
    ('body',
     "A priorização emprega um classificador Random Forest que prevê o nível "
     "de prioridade de cada candidata, definido pelos quartis da pontuação de "
     "expansão, a partir de oito variáveis da própria comunidade e da cidade "
     "de origem, avaliado por validação cruzada. Por fim, as comunidades são "
     "organizadas em uma topologia hub-and-spoke definida pelo modelo "
     "gravitacional. Cada comunidade liga-se ao hub de maior atração, dada "
     "pelo produto das populações dividido pelo quadrado da distância; quando "
     "nenhum hub está dentro do alcance adotado, de 150 km, que equilibra a "
     "concentração em hubs e o comprimento das ligações, a própria comunidade "
     "torna-se um hub e conecta-se à malha PAIS pela sua cidade de origem, "
     "seguindo o leito do rio. Processadas da mais populosa para a menos populosa, as "
     "comunidades de maior massa estabelecem-se como hubs e as menores "
     "gravitam para elas, refletindo a importância regional. Todos os "
     "resultados são exibidos em mapas georreferenciados, gerados "
     "automaticamente, que traçam os cabos sobre o curso real dos rios."),

    ('h1', "IV. RESULTADOS E DISCUSSÃO"),
    ('body',
     "O grafo da rede hidrográfica reúne cerca de 19 mil pontos. Como as bases "
     "públicas não unem os rios nas confluências, o grafo bruto surge "
     "fragmentado em dezenas de sub-bacias; a reconexão dos trechos próximos o "
     "consolida em um componente navegável com mais de 13 mil pontos, sobre o "
     "qual são calculadas as distâncias fluviais. Sobre esse grafo, os trechos "
     "do PAIS, traçados pelo curso real dos rios, acompanham os grandes eixos "
     "da bacia, como o Amazonas, o Solimões, o Madeira, o Negro e o Tocantins, "
     "o que confirma a coerência geográfica do traçado planejado e serve de "
     "ponto de partida para a expansão."),
    ('body',
     "A integração reuniu 83 cidades do Natural Earth e 503 povoações do "
     "GeoNames; após a unificação e a remoção das localidades já atendidas ou "
     "muito próximas do PAIS, restaram 502, das quais os filtros de distância "
     "fluvial e de sobreposição selecionaram 75 comunidades candidatas à "
     "expansão, todas fora da cobertura atual do PAIS (Fig. 2). A maior parte, "
     "64 das 75, provém do GeoNames, o que evidencia o foco em pequenas "
     "povoações ribeirinhas. Dezenove são viáveis, a menos de 5 km de um rio "
     "navegável; entre as de maior prioridade estão Marabá, Itaituba e "
     "Tucuruí, no Pará, "
     "e Guajará-Mirim, em Rondônia. Três candidatas situam-se fora do Brasil, "
     "na tríplice fronteira amazônica, como Iquitos, no Peru, e Riberalta, na "
     "Bolívia."),
    ('fig', ("fig_comunidades.png",
             "Fig. 2. Comunidades candidatas à expansão. Preenchimento indica "
             "a infovia atendente; borda indica a viabilidade.")),
    ('body',
     "O classificador atingiu 60% de acurácia e 0,59 de F1 macro em validação "
     "cruzada, cerca de 2,4 vezes o acaso para quatro classes. O modelo "
     "distingue com clareza os extremos, acertando as comunidades de baixa "
     "prioridade (F1 de 0,86) e de alta prioridade (F1 de 0,67), e confunde "
     "os dois níveis intermediários, cuja fronteira é menos nítida. A "
     "distância ao rio é a variável mais influente, com cerca de 40% da "
     "importância."),
    ('body',
     "A topologia hub-and-spoke (Fig. 3) conecta as 75 comunidades à rede "
     "existente. Quatorze emergem como hubs e concentram 56 outras como "
     "spokes; as cinco restantes, sem nenhum hub dentro do alcance de 150 km, "
     "ligam-se à malha por conta própria. Cada hub alcança a rede PAIS pelo "
     "leito do rio, a partir da localidade do programa mais próxima. Assim, "
     "apenas 19 comunidades precisam de um enlace fluvial próprio até a rede, "
     "contra as 75 que o fariam sem agregação, o que concentra os lançamentos "
     "subfluviais, mais custosos, em poucos pontos: os spokes exigem apenas "
     "ligações curtas até o hub, cerca de 4.600 km no total, enquanto os "
     "enlaces fluviais dos hubs somam cerca de 6.700 km. Como a atração cresce "
     "com a população, as comunidades maiores assumem o papel de "
     "concentradores: Araguatins reúne dez spokes, Tucuruí oito, e Ariquemes e "
     "Ji-Paraná seis cada, formando aglomerados regionais coerentes no sudeste "
     "do Pará, em Rondônia e no Amapá."),
    ('fig', ("fig_arvore_conexoes.png",
             "Fig. 3. Topologia hub-and-spoke proposta. Cada comunidade liga-se "
             "ao hub de maior atração gravitacional; só os hubs se ligam ao "
             "rio.")),
    ('body',
     "A topologia proposta mostra que a expansão pode ser feita de forma "
     "concentrada: agregar as comunidades em torno de poucos hubs reduz de 75 "
     "para 19 os enlaces fluviais próprios necessários até a rede, o que tende "
     "a diminuir o custo e o número de intervenções na calha dos rios. A "
     "predominância de pequenas povoações do GeoNames entre as candidatas "
     "reforça que a lacuna de conectividade se concentra em comunidades "
     "ribeirinhas de menor porte, com frequência ausentes do planejamento "
     "oficial. Todos esses resultados, do grafo dos rios às propostas de "
     "conexão, são exportados como mapas georreferenciados que traçam os cabos "
     "sobre o leito real dos rios, o que constitui uma ferramenta reutilizável "
     "para inspecionar e comunicar as propostas ao gestor público."),
    ('body',
     "A robustez da priorização foi avaliada variando os pesos do Score de "
     "Expansão e comparando o ranking resultante ao ranking original pela "
     "correlação de Spearman (Fig. 4). Sob variações moderadas dos pesos, a "
     "concordância permanece alta, entre 0,84 e 0,95, e de 14 a 17 das 19 "
     "comunidades viáveis mantêm-se entre as prioritárias. O ranking só se "
     "altera de forma expressiva quando um único fator é usado isoladamente, "
     "sobretudo a distância fluvial, cujo peso é o menor. Isso indica que a "
     "priorização reflete a combinação dos fatores e não é um artefato dos "
     "valores específicos adotados."),
    ('fig', ("fig_sensibilidade.png",
             "Fig. 4. Sensibilidade da priorização aos pesos do Score. "
             "Variações moderadas preservam o ranking; pesos concentrados em "
             "um único fator o alteram.")),
    ('body',
     "O modelo está sujeito a limitações que delimitam o alcance das "
     "conclusões. O universo de candidatas depende dos filtros adotados, "
     "sobretudo do piso de cinco mil habitantes, que exclui as menores "
     "povoações e pode subestimar a demanda. Os parâmetros, como o alcance "
     "máximo entre spoke e hub e os pesos da pontuação de expansão, foram "
     "definidos por julgamento e não calibrados empiricamente, e valores "
     "diferentes alteram o número de hubs e a ordem de prioridade. As "
     "distâncias fluviais derivam de uma base hidrográfica de escala "
     "continental, que representa apenas os maiores rios e introduz imprecisão "
     "nas comunidades distantes desses cursos. Por fim, os dados de população "
     "das bases abertas nem sempre estão atualizados, o que afeta tanto a "
     "atração gravitacional quanto a pontuação de expansão."),

    ('h1', "V. CONCLUSÃO"),
    ('body',
     "Este trabalho verificou que o planejamento atual do PAIS deixa fora um "
     "conjunto expressivo de comunidades ribeirinhas e apresentou um método "
     "para orientar sua incorporação. A partir de bases públicas, foram "
     "identificadas 75 comunidades viáveis fora da cobertura, priorizadas por "
     "um classificador e organizadas em uma topologia hub-and-spoke definida "
     "por um modelo gravitacional, que concentra a expansão em 14 hubs "
     "regionais e reduz de 75 para 19 os pontos de acesso ao rio. O resultado "
     "é um instrumento reprodutível de apoio ao planejamento, capaz de indicar "
     "onde e como estender a rede utilizando menos infraestrutura."),
    ('body',
     "Uma análise de sensibilidade confirmou que a priorização é robusta à "
     "escolha dos pesos da pontuação de expansão, o que reforça a confiança "
     "nas comunidades apontadas como prioritárias. Como trabalhos futuros, "
     "pretende-se ampliar a base de comunidades além do piso populacional "
     "adotado, incorporar variáveis de custo e de relevo às ligações "
     "propostas, calibrar empiricamente os parâmetros do modelo e validar as "
     "rotas sugeridas junto aos órgãos responsáveis pelo programa."),
]

# Referências IEEE, na ORDEM DE APARIÇÃO no texto ([1]..[13]).
REFS = [
    "Í. N. Soares e G. D. de Azevedo, \"Caminhos para a conectividade digital "
    "da Amazônia brasileira,\" FGVces, São Paulo, 2023.",
    "GIRED, \"Documento Técnico de Cabo Óptico Subaquático (COS): "
    "DT-NC-INFOVIA-01-COS,\" Programa Norte Conectado/PAIS, Brasília, 2021.",
    "Ministério das Comunicações, \"Plano Estratégico de Redes de Transporte "
    "de Telecomunicações (PERT),\" Brasília, 2024.",
    "A. M. Cavalcante, M. V. Marquezini, L. Mendes e C. S. Moreno, \"5G for "
    "Remote Areas: Challenges, Opportunities and Business Modeling for "
    "Brazil,\" IEEE Access, vol. 9, pp. 8823–8842, 2021.",
    "T. H. Cormen, C. E. Leiserson, R. L. Rivest e C. Stein, Introduction to "
    "Algorithms, 3ª ed. Cambridge: MIT Press, 2009.",
    "L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, "
    "pp. 5–32, 2001.",
    "F. Pedregosa et al., \"Scikit-learn: Machine Learning in Python,\" "
    "Journal of Machine Learning Research, vol. 12, pp. 2825–2830, 2011.",
    "J. Tinbergen, Shaping the World Economy: Suggestions for an "
    "International Economic Policy. New York: Twentieth Century Fund, 1962.",
    "M. A. de Souza et al., \"A Techno-Economic Framework for Installing "
    "Broadband Networks in Rural and Remote Areas,\" IEEE Access, vol. 9, "
    "pp. 58421–58447, 2021.",
    "L. C. da R. Santos, \"Estudo e Análise do Uso de IoT para Criar uma Rede "
    "de Comunicação nos Rios da Amazônia,\" Dissertação de Mestrado, "
    "ICMC/USP, São Carlos, 2023.",
    "T. Ahmmed, A. Alidadi, Z. Zhang, A. U. Chaudhry e H. Yanikomeroglu, "
    "\"The Digital Divide in Canada and the Role of LEO Satellites in "
    "Bridging the Gap,\" IEEE Communications Magazine, vol. 60, no. 6, "
    "pp. 24–30, 2022.",
    "M. F. D. De Guzman et al., \"Alternative Backhaul Link for Community "
    "Cellular Network in Rural Coastal Areas,\" in IEEE Global Humanitarian "
    "Technology Conference (GHTC), 2019.",
    "V. K. Kurrapati, \"Method and System for Determining an Optimized Cable "
    "Routing Plan Using AI and Machine Learning,\" International Journal of "
    "Science and Research (IJSR), 2025.",
]


# ===========================================================================
# PDF — 2 colunas IEEE (título em largura total)
# ===========================================================================

def render_pdf(path):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
    from reportlab.lib.colors import black
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame,
                                    Paragraph, Spacer, Image, FrameBreak,
                                    NextPageTemplate)

    W, H = letter
    M = 0.68 * inch
    GUT = 0.25 * inch
    COL = (W - 2*M - GUT) / 2
    TOPO = 1.55 * inch   # faixa do título/autores/resumo

    S = {
        'titulo': ParagraphStyle('t', fontName='Times-Bold', fontSize=15,
            leading=18, alignment=TA_CENTER, spaceAfter=7),
        'aut': ParagraphStyle('a', fontName='Times-Roman', fontSize=11,
            leading=13, alignment=TA_CENTER, spaceAfter=1),
        'inst': ParagraphStyle('i', fontName='Times-Italic', fontSize=10,
            leading=12, alignment=TA_CENTER, spaceAfter=0),
        'res': ParagraphStyle('r', fontName='Times-Roman', fontSize=9,
            leading=10.5, alignment=TA_JUSTIFY, spaceAfter=4,
            leftIndent=10, rightIndent=10),
        'h1': ParagraphStyle('h', fontName='Times-Bold', fontSize=10,
            leading=12, alignment=TA_CENTER, spaceBefore=7, spaceAfter=3,
            textColor=black),
        'body': ParagraphStyle('b', fontName='Times-Roman', fontSize=9.5,
            leading=11.5, alignment=TA_JUSTIFY, firstLineIndent=12,
            spaceAfter=1),
        'gap': ParagraphStyle('g', fontName='Times-Italic', fontSize=9,
            leading=11, alignment=TA_JUSTIFY, textColor=black, spaceAfter=3),
        'cap': ParagraphStyle('c', fontName='Times-Roman', fontSize=8.5,
            leading=10, alignment=TA_CENTER, spaceBefore=2, spaceAfter=6),
        'ref': ParagraphStyle('rf', fontName='Times-Roman', fontSize=8,
            leading=9.2, alignment=TA_JUSTIFY, spaceAfter=1,
            leftIndent=12, firstLineIndent=-12),
    }

    # frames: página 1 tem faixa de título + 2 colunas; demais só 2 colunas
    band  = Frame(M, H-M-TOPO, W-2*M, TOPO, id='band', leftPadding=0,
                  rightPadding=0, topPadding=0, bottomPadding=4)
    c1a   = Frame(M, M, COL, H-2*M-TOPO, id='c1a', leftPadding=0, rightPadding=0)
    c2a   = Frame(M+COL+GUT, M, COL, H-2*M-TOPO, id='c2a', leftPadding=0, rightPadding=0)
    c1    = Frame(M, M, COL, H-2*M, id='c1', leftPadding=0, rightPadding=0)
    c2    = Frame(M+COL+GUT, M, COL, H-2*M, id='c2', leftPadding=0, rightPadding=0)
    first = PageTemplate(id='first', frames=[band, c1a, c2a])
    rest  = PageTemplate(id='rest', frames=[c1, c2])

    def col_img(fn, escala=0.93):
        fp = OUTPUTS / 'artigo' / fn
        if not fp.exists():
            return None
        ir = ImageReader(str(fp)); iw, ih = ir.getSize()
        w = COL * escala; h = w * ih / iw
        im = Image(str(fp), width=w, height=h); im.hAlign = 'CENTER'
        return im

    story = [NextPageTemplate('rest')]
    story += [Paragraph(TITULO, S['titulo']),
              Paragraph(AUTOR, S['aut']),
              Paragraph(ORIENT, S['inst']),
              Paragraph(INST, S['inst']),
              FrameBreak()]   # encerra a faixa; corpo vai para as colunas
    story += [Paragraph("<b>Resumo—</b>" + RESUMO, S['res']),
              Paragraph("<b><i>Palavras-chave—</i></b>" + PALAVRAS, S['res']),
              Paragraph("<b><i>Abstract—</i></b>" + ABSTRACT, S['res']),
              Paragraph("<b><i>Keywords—</i></b>" + KEYWORDS, S['res']),
              Spacer(1, 3)]
    for kind, payload in CONTENT:
        if kind == 'h1':
            story.append(Paragraph(payload, S['h1']))
        elif kind == 'body':
            story.append(Paragraph(payload, S['body']))
        elif kind == 'gap':
            story.append(Paragraph("[ " + payload + " ]", S['gap']))
        elif kind in ('fig', 'tab'):
            fn, cap = payload
            img = col_img(fn)
            if img is not None:
                story.append(Spacer(1, 3)); story.append(img)
                story.append(Paragraph(cap, S['cap']))
    story.append(Paragraph("REFERÊNCIAS", S['h1']))
    for i, r in enumerate(REFS, 1):
        story.append(Paragraph(f"[{i}] {r}", S['ref']))

    doc = BaseDocTemplate(str(path), pagesize=letter,
                          pageTemplates=[first, rest], title="Short Paper")
    doc.build(story)


# ===========================================================================
# DOCX — 2 colunas IEEE
# ===========================================================================

def render_docx(path):
    from docx import Document
    from docx.shared import Pt, Cm, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.section import WD_SECTION
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from PIL import Image as PILImage

    doc = Document()
    sec = doc.sections[0]
    sec.page_height = Inches(11); sec.page_width = Inches(8.5)
    for m in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
        setattr(sec, m, Inches(0.68))
    nm = doc.styles['Normal']; nm.font.name = 'Times New Roman'; nm.font.size = Pt(9.5)
    nm.paragraph_format.line_spacing = 1.0

    def _cols(section, num):
        cols = section._sectPr.find(qn('w:cols'))
        if cols is None:
            cols = OxmlElement('w:cols'); section._sectPr.append(cols)
        cols.set(qn('w:num'), str(num)); cols.set(qn('w:space'), '288')

    def _runs(p, text, size):
        for part in re.split(r'(</?[bi]>)', text):
            if part == '<b>': p._b = True
            elif part == '</b>': p._b = False
            elif part == '<i>': p._i = True
            elif part == '</i>': p._i = False
            elif part:
                r = p.add_run(part); r.font.name = 'Times New Roman'
                r.font.size = Pt(size); r.bold = getattr(p, '_b', False)
                r.italic = getattr(p, '_i', False)

    def para(text, *, size=9.5, align='justify', indent=0.0, sa=1, ls=1.0,
             hang=False):
        p = doc.add_paragraph(); pf = p.paragraph_format
        pf.space_after = Pt(sa); pf.line_spacing = ls
        if hang:
            pf.left_indent = Cm(0.5); pf.first_line_indent = Cm(-0.5)
        else:
            pf.first_line_indent = Cm(indent)
        pf.alignment = (WD_ALIGN_PARAGRAPH.CENTER if align == 'center'
                        else WD_ALIGN_PARAGRAPH.LEFT if align == 'left'
                        else WD_ALIGN_PARAGRAPH.JUSTIFY)
        _runs(p, text, size)
        return p

    def h1(text):
        p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text); r.font.name = 'Times New Roman'; r.font.size = Pt(10); r.bold = True

    # ---- faixa de título (1 coluna) ----
    _cols(sec, 1)
    para(TITULO, size=15, align='center', sa=7); doc.paragraphs[-1].runs[0].bold = True
    para(AUTOR, size=11, align='center', sa=1)
    para(ORIENT, size=10, align='center', sa=1)
    for r in doc.paragraphs[-1].runs: r.italic = True
    para(INST, size=10, align='center', sa=8)
    for r in doc.paragraphs[-1].runs: r.italic = True

    # ---- corpo (2 colunas) ----
    doc.add_section(WD_SECTION.CONTINUOUS)
    _cols(doc.sections[-1], 2)

    para("<b>Resumo—</b>" + RESUMO, size=9, sa=4)
    para("<b><i>Palavras-chave—</i></b>" + PALAVRAS, size=9, sa=4)
    para("<b><i>Abstract—</i></b>" + ABSTRACT, size=9, sa=4)
    para("<b><i>Keywords—</i></b>" + KEYWORDS, size=9, sa=6)

    for kind, payload in CONTENT:
        if kind == 'h1':
            h1(payload)
        elif kind == 'body':
            para(payload, size=9.5, indent=0.5, sa=1)
        elif kind == 'gap':
            p = para("[ " + payload + " ]", size=9, sa=3)
            for r in p.runs: r.italic = True
        elif kind in ('fig', 'tab'):
            fn, cap = payload
            fp = OUTPUTS / 'artigo' / fn
            if fp.exists():
                pimg = doc.add_paragraph(); pimg.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pimg.paragraph_format.space_before = Pt(3)
                pimg.add_run().add_picture(str(fp), width=Inches(3.2))
                para(cap, size=8.5, align='center', sa=6)

    h1("REFERÊNCIAS")
    for i, r in enumerate(REFS, 1):
        para(f"[{i}] {r}", size=8, sa=2, hang=True)

    doc.save(str(path))


def main():
    render_pdf(OUT_PDF)
    render_docx(OUT_DOCX)
    from pypdf import PdfReader
    n = len(PdfReader(str(OUT_PDF)).pages)
    print(f"PDF (IEEE 2 col):  {OUT_PDF}  ({n} páginas)")
    print(f"DOCX (IEEE 2 col): {OUT_DOCX}")


if __name__ == '__main__':
    main()
