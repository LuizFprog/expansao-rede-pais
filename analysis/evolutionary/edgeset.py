"""Representação edge-set (Raidl e Julstrom, 2003) adaptada ao PAIS: cada indivíduo
é uma árvore de H com raiz virtual R (a malha PAIS contraída), gravada no mesmo
vetor binário do PAISProblem, sem ciclos e sem enlaces soltos por construção."""

# Representação por conjunto de arestas (edge-set, Raidl e Julstrom, 2003, IEEE TEC
# 7(3):225-239) adaptada ao PAIS. A malha PAIS vira uma raiz virtual R; o grafo de
# busca H tem R e as comunidades, e as arestas de H são os enlaces candidatos (um
# acesso liga a comunidade a R, um par liga duas comunidades). Cada indivíduo é uma
# árvore de H que contém R e um subconjunto qualquer das comunidades, gravada no
# mesmo vetor binário do PAISProblem: sem ciclos e sem enlaces soltos por construção.
#
# Operadores (pymoo):
#   amostragem  árvore aleatória crescida a partir de R (Prim aleatório), com nº de
#               comunidades sorteado uniformemente em 0..n; as sementes TCC, PAIS
#               puro e MST entram primeiro, convertidas em árvore se preciso.
#   cruzamento  KruskalRST*: comunidades do filho = R + as comuns aos dois pais +
#               cada uma das demais com probabilidade 0,5. Kruskal sobre as arestas
#               da união com as duas pontas nesse conjunto, primeiro as comuns aos
#               pais e depois as outras, cada grupo em ordem aleatória, sem ciclo.
#               Comunidades que ficarem fora do componente de R são ligadas, se
#               possível, por enlaces candidatos quaisquer de H (como no KruskalRST*
#               original, que completa com arestas do grafo); as que ainda ficarem
#               isoladas saem do filho.
#   mutação     uma operação por indivíduo, sorteada entre as aplicáveis: incluir
#               uma comunidade não atendida como folha, remover uma folha, ou trocar
#               uma aresta (inserir um enlace entre dois nós da árvore e remover
#               outra aresta, sorteada, do ciclo formado).

import numpy as np
from pymoo.algorithms.moo.moead import MOEAD
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.algorithms.moo.nsga3 import NSGA3
from pymoo.core.crossover import Crossover
from pymoo.core.mutation import Mutation
from pymoo.core.sampling import Sampling
from pymoo.decomposition.tchebicheff import Tchebicheff

R = 0   # índice da raiz virtual (malha PAIS contraída)


