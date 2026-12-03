"""Generate 5 publication-grade, 300 DPI editorial charts for the EC Bahia SAF 2027
Executive Scouting Report and GitHub README.

Color palette (Bahia SAF Editorial):
- Background: #F8F9FA
- Card / Axes: #FFFFFF
- Bahia Blue: #0033A0
- Bahia Red:  #E30613
- Slate Ink:  #1E293B
- Muted Gray: #64748B
- CFG Teal:   #0D9488
- Gold:       #D97706
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "report" / "figures"

BG = "#F8F9FA"
CARD = "#FFFFFF"
BLUE = "#0033A0"
RED = "#E30613"
INK = "#1E293B"
MUTED = "#64748B"
GRID = "#E2E8F0"
TEAL = "#0D9488"
GOLD = "#D97706"
PURPLE = "#6366F1"

mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.facecolor": CARD,
        "figure.facecolor": BG,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "text.color": INK,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "grid.alpha": 0.8,
    }
)


def _clean_spines(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")


def fig1_on_off_rapm() -> Path:
    """Fig 1: Raw On/Off vs Context-Adjusted Ridge RAPM (95% Match-Cluster Bootstrap CI)."""
    res = json.loads((PROCESSED_DIR / "on_off_results.json").read_text(encoding="utf-8"))
    er = res["raw"]["stint_raw"]["everton_on"]
    rapm_players = res["rapm"]["players"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw={"width_ratios": [1.0, 1.25]})
    fig.patch.set_facecolor(BG)

    # Panel A: Raw On vs Off
    metrics = ["xG Criado\n(xGF/90)", "xG Sofrido\n(xGA/90)", "Saldo de xG\n(xGD/90)"]
    on_vals = [er["xg_for_on"], er["xg_against_on"], er["xg_net_on"]]
    off_vals = [er["xg_for_off"], er["xg_against_off"], er["xg_net_off"]]

    x = np.arange(len(metrics))
    w = 0.34
    b1 = ax1.bar(x - w / 2, on_vals, width=w, color=BLUE, label=f"Com Éverton ({er['mins_on']} min)", zorder=3)
    b2 = ax1.bar(x + w / 2, off_vals, width=w, color="#94A3B8", label=f"Sem Éverton ({er['mins_off']} min)", zorder=3)

    ax1.axhline(0, color=INK, linewidth=0.9, zorder=2)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            va = "bottom" if h >= 0 else "top"
            offset = 0.04 if h >= 0 else -0.05
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                h + offset,
                f"{h:+.2f}" if bar.get_x() > 1.5 else f"{h:.2f}",
                ha="center",
                va=va,
                fontsize=8.5,
                fontweight="bold",
                color=INK,
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels(metrics, fontsize=9, fontweight="bold")
    ax1.set_ylim(-0.35, 2.20)
    ax1.set_ylabel("Média por 90 minutos (Opta xG)", fontsize=9, fontweight="bold")
    ax1.set_title("A. Desempenho Bruto On/Off (38 rodadas)", fontsize=10.2, fontweight="bold", loc="left", pad=10)
    ax1.legend(frameon=True, facecolor=CARD, edgecolor=GRID, fontsize=8.0, loc="upper right")
    ax1.grid(axis="x", visible=False)
    _clean_spines(ax1)

    # Panel B: Context-Adjusted Ridge RAPM Forest Plot (xGF/90 and xGD/90)
    order = ["everton_on", "caio_on", "jean_lucas_on", "nestor_on"]
    labels = [rapm_players[k]["label"] for k in order]
    y_pos = np.arange(len(order))

    ax2.axvline(0, color=RED, linestyle="--", linewidth=1.2, zorder=2, label="Efeito nulo (0.00)")

    for i, k in enumerate(order):
        xgf = rapm_players[k]["xg_for_90"]
        xgd = rapm_players[k]["xg_net_90"]
        # xGF/90 slightly above, xGD/90 slightly below
        ax2.errorbar(
            xgf["point"],
            i + 0.14,
            xerr=[[xgf["point"] - xgf["ci_95_low"]], [xgf["ci_95_high"] - xgf["point"]]],
            fmt="o",
            color=BLUE,
            ecolor=BLUE,
            elinewidth=2.0,
            capsize=3.5,
            markersize=6.5,
            zorder=4,
            label="Δ xGF/90 (Ataque)" if i == 0 else None,
        )
        ax2.errorbar(
            xgd["point"],
            i - 0.14,
            xerr=[[xgd["point"] - xgd["ci_95_low"]], [xgd["ci_95_high"] - xgd["point"]]],
            fmt="s",
            color=TEAL,
            ecolor=TEAL,
            elinewidth=2.0,
            capsize=3.5,
            markersize=6.0,
            zorder=4,
            label="Δ Saldo xG/90 (Líquido)" if i == 0 else None,
        )
        ax2.text(
            xgf["ci_95_high"] + 0.06,
            i + 0.14,
            f"{xgf['point']:+.2f} (P>0: {xgf['prob_positive']:.0%})",
            va="center",
            fontsize=7.8,
            color=BLUE,
            fontweight="bold",
        )
        ax2.text(
            xgd["ci_95_high"] + 0.06,
            i - 0.14,
            f"{xgd['point']:+.2f} (P>0: {xgd['prob_positive']:.0%})",
            va="center",
            fontsize=7.8,
            color=TEAL,
            fontweight="bold",
        )

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=9.2, fontweight="bold")
    ax2.set_ylim(4.15, -0.55)
    ax2.set_xlim(-1.75, 1.85)
    ax2.set_xlabel("Efeito Marginal Ajustado por 90 min (IC 95% Bootstrap por jogo, N=1.500)", fontsize=8.5, fontweight="bold")
    ax2.set_title("B. RAPM Ajustado (Adversário, Mando, Game State)", fontsize=10.2, fontweight="bold", loc="left", pad=10)
    ax2.legend(frameon=True, facecolor=CARD, edgecolor=GRID, fontsize=7.6, loc="lower center", ncol=3)
    ax2.grid(axis="y", visible=False)
    _clean_spines(ax2)

    fig.suptitle(
        "Sem colapso coletivo em 2026: saída de Éverton Ribeiro exige reposição de perfil, não pânico de mercado",
        fontsize=12.5,
        fontweight="bold",
        color=INK,
        x=0.02,
        ha="left",
        y=0.98,
    )
    fig.text(
        0.02,
        0.01,
        "Fonte: FotMob (Opta) & ge.globo (38 rodadas Brasileirão 2026; 197 stints). Ridge α=15 com bootstrap em bloco por partida (N=1.500). Todos os ICs cruzam zero.",
        fontsize=7.5,
        color=MUTED,
    )
    plt.tight_layout(rect=[0, 0.035, 1, 0.93])
    out = FIG_DIR / "fig1_on_off_rapm.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig2_internal_redistribution() -> Path:
    """Fig 2: Bahia Internal Midfielders vs Everton Ribeiro across the 4 tactical pillars."""
    df = pd.read_parquet(PROCESSED_DIR / "tactical_profiles_2026.parquet")
    bahia = df[df["team_id"] == 7877].copy()
    keep_names = ["Éverton Ribeiro", "Rodrigo Nestor", "Caio Alexandre", "Jean Lucas", "Nicolás Acevedo", "Erick"]
    bahia = bahia[bahia["player_name"].isin(keep_names)].copy()
    bahia["order"] = bahia["player_name"].apply(lambda x: keep_names.index(x))
    bahia = bahia.sort_values("order")

    pillars = ["pillar_creation", "pillar_progression", "pillar_finishing", "pillar_defense"]
    pillar_labels = ["Criação\n(xA, KP, BCC)", "Progressão &\nEntrelinhas", "Finalização &\nÁrea", "Sem Bola &\nPressão"]

    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    fig.patch.set_facecolor(BG)

    x = np.arange(len(bahia))
    width = 0.19
    colors = [BLUE, TEAL, GOLD, RED]

    for j, (pcol, plab, col) in enumerate(zip(pillars, pillar_labels, colors)):
        vals = bahia[pcol].values
        offset = (j - 1.5) * width
        bars = ax.bar(x + offset, vals, width=width, color=col, label=plab.replace("\n", " "), zorder=3, alpha=0.92)
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + 1.5,
                f"{h:.0f}",
                ha="center",
                va="bottom",
                fontsize=7.3,
                fontweight="bold",
                color=INK,
            )

    # Highlight Everton Ribeiro column subtly
    ax.axvspan(-0.48, 0.48, color=BLUE, alpha=0.07, zorder=1)
    ax.axhline(70, color=MUTED, linestyle=":", linewidth=1.0, zorder=2)
    ax.text(
        3.62,
        72.0,
        "Referência Top 30% (P70)",
        fontsize=7.3,
        color=MUTED,
        ha="center",
        bbox=dict(boxstyle="round,pad=0.14", fc=CARD, ec="none", alpha=0.92),
        zorder=4,
    )

    xlabels = [f"{r['player_name']}\n({int(r['minutes'])} min | Sim {r['tactical_similarity_score']:.0f})" for _, r in bahia.iterrows()]
    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, fontsize=8.3, fontweight="bold")
    ax.set_ylim(0, 106)
    ax.set_ylabel("Percentil no Pool Sul-Americano (n=642 meias)", fontsize=9, fontweight="bold")
    ax.legend(frameon=True, facecolor=CARD, edgecolor=GRID, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.13), fontsize=8.2)
    ax.grid(axis="x", visible=False)
    _clean_spines(ax)

    fig.suptitle(
        "Nestor absorve criação (P90), mas deixa lacuna de progressão (P55) e pressão pós-perda (P46) sem Éverton",
        fontsize=11.8,
        fontweight="bold",
        color=INK,
        x=0.02,
        ha="left",
        y=0.99,
    )
    fig.text(
        0.02,
        0.01,
        "Fonte: FotMob (Opta) 2026. Percentis calculados sobre 642 meio-campistas (≥600 min) em 5 ligas sul-americanas. Sim = Similaridade tática a Éverton Ribeiro (0–100).",
        fontsize=7.4,
        color=MUTED,
    )
    plt.tight_layout(rect=[0, 0.035, 1, 0.91])
    out = FIG_DIR / "fig2_internal_redistribution.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig3_umap_archetypes() -> Path:
    """Fig 3: UMAP + GMM-BIC Tactical Archetype Map highlighting Everton, Bahia, and Top CFG Targets."""
    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")
    meta = json.loads((PROCESSED_DIR / "tactical_clustering_meta.json").read_text(encoding="utf-8"))

    archetypes = sorted(df["archetype"].unique())
    palette = {
        "Construtor de Entrelinhas": BLUE,
        "Meia-Atacante / Finalizador": RED,
        "Regista / Volante Construtor": TEAL,
        "Box-to-Box Dinâmico": GOLD,
        "Volante de Contenção / Pressão": "#64748B",
        "Interior de Apoio / Rotação": PURPLE,
    }

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    fig.patch.set_facecolor(BG)

    for arch in archetypes:
        sub = df[df["archetype"] == arch]
        ax.scatter(
            sub["umap_1"],
            sub["umap_2"],
            s=28,
            alpha=0.35,
            color=palette.get(arch, MUTED),
            edgecolors="none",
            label=f"{arch} (n={len(sub)})",
            zorder=2,
        )

    # Highlight Bahia internal midfielders
    bahia = df[(df["team_id"] == 7877) & (df["player_id"] != 263937)]
    bahia_key = bahia[bahia["player_name"].isin(["Rodrigo Nestor", "Caio Alexandre", "Jean Lucas"])]
    ax.scatter(
        bahia_key["umap_1"],
        bahia_key["umap_2"],
        s=95,
        marker="D",
        color=INK,
        edgecolors=CARD,
        linewidth=1.3,
        zorder=5,
        label="Elenco Bahia 2026 (Nestor, Caio, Jean)",
    )

    # Highlight Top 6 Shortlist targets (2 per shelf)
    top_targets_names = [
        "Bruno Zapelli",
        "Esteban Fernández",
        "Ramiro Hernandes",
        "Facundo Farías",
        "Gustavinho",
        "Jabes Saralegui",
    ]
    tdf = df[df["player_name"].isin(top_targets_names)].drop_duplicates("player_name")
    ax.scatter(
        tdf["umap_1"],
        tdf["umap_2"],
        s=115,
        marker="o",
        color=GOLD,
        edgecolors=INK,
        linewidth=1.3,
        zorder=6,
        label="Top Alvos Shortlist CFG 2027",
    )

    # Highlight Everton Ribeiro
    er = df[(df["player_id"] == 263937) & (df["league_id"] == 268)].iloc[0]
    ax.scatter(
        er["umap_1"],
        er["umap_2"],
        s=260,
        marker="*",
        color=RED,
        edgecolors=INK,
        linewidth=1.2,
        zorder=7,
        label="★ Éverton Ribeiro (Alvo 2026)",
    )

    # Clean non-overlapping radial callout offsets around the top cluster
    offsets = {
        "Éverton Ribeiro": (-130, 32),
        "Bruno Zapelli": (-138, 6),
        "Esteban Fernández": (-148, -10),
        "Facundo Farías": (-115, -36),
        "Rodrigo Nestor": (42, 34),
        "Jean Lucas": (85, 16),
        "Jabes Saralegui": (58, -4),
        "Ramiro Hernandes": (52, -24),
        "Gustavinho": (28, -36),
        "Caio Alexandre": (-118, -34),
    }

    annotate_df = pd.concat([df[(df["player_id"] == 263937) & (df["league_id"] == 268)], tdf, bahia_key], ignore_index=True)
    for _, r in annotate_df.iterrows():
        nm = r["player_name"]
        dx, dy = offsets.get(nm, (10, 10))
        is_er = nm == "Éverton Ribeiro"
        is_bahia = r["team_id"] == 7877 and not is_er
        tag = f"{nm} (Sim {r['tactical_similarity_score']:.0f})" if not is_er else "★ Éverton Ribeiro"
        ax.annotate(
            tag,
            xy=(r["umap_1"], r["umap_2"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.6 if not is_er else 8.4,
            fontweight="bold" if (is_er or not is_bahia) else "normal",
            color=RED if is_er else (INK if not is_bahia else BLUE),
            bbox=dict(boxstyle="round,pad=0.22", fc=CARD, ec=RED if is_er else "#CBD5E1", alpha=0.95, lw=0.8),
            arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.75, shrinkA=0, shrinkB=4),
            zorder=8,
        )

    ymin, ymax = ax.get_ylim()
    ax.set_ylim(ymin, ymax + 1.6)

    ax.set_xlabel("UMAP Dimensão 1 (Criação & Progressão no Terço Final)", fontsize=9, fontweight="bold")
    ax.set_ylabel("UMAP Dimensão 2 (Volume Defensivo vs Chegada na Área)", fontsize=9, fontweight="bold")
    ax.legend(frameon=True, facecolor=CARD, edgecolor=GRID, fontsize=7.6, loc="lower left", ncol=2)
    _clean_spines(ax)

    fig.suptitle(
        f"Mapa Tático UMAP + GMM (k={meta['selected_k']}): Zapelli, E. Fernández e R. Hernandes orbitam o núcleo de Éverton",
        fontsize=11.6,
        fontweight="bold",
        color=INK,
        x=0.02,
        ha="left",
        y=0.98,
    )
    fig.text(
        0.02,
        0.01,
        "Fonte: FotMob (Opta) 2026 — 642 meias (BRA, ARG, COL, CHI, BOL; ≥600 min). RobustScaler + PCA (87,2% var.) + GMM selecionado via BIC + projeção UMAP.",
        fontsize=7.4,
        color=MUTED,
    )
    plt.tight_layout(rect=[0, 0.035, 1, 0.94])
    out = FIG_DIR / "fig3_umap_archetypes.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig4_radar_comparison() -> Path:
    """Fig 4: Side-by-side Polar Radar comparing Everton Ribeiro vs Top 3 CFG Shelf Picks & Nestor."""
    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")

    radar_cols = [
        "pct_xa_per_90",
        "pct_key_passes_per_90",
        "pct_big_chances_created_per_90",
        "pct_line_breaking_passes_per_90",
        "pct_accurate_passes_per_90",
        "pct_dribbles_per_90",
        "pct_xg_per_90",
        "pct_def_actions_per_90",
    ]
    radar_labels = [
        "xA/90",
        "Passes-\nChave",
        "Grandes\nChances",
        "Passes\nQuebra-Linha",
        "Passes\nCertos",
        "Dribles\nCertos",
        "xG/90",
        "Ações\nDefensivas",
    ]

    er = df[(df["player_id"] == 263937) & (df["league_id"] == 268)].iloc[0]
    comparisons = [
        ("Bruno Zapelli", "Prateleira 1 • Titular Pronto\nAthletico-PR | 24a | €4,5M | Sim 92,4", BLUE),
        ("Ramiro Hernandes", "Prateleira 2 • Aposta Sub-23\nBelgrano | 22a | €2,0M | Sim 84,6", TEAL),
        ("Esteban Fernández", "Prateleira 3 • Oportunidade (Ctr 12/26)\nGimnasia Mza | 24a | €1,0M | Sim 85,5", GOLD),
        ("Rodrigo Nestor", "Referência Interna • Bahia SAF\n26a | 1.948 min | Sim 76,3", PURPLE),
    ]

    N = len(radar_cols)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]
    er_vals = [float(er[c]) for c in radar_cols] + [float(er[radar_cols[0]])]

    fig, axes = plt.subplots(1, 4, figsize=(13.2, 4.1), subplot_kw=dict(polar=True))
    fig.patch.set_facecolor(BG)

    for ax, (pname, subtitle, color) in zip(axes, comparisons):
        row = df[df["player_name"] == pname].iloc[0]
        vals = [float(row[c]) for c in radar_cols] + [float(row[radar_cols[0]])]

        ax.set_facecolor(CARD)
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)

        # Everton reference polygon
        ax.plot(angles, er_vals, color=RED, linewidth=1.8, linestyle="--", label="Éverton Ribeiro (2026)", zorder=3)
        ax.fill(angles, er_vals, color=RED, alpha=0.10, zorder=2)

        # Candidate polygon
        ax.plot(angles, vals, color=color, linewidth=2.2, label=pname, zorder=4)
        ax.fill(angles, vals, color=color, alpha=0.22, zorder=3)

        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(radar_labels, fontsize=7.0, fontweight="bold", color=INK)
        ax.set_ylim(0, 100)
        ax.set_yticks([25, 50, 75, 100])
        ax.set_yticklabels(["25", "50", "75", ""], fontsize=6.5, color=MUTED)
        ax.spines["polar"].set_color(GRID)
        ax.grid(color=GRID, linewidth=0.7)
        ax.set_title(f"{pname}\n{subtitle}", fontsize=8.0, fontweight="bold", color=INK, pad=14)

    # Shared legend centered cleanly below suptitle
    legend_handles = [
        Patch(facecolor=RED, edgecolor=RED, alpha=0.35, label="Referência: Éverton Ribeiro (Bahia 2026, tracejado vermelho)"),
        Patch(facecolor=BLUE, edgecolor=BLUE, alpha=0.35, label="Candidato / Referência Interna (preenchido)"),
    ]
    fig.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.925), ncol=2, frameon=True, facecolor=CARD, edgecolor=GRID, fontsize=7.9)

    fig.suptitle(
        "DNA Estatístico (Percentis Opta 2026): Zapelli espelha Éverton; E. Fernández entrega mais pressão sem bola",
        fontsize=11.6,
        fontweight="bold",
        color=INK,
        x=0.02,
        ha="left",
        y=0.985,
    )
    fig.text(
        0.02,
        0.01,
        "Fonte: FotMob (Opta) 2026 & Transfermarkt. Percentis (0–100) relativos aos 642 meio-campistas qualificados no pool sul-americano.",
        fontsize=7.4,
        color=MUTED,
    )
    plt.tight_layout(rect=[0, 0.085, 1, 0.85])
    out = FIG_DIR / "fig4_radar_comparison.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig5_fit_to_cost_matrix() -> Path:
    """Fig 5: CFG Fit-to-Cost Matrix (Tactical Similarity vs Market Value €M, colored by Shelf)."""
    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")
    shelves = [
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    ]
    sub = df[df["cfg_shelf"].isin(shelves) & df["market_value_eur_m"].notna()].copy()
    sub = sub[sub["market_value_eur_m"] <= 10.5].copy()

    shelf_colors = {
        "Prateleira 1: Titular Pronto (2027)": BLUE,
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)": TEAL,
        "Prateleira 3: Oportunidade / Rede CFG": GOLD,
    }

    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    fig.patch.set_facecolor(BG)

    # Optimal CFG zone shading (High Similarity >= 75, Affordable MV <= €5.0M)
    ax.axvspan(0.0, 5.0, ymin=0.55, ymax=1.0, color=TEAL, alpha=0.08, zorder=1)
    ax.text(0.05, 96.0, "ZONA ÓTIMA CFG\nAlta Similaridade (≥75) + Custo ≤ €5M", fontsize=8.0, fontweight="bold", color=TEAL, va="top")

    for sh in shelves:
        s = sub[sub["cfg_shelf"] == sh]
        sizes = np.clip(s["minutes"] / 18.0, 35, 190)
        ax.scatter(
            s["market_value_eur_m"],
            s["tactical_similarity_score"],
            s=sizes,
            color=shelf_colors[sh],
            alpha=0.72,
            edgecolors=INK,
            linewidth=0.7,
            label=f"{sh} (n={len(s)})",
            zorder=4,
        )

    # Annotate top actionable picks cleanly with zero overlaps
    highlights = [
        ("Bruno Zapelli", (12, -3)),
        ("Esteban Fernández", (-32, 18)),
        ("Ramiro Hernandes", (-132, -8)),
        ("Facundo Farías", (10, 20)),
        ("Facundo Lencioni", (14, 2)),
        ("Jabes Saralegui", (16, -16)),
        ("Gustavinho", (10, -24)),
        ("João Cruz", (-105, 10)),
        ("Jeremías Lucco", (8, -22)),
        ("Robson Matheus", (14, -6)),
    ]
    for nm, (dx, dy) in highlights:
        m = sub[sub["player_name"] == nm]
        if m.empty:
            continue
        r = m.iloc[0]
        cfg_tag = " [CFG]" if r["is_cfg_network"] else ""
        mv_val = float(r["market_value_eur_m"])
        mv_fmt = f"€{mv_val:.2f}M" if mv_val < 1.0 else f"€{mv_val:.1f}M"
        lbl = f"{nm}{cfg_tag} ({int(r['age'])}a, {mv_fmt})"
        ax.annotate(
            lbl,
            xy=(r["market_value_eur_m"], r["tactical_similarity_score"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.6,
            fontweight="bold",
            color=INK,
            bbox=dict(boxstyle="round,pad=0.2", fc=CARD, ec="#CBD5E1", alpha=0.92, lw=0.7),
            arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.7, shrinkA=0, shrinkB=4),
            zorder=6,
        )

    ax.axhline(75, color=MUTED, linestyle="--", linewidth=0.9, zorder=2)
    ax.axvline(5.0, color=MUTED, linestyle="--", linewidth=0.9, zorder=2)
    ax.set_xlim(-0.2, 9.2)
    ax.set_ylim(48, 97)
    ax.set_xlabel("Valor de Mercado Transfermarkt 2026 (€ Milhões)", fontsize=9.2, fontweight="bold")
    ax.set_ylabel("Similaridade Tática a Éverton Ribeiro (0–100)", fontsize=9.2, fontweight="bold")
    ax.legend(frameon=True, facecolor=CARD, edgecolor=GRID, fontsize=8.0, loc="lower right")
    _clean_spines(ax)

    fig.suptitle(
        "Matriz Fit-to-Cost CFG 2027: 7 alvos combinam similaridade ≥79 e avaliação ≤€4,5M com curva etária de revenda",
        fontsize=11.5,
        fontweight="bold",
        color=INK,
        x=0.02,
        ha="left",
        y=0.98,
    )
    fig.text(
        0.02,
        0.01,
        "Fonte: FotMob (Opta) 2026 & Transfermarkt (dez/2026). Tamanho da bolha proporcional aos minutos jogados. Robson Matheus (Bolívar) destacado como ativo intragrupo CFG.",
        fontsize=7.4,
        color=MUTED,
    )
    plt.tight_layout(rect=[0, 0.035, 1, 0.94])
    out = FIG_DIR / "fig5_fit_to_cost_matrix.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def generate_all() -> list[Path]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    paths = [
        fig1_on_off_rapm(),
        fig2_internal_redistribution(),
        fig3_umap_archetypes(),
        fig4_radar_comparison(),
        fig5_fit_to_cost_matrix(),
    ]
    for p in paths:
        print(f"Generated 300 DPI chart: {p}")
    return paths


if __name__ == "__main__":
    generate_all()
