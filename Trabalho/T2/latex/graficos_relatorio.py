# -*- coding: utf-8 -*-
"""
Gráficos usados no corpo do relatório.

Usam os mesmos dados de resultados/*.csv e o mesmo estilo de graficos.py (fornecido), com
títulos e rótulos próprios. Os gráficos padrão gerados por graficos.py não são alterados.

Uso, a partir da pasta do trabalho:  python3 latex/graficos_relatorio.py
"""
import csv
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
RES = os.path.join(RAIZ, "resultados")
SAIDA = os.path.join(RAIZ, "graficos")

NOME_CARGA = {"sequencial": "sequencial", "aleatoria": "aleatória",
              "concentrada": "concentrada", "rajadas": "rajadas"}
NOME_MODO = {"polling": "polling", "interrupcao": "interrupção", "dma": "DMA"}


def ler(nome):
    with open(os.path.join(RES, nome), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def barras(plt, nome, titulo, grupos, series, valores, rotulo_x, rotulo_y, log=False):
    """valores[(grupo, serie)] -> número. Gráfico de barras agrupadas."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    largura = 0.8 / max(1, len(series))
    for k, s in enumerate(series):
        xs = [i + k * largura for i in range(len(grupos))]
        ax.bar(xs, [valores[(g, s)] for g in grupos], largura, label=str(s))
    ax.set_xticks([i + largura * (len(series) - 1) / 2.0 for i in range(len(grupos))])
    ax.set_xticklabels([str(g) for g in grupos])
    ax.set_title(titulo)
    if rotulo_x:
        ax.set_xlabel(rotulo_x)
    ax.set_ylabel(rotulo_y)
    if log:
        ax.set_yscale("log")
        minimo, maximo = ax.get_ylim()
        ax.set_ylim(minimo, maximo * 4)      # espaço para a legenda acima das barras
    ax.legend(fontsize=9, ncol=len(series), loc="upper right")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(SAIDA, nome), dpi=130)
    plt.close(fig)


def linhas(plt, nome, titulo, series_xy, rotulo_x, rotulo_y):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for s, pontos in series_xy.items():
        pontos = sorted(pontos)
        ax.plot([p[0] for p in pontos], [p[1] for p in pontos], marker="o", label=str(s))
    ax.set_title(titulo)
    ax.set_xlabel(rotulo_x)
    ax.set_ylabel(rotulo_y)
    ax.set_xticks([p[0] for p in sorted(next(iter(series_xy.values())))])
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(SAIDA, nome), dpi=130)
    plt.close(fig)


def main():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib não está instalado.")
        sys.exit(1)
    es, po = ler("es.csv"), ler("arquivos_por_operacao.csv")

    x1 = [r for r in es if r["experimento"] == "X1"]
    cargas = list(dict.fromkeys(NOME_CARGA[r["carga"]] for r in x1))
    escs = list(dict.fromkeys(r["escalonador"] for r in x1))
    barras(plt, "relatorio_X1_resposta_media.png", "X1: tempo de resposta médio por carga",
           cargas, escs,
           {(NOME_CARGA[r["carga"]], r["escalonador"]): float(r["resposta_media_ms"]) for r in x1},
           "carga", "tempo de resposta médio (ms, escala logarítmica)", log=True)

    x4 = [r for r in po if r["experimento"] == "X4" and r["operacao"] == "open"]
    linhas(plt, "relatorio_X4_open.png", "X4: custo do open conforme a profundidade",
           {"acessos por open": [(int(r["carga"].split("_")[1]), float(r["acessos_medios"])) for r in x4],
            "tempo por open (ms)": [(int(r["carga"].split("_")[1]), float(r["tempo_medio_ms"])) for r in x4]},
           "profundidade (diretórios)", "acessos ou tempo (ms)")

    x8 = [r for r in es if r["experimento"] == "X8"]
    tamanhos = sorted({int(r["n_blocos_req"]) for r in x8})
    modos = [NOME_MODO[m] for m in ("polling", "interrupcao", "dma")]
    barras(plt, "relatorio_X8_cpu.png", "X8: CPU gasta com E/S conforme o tamanho da requisição",
           tamanhos, modos,
           {(int(r["n_blocos_req"]), NOME_MODO[r["modo_cpu"]]): float(r["cpu_es_pct"]) for r in x8},
           "blocos por requisição", "tempo de CPU (%, escala logarítmica)", log=True)

    print("Gráficos do relatório gravados em %s" % SAIDA)


if __name__ == "__main__":
    main()