class _UF:
    """Union-find com compressão de caminho, sobre nós 0..n-1."""

    def __init__(self, n):
        self.p = list(range(n))

    def achar(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def unir(self, a, b):
        """Une os conjuntos de a e b; False se já estavam juntos (formaria ciclo)."""
        ra, rb = self.achar(a), self.achar(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


class GrafoH:
    """Grafo de busca H: nó 0 = R, nós 1..n = comunidades; aresta g = gene g."""

    def __init__(self, E_cand):
        E = E_cand.reset_index(drop=True)
        comunidades = list(dict.fromkeys(E.loc[E['tipo'] == 'cand_pais', 'u']))
        self.nomes = ['R'] + comunidades
        idx = {c: i + 1 for i, c in enumerate(comunidades)}
        self.n_nos, self.n_genes = len(self.nomes), len(E)
        self.km = E['km'].to_numpy(dtype=float)
        self.a = np.array([idx[u] for u in E['u']])
        self.b = np.array([R if t == 'cand_pais' else idx[v]
                           for v, t in zip(E['v'], E['tipo'])])
        self.a, self.b = self.a.tolist(), self.b.tolist()   # listas: laços mais rápidos
        self.adj = [[] for _ in range(self.n_nos)]
        for g in range(self.n_genes):
            self.adj[self.a[g]].append((g, self.b[g]))
            self.adj[self.b[g]].append((g, self.a[g]))

    # ---- leitura e diagnóstico ----------------------------------------------
    def genes(self, x):
        return np.flatnonzero(x).tolist()

    def vetor(self, genes):
        x = np.zeros(self.n_genes, dtype=bool)
        x[list(genes)] = True
        return x

    def nos(self, genes):
        """Nós tocados pelas arestas, sempre com R."""
        s = {R}
        for g in genes:
            s.add(self.a[g])
            s.add(self.b[g])
        return s

    def diagnostico(self, x):
        """(tem_soltos, tem_ciclo) de um vetor binário: arestas fora do componente
        de R e ciclo dentro dele (em H, com a malha PAIS contraída)."""
        gs = self.genes(x)
        uf = _UF(self.n_nos)
        for g in gs:
            uf.unir(self.a[g], self.b[g])
        rr = uf.achar(R)
        no_comp = [g for g in gs if uf.achar(self.a[g]) == rr]
        nos = self.nos(no_comp)
        return len(no_comp) < len(gs), len(no_comp) > len(nos) - 1

    def eh_arvore(self, x):
        soltos, ciclo = self.diagnostico(x)
        return not soltos and not ciclo

    def para_arvore(self, x):
        """Converte um vetor qualquer em árvore de H: fica o componente de R e,
        dentro dele, a árvore geradora de menor cabo (Kruskal por km)."""
        gs = self.genes(x)
        uf = _UF(self.n_nos)
        for g in gs:
            uf.unir(self.a[g], self.b[g])
        rr = uf.achar(R)
        comp = [g for g in gs if uf.achar(self.a[g]) == rr]
        uf = _UF(self.n_nos)
        arv = [g for g in sorted(comp, key=lambda g: self.km[g])
               if uf.unir(self.a[g], self.b[g])]
        return self.vetor(arv)

    # ---- construção ---------------------------------------------------------
    def arvore_aleatoria(self, k, rng):
        """Árvore crescida a partir de R por k inclusões de folha, cada uma por
        um enlace sorteado uniformemente na fronteira da árvore."""
        dentro, arv = {R}, []
        for _ in range(k):
            fronteira = [(g, o) for n in dentro for g, o in self.adj[n] if o not in dentro]
            if not fronteira:
                break
            g, o = fronteira[rng.integers(len(fronteira))]
            arv.append(g)
            dentro.add(o)
        return arv

    def kruskal_rst(self, g1, g2, rng, p_extra=0.5):
        """Filho de dois pais (listas de genes) pelo KruskalRST* descrito no módulo."""
        s1, s2 = set(g1), set(g2)
        n1, n2 = self.nos(s1), self.nos(s2)
        dif = list(n1 ^ n2)
        sorteio = rng.random(len(dif)) < p_extra
        alvo = (n1 & n2) | {v for v, s in zip(dif, sorteio) if s}
        alvo.add(R)
        a, b = self.a, self.b
        embaralhar = lambda lst: [lst[i] for i in rng.permutation(len(lst))]
        comuns = embaralhar(list(s1 & s2))
        resto = embaralhar([g for g in s1 ^ s2 if a[g] in alvo and b[g] in alvo])
        pai = list(range(self.n_nos))

        def achar(x):
            while pai[x] != x:
                pai[x] = pai[pai[x]]
                x = pai[x]
            return x

        arv = []

        def kruskal(lista):
            for g in lista:
                ra, rb = achar(a[g]), achar(b[g])
                if ra != rb:
                    pai[ra] = rb
                    arv.append(g)

        kruskal(comuns + resto)
        rr = achar(R)
        if any(achar(v) != rr for v in alvo):
            kruskal(embaralhar([g for n in alvo for g, o in self.adj[n] if n < o and o in alvo]))
            rr = achar(R)
        return [g for g in arv if achar(a[g]) == rr]

    def mutar(self, genes, rng):
        """Uma operação de mutação (incluir folha, remover folha ou trocar aresta),
        sorteada entre as aplicáveis à árvore."""
        arv = set(genes)
        dentro = self.nos(arv)
        grau = {}
        for g in arv:
            for n in (self.a[g], self.b[g]):
                grau[n] = grau.get(n, 0) + 1
        incluir = [g for n in dentro for g, o in self.adj[n] if o not in dentro]
        folhas = [g for g in arv
                  if (self.a[g] != R and grau[self.a[g]] == 1)
                  or (self.b[g] != R and grau[self.b[g]] == 1)]
        trocar = [g for n in dentro for g, o in self.adj[n]
                  if n < o and o in dentro and g not in arv]
        ops = [op for op, c in (('incluir', incluir), ('remover', folhas),
                                ('trocar', trocar)) if c]
        if not ops:
            return list(arv)
        op = ops[rng.integers(len(ops))]
        if op == 'incluir':
            arv.add(incluir[rng.integers(len(incluir))])
        elif op == 'remover':
            arv.discard(folhas[rng.integers(len(folhas))])
        else:
            g = trocar[rng.integers(len(trocar))]
            ciclo = self._caminho(arv, self.a[g], self.b[g])
            arv.discard(ciclo[rng.integers(len(ciclo))])
            arv.add(g)
        return list(arv)

    def _caminho(self, arv, origem, destino):
        """Genes do caminho entre dois nós da árvore (busca em largura)."""
        vizinhos = {}
        for g in arv:
            a, b = self.a[g], self.b[g]
            vizinhos.setdefault(a, []).append((g, b))
            vizinhos.setdefault(b, []).append((g, a))
        pai, fila = {origem: None}, [origem]
        for n in fila:
            if n == destino:
                break
            for g, o in vizinhos.get(n, ()):
                if o not in pai:
                    pai[o] = (g, n)
                    fila.append(o)
        caminho, n = [], destino
        while pai[n] is not None:
            g, n = pai[n]
            caminho.append(g)
        return caminho


class AmostragemArvore(Sampling):
    """Sementes (convertidas em árvore) seguidas de árvores aleatórias com nº de
    comunidades sorteado uniformemente em 0..n."""

    def __init__(self, H, sementes=None):
        super().__init__()
        self.H = H
        self.sementes = sementes

    def _do(self, problem, n_samples, *args, random_state=None, **kwargs):
        H, rng = self.H, random_state
        X = [H.para_arvore(s) for s in (self.sementes if self.sementes is not None else [])]
        while len(X) < n_samples:
            X.append(H.vetor(H.arvore_aleatoria(int(rng.integers(H.n_nos)), rng)))
        return np.array(X[:n_samples], dtype=bool)


class CruzamentoKruskal(Crossover):
    """KruskalRST* com dois pais e dois filhos (cada filho com seu sorteio)."""

    def __init__(self, H, prob=0.8, p_extra=0.5, **kwargs):
        super().__init__(2, 2, prob=prob, **kwargs)
        self.H, self.p_extra = H, p_extra

    def _do(self, problem, X, *args, random_state=None, **kwargs):
        H = self.H
        _, n_matings, n_var = X.shape
        Q = np.zeros((2, n_matings, n_var), dtype=bool)
        for k in range(n_matings):
            g1, g2 = H.genes(X[0, k]), H.genes(X[1, k])
            for j in range(2):
                Q[j, k] = H.vetor(H.kruskal_rst(g1, g2, random_state, self.p_extra))
        return Q


class MutacaoArvore(Mutation):
    """Uma operação de mutação de árvore por indivíduo (ver GrafoH.mutar)."""

    def __init__(self, H, prob=1.0, **kwargs):
        super().__init__(prob=prob, **kwargs)
        self.H = H

    def _do(self, problem, X, *args, random_state=None, **kwargs):
        H = self.H
        return np.array([H.vetor(H.mutar(H.genes(x), random_state)) for x in X],
                        dtype=bool)


def montar_algoritmo_edgeset(nome, problem, sementes=None, pop_size=100, p_cross=0.8):
    """NSGA-II, NSGA-III ou MOEA/D com os operadores edge-set e os mesmos demais
    parâmetros de experiment.montar_algoritmo. Devolve (algoritmo, H)."""
    from analysis.evolutionary.experiment import direcoes_referencia
    H = GrafoH(problem.E_cand)
    ops = dict(sampling=AmostragemArvore(H, sementes),
               crossover=CruzamentoKruskal(H, prob=p_cross),
               mutation=MutacaoArvore(H))
    if nome == 'nsga2':
        return NSGA2(pop_size=pop_size, eliminate_duplicates=True, **ops), H
    dirs = direcoes_referencia(problem.n_obj, pop_size)
    if nome == 'nsga3':
        return NSGA3(dirs, pop_size=pop_size, eliminate_duplicates=True, **ops), H
    if nome == 'moead':
        return MOEAD(dirs, n_neighbors=20, prob_neighbor_mating=0.9,
                     decomposition=Tchebicheff(), **ops), H
    raise ValueError(f'algoritmo desconhecido: {nome}')
