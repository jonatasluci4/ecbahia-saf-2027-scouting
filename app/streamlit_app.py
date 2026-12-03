"""EC Bahia SAF 2027 — Interactive Quantitative Scouting & CFG Shortlist Simulator.

Run locally:
    python -m streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.models.cfg_asset_scoring import compute_cfg_scores  # noqa: E402

PROCESSED_DIR = ROOT / "data" / "processed"

BAHIA_NAVY = "#071A40"
BAHIA_BLUE = "#0033A0"
BAHIA_RED = "#E30613"
TEAL = "#0D9488"
AMBER = "#D97706"
SLATE_900 = "#0F172A"
SLATE_600 = "#475569"
SLATE_500 = "#64748B"
BORDER_LIGHT = "#E2E8F0"
GRID_LIGHT = "#F1F5F9"
CANVAS_BG = "#F6F8FB"
FONT_UI = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"

st.set_page_config(
    page_title="EC Bahia SAF 2027 | Scouting Quantitativo CFG",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Institutional Editorial Design System (CFG / Bahia SAF)
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

      html, body, [class*="css"], .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        background-color: #F6F8FB;
        color: #0F172A;
      }

      /* Clean Streamlit chrome while keeping sidebar toggle accessible */
      #MainMenu { visibility: hidden; }
      footer { visibility: hidden; }
      header[data-testid="stHeader"] {
        background-color: rgba(246, 248, 251, 0.85);
        backdrop-filter: blur(6px);
      }

      .block-container {
        padding-top: 2.75rem;
        padding-bottom: 2.5rem;
        max-width: 1440px;
      }

      /* Sidebar Calibration Panel */
      section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #E2E8F0;
      }
      section[data-testid="stSidebar"] .block-container {
        padding-top: 1.25rem;
      }
      .sidebar-kicker {
        font-size: 0.6875rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #64748B;
        margin: 0.25rem 0 0.65rem 0;
        padding-bottom: 0.4rem;
        border-bottom: 1px solid #E2E8F0;
      }
      .weight-chips {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        margin: 0.35rem 0 0.75rem 0;
      }
      .weight-chip {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.72rem;
        font-weight: 600;
        color: #0033A0;
        background: #EFF4FF;
        border: 1px solid #C7D7FE;
        border-radius: 4px;
        padding: 3px 7px;
        font-variant-numeric: tabular-nums;
      }

      /* Institutional 2-column Header */
      .cfg-header {
        background: linear-gradient(125deg, #071A40 0%, #00287A 62%, #0033A0 100%);
        color: #FFFFFF;
        padding: 20px 26px;
        border-radius: 8px;
        border-bottom: 3px solid #E30613;
        box-shadow: 0 2px 10px rgba(7, 26, 64, 0.10);
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 20px;
        flex-wrap: wrap;
        margin-bottom: 18px;
      }
      .cfg-header-left { flex: 1 1 520px; }
      .cfg-kicker {
        font-size: 0.6875rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.10em;
        color: #93C5FD;
        margin-bottom: 4px;
      }
      .cfg-title {
        font-size: 1.48rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #FFFFFF;
        margin: 0;
        line-height: 1.22;
      }
      .cfg-subtitle {
        font-size: 0.875rem;
        color: #DBEAFE;
        margin: 5px 0 0 0;
        font-weight: 400;
      }
      .cfg-pills {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 6px;
      }
      .cfg-pill {
        font-size: 0.75rem;
        font-weight: 500;
        color: #EFF6FF;
        background: rgba(255, 255, 255, 0.10);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 999px;
        padding: 4px 12px;
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }

      /* Corporate Tab Navigation */
      div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: 24px;
        border-bottom: 1px solid #E2E8F0;
        background-color: transparent;
        padding-bottom: 0;
        margin-bottom: 18px;
      }
      div[data-testid="stTabs"] button[data-baseweb="tab"] {
        font-family: 'Inter', sans-serif;
        font-size: 0.875rem;
        font-weight: 600;
        color: #64748B;
        padding: 10px 4px 12px 4px;
        border-bottom: 2.5px solid transparent;
        background-color: transparent;
        letter-spacing: 0.01em;
      }
      div[data-testid="stTabs"] button[data-baseweb="tab"]:hover {
        color: #0F172A;
      }
      div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {
        color: #0033A0;
        font-weight: 700;
        border-bottom: 2.5px solid #0033A0;
      }
      div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
        background-color: #0033A0;
        height: 2.5px;
      }

      /* Custom Editorial KPI Cards */
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #0033A0;
        border-radius: 6px;
        padding: 14px 16px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        height: 100%;
      }
      .kpi-card.accent-red { border-top-color: #E30613; }
      .kpi-card.accent-teal { border-top-color: #0D9488; }
      .kpi-card.accent-amber { border-top-color: #D97706; }
      .kpi-label {
        font-size: 0.6875rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #64748B;
        margin-bottom: 6px;
      }
      .kpi-value {
        font-family: 'JetBrains Mono', 'Inter', monospace;
        font-size: 1.55rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.15;
        font-variant-numeric: tabular-nums;
      }
      .kpi-sub {
        font-size: 0.775rem;
        color: #475569;
        margin-top: 6px;
        font-variant-numeric: tabular-nums;
      }

      /* Editorial Callout */
      .editorial-callout {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 3.5px solid #0033A0;
        border-radius: 6px;
        padding: 12px 16px;
        margin: 14px 0 18px 0;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        font-size: 0.875rem;
        line-height: 1.5;
        color: #334155;
      }
      .editorial-callout strong { color: #0F172A; }

      /* Section Panel Headers */
      .panel-kicker {
        font-size: 0.6875rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: #64748B;
        margin-bottom: 2px;
      }
      .panel-title {
        font-size: 1.02rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 8px 0;
        line-height: 1.3;
      }

      /* Bordered Containers as Clean White Cards */
      div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0 !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        padding: 14px 16px 10px 16px;
      }

      /* Primary Download Button */
      div[data-testid="stDownloadButton"] button {
        background-color: #0033A0;
        color: #FFFFFF;
        border: 1px solid #0033A0;
        border-radius: 6px;
        font-weight: 600;
        font-size: 0.85rem;
        padding: 0.5rem 1.1rem;
      }
      div[data-testid="stDownloadButton"] button:hover {
        background-color: #071A40;
        border-color: #071A40;
        color: #FFFFFF;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_kpi_card(label: str, value: str, sub: str = "", accent: str = "blue") -> None:
    """Render a clean editorial KPI card with tabular numerals."""
    cls = {
        "blue": "kpi-card",
        "red": "kpi-card accent-red",
        "teal": "kpi-card accent-teal",
        "amber": "kpi-card accent-amber",
    }.get(accent, "kpi-card")
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="{cls}">
          <div class="kpi-label">{label}</div>
          <div class="kpi-value">{value}</div>
          {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_panel_header(kicker: str, title: str) -> None:
    """Render an insight-oriented editorial section header."""
    st.markdown(
        f"""
        <div class="panel-kicker">{kicker}</div>
        <div class="panel-title">{title}</div>
        """,
        unsafe_allow_html=True,
    )


HOVER_STYLE = dict(
    bgcolor="#FFFFFF",
    bordercolor="#CBD5E1",
    font=dict(family=FONT_UI, size=12, color=SLATE_900),
)


@st.cache_data
def load_data() -> tuple[dict, dict, pd.DataFrame, pd.DataFrame]:
    on_off = json.loads((PROCESSED_DIR / "on_off_results.json").read_text(encoding="utf-8"))
    meta = json.loads((PROCESSED_DIR / "tactical_clustering_meta.json").read_text(encoding="utf-8"))
    shortlist = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")
    matches = pd.read_parquet(PROCESSED_DIR / "bahia_matches_2026.parquet")
    return on_off, meta, shortlist, matches


on_off, meta, df_all, df_matches = load_data()

# Institutional Header
st.markdown(
    """
    <div class="cfg-header">
      <div class="cfg-header-left">
        <div class="cfg-kicker">EC Bahia SAF &bull; Scouting Quantitativo &amp; Modelo CFG</div>
        <h1 class="cfg-title">Sucessão Pós-Éverton Ribeiro &mdash; Janela 2027</h1>
        <p class="cfg-subtitle">Diagnóstico posicional On/Off (Brasileirão 2026) e matriz de recrutamento sub-25 orientada a gestão de ativos</p>
      </div>
      <div class="cfg-pills">
        <div class="cfg-pill">Temporada 2026 &bull; 38 Rodadas (5º Lugar, 60 pts)</div>
        <div class="cfg-pill">Pool Opta: 642 Meias &bull; 171 Alvos Sub-26</div>
        <div class="cfg-pill">Fontes: FotMob (Opta) &bull; Transfermarkt &bull; CBF</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar Calibration Panel (always available, controls Tab 3 simulator)
with st.sidebar:
    st.markdown('<div class="sidebar-kicker">Calibração de Pesos CFG</div>', unsafe_allow_html=True)
    w_sim = st.slider("Similaridade Tática", 0.0, 1.0, 0.50, 0.05)
    w_age = st.slider("Curva Etária (Revenda)", 0.0, 1.0, 0.25, 0.05)
    w_cost = st.slider("Custo & Alavancagem Contratual", 0.0, 1.0, 0.25, 0.05)

    w_total = w_sim + w_age + w_cost
    if w_total > 0:
        ns, na, nc = (w_sim / w_total) * 100, (w_age / w_total) * 100, (w_cost / w_total) * 100
    else:
        ns, na, nc = 50.0, 25.0, 25.0
    st.markdown(
        f"""
        <div class="weight-chips">
          <span class="weight-chip">Sim {ns:.0f}%</span>
          <span class="weight-chip">Idade {na:.0f}%</span>
          <span class="weight-chip">Custo {nc:.0f}%</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("Pesos normalizados automaticamente para 100% no Simulador da aba 03.")

    st.markdown('<div class="sidebar-kicker" style="margin-top: 1.1rem;">Filtros de Mercado</div>', unsafe_allow_html=True)
    max_age = st.slider("Idade máxima (Prateleiras Sub-26)", 19, 26, 26)
    max_mv = st.slider("Valor de Mercado máximo (€M)", 0.5, 12.0, 10.0, 0.5)
    min_mins = st.slider("Minutagem mínima em 2026", 600, 2000, 600, 100)
    only_expiring = st.checkbox("Apenas contratos expirando (<= 12 meses)", value=False)
    only_cfg = st.checkbox("Apenas Rede CFG (ex.: Club Bolívar)", value=False)

tab1, tab2, tab3 = st.tabs(
    [
        "01  Impacto On/Off 2026",
        "02  Mapa Tático & Radar",
        "03  Simulador de Shortlist CFG",
    ]
)

# ==============================================================================
# TAB 1: IMPACTO ON/OFF 2026
# ==============================================================================
with tab1:
    er_raw = on_off["raw"]["stint_raw"]["everton_on"]
    er_rapm = on_off["rapm"]["players"]["everton_on"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Campanha Bahia 2026", "5º Lugar", "60 pts • 16V-12E-10D • Libertadores", accent="blue")
    with c2:
        render_kpi_card(
            "Minutos Éverton Ribeiro",
            f"{er_raw['mins_on']} min",
            "27 jogos (12 titular) • 38% dos min",
            accent="red",
        )
    with c3:
        render_kpi_card(
            "Saldo xG/90 Bruto (On vs Off)",
            f"{er_raw['xg_net_diff']:+.2f}",
            f"On: {er_raw['xg_net_on']:+.2f} | Off: {er_raw['xg_net_off']:+.2f}",
            accent="blue",
        )
    with c4:
        render_kpi_card(
            "RAPM Ajustado xGD/90",
            f"{er_rapm['xg_net_90']['point']:+.2f}",
            f"IC 95%: [{er_rapm['xg_net_90']['ci_95_low']:+.2f}; {er_rapm['xg_net_90']['ci_95_high']:+.2f}]",
            accent="teal",
        )

    st.markdown(
        """
        <div class="editorial-callout">
          <strong>Leitura Estatística Honesta (Bootstrap em Bloco por Partida, N=1.500):</strong>
          Todos os intervalos de confiança de 95% cruzam o zero. Não houve colapso coletivo sem Éverton Ribeiro em 2026
          (o clube jogou 62% da campanha sem ele e terminou no G-5), mas o aumento consistente de xGA/90 com ele em campo
          (+0,12 bruto) reforça o racional físico da renovação do setor para 2027.
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_l, col_r = st.columns([1.15, 1.0], gap="medium")
    with col_l:
        with st.container(border=True):
            render_panel_header(
                "Módulo A • Regressão Ridge (RAPM)",
                "Sem colapso coletivo: todos os ICs de 95% cruzam zero",
            )
            metric_choice = st.radio(
                "Métrica alvo (por 90 min):",
                ["xg_net_90", "xg_for_90", "xg_against_90", "high_xg_chances_90"],
                format_func=lambda k: {
                    "xg_net_90": "Saldo xG/90",
                    "xg_for_90": "xG Criado/90",
                    "xg_against_90": "xG Sofrido/90",
                    "high_xg_chances_90": "Chances High-xG/90",
                }[k],
                horizontal=True,
            )
            rows_f = []
            for _k, pdata in on_off["rapm"]["players"].items():
                m = pdata[metric_choice]
                rows_f.append(
                    {
                        "Jogador": pdata["label"],
                        "Estimativa": m["point"],
                        "IC_low": m["ci_95_low"],
                        "IC_high": m["ci_95_high"],
                        "Prob_Pos": m["prob_positive"],
                    }
                )
            fdf = pd.DataFrame(rows_f)
            fig_f = go.Figure()
            fig_f.add_vline(x=0, line_dash="dash", line_color=BAHIA_RED, line_width=1.5)
            fig_f.add_trace(
                go.Scatter(
                    x=fdf["Estimativa"],
                    y=fdf["Jogador"],
                    mode="markers",
                    marker=dict(size=11, color=BAHIA_BLUE, line=dict(color="#FFFFFF", width=1.5)),
                    error_x=dict(
                        type="data",
                        symmetric=False,
                        array=fdf["IC_high"] - fdf["Estimativa"],
                        arrayminus=fdf["Estimativa"] - fdf["IC_low"],
                        color=BAHIA_BLUE,
                        thickness=2.2,
                        width=5,
                    ),
                    customdata=fdf[["IC_low", "IC_high", "Prob_Pos"]],
                    hovertemplate=(
                        "<b>%{y}</b><br>"
                        "RAPM: %{x:+.3f}/90<br>"
                        "IC 95%: [%{customdata[0]:+.2f}; %{customdata[1]:+.2f}]<br>"
                        "P(&gt;0): %{customdata[2]:.0%}<extra></extra>"
                    ),
                )
            )
            fig_f.update_layout(
                template="plotly_white",
                font=dict(family=FONT_UI, color=SLATE_900, size=12),
                hoverlabel=HOVER_STYLE,
                height=340,
                margin=dict(l=10, r=20, t=12, b=52),
                xaxis=dict(
                    title="Efeito Marginal Ajustado por 90 min (IC 95%)",
                    tickfont=dict(color=SLATE_600, size=11),
                    title_font=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    zerolinecolor="#CBD5E1",
                    automargin=True,
                ),
                yaxis=dict(
                    autorange="reversed",
                    tickfont=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    automargin=True,
                ),
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
            )
            st.plotly_chart(fig_f, width="stretch", theme=None)
            mlc = on_off["raw"]["match_level_creation"]
            st.caption(
                f"Criação por jogo (Éverton >=45 min [n={mlc['n_matches_er_ge45']}] vs <45 min [n={mlc['n_matches_er_lt45']}]): "
                f"Passes-Chave {mlc['key_passes_per_90_ge45']:.2f} vs {mlc['key_passes_per_90_lt45']:.2f} | "
                f"Grandes Chances {mlc['big_chances_ge45']:.2f} vs {mlc['big_chances_lt45']:.2f} | "
                f"Passes Campo Adv. {mlc['opp_half_passes_ge45']:.1f} vs {mlc['opp_half_passes_lt45']:.1f}"
            )

    with col_r:
        with st.container(border=True):
            render_panel_header(
                "Redistribuição Interna • Elenco Bahia 2026",
                "Nestor absorve criação (P90), mas deixa lacuna em progressão (P55)",
            )
            bahia_df = pd.DataFrame(meta["bahia_internal_comparison"])
            bahia_disp = bahia_df[
                [
                    "player_name",
                    "minutes",
                    "archetype",
                    "tactical_similarity_score",
                    "pillar_creation",
                    "pillar_progression",
                    "pillar_defense",
                ]
            ].rename(
                columns={
                    "player_name": "Jogador",
                    "minutes": "Min",
                    "archetype": "Arquétipo GMM",
                    "tactical_similarity_score": "Sim. Éverton",
                    "pillar_creation": "Criação (P)",
                    "pillar_progression": "Progr. (P)",
                    "pillar_defense": "Sem Bola (P)",
                }
            )
            st.dataframe(
                bahia_disp,
                width="stretch",
                hide_index=True,
                height=340,
                column_config={
                    "Jogador": st.column_config.TextColumn("Jogador", width="medium"),
                    "Min": st.column_config.NumberColumn("Min", format="%d"),
                    "Arquétipo GMM": st.column_config.TextColumn("Arquétipo GMM", width="medium"),
                    "Sim. Éverton": st.column_config.ProgressColumn(
                        "Sim. Éverton", format="%.1f", min_value=0, max_value=100
                    ),
                    "Criação (P)": st.column_config.ProgressColumn(
                        "Criação (P)", format="%.0f", min_value=0, max_value=100
                    ),
                    "Progr. (P)": st.column_config.ProgressColumn(
                        "Progr. (P)", format="%.0f", min_value=0, max_value=100
                    ),
                    "Sem Bola (P)": st.column_config.ProgressColumn(
                        "Sem Bola (P)", format="%.0f", min_value=0, max_value=100
                    ),
                },
            )
            st.caption(
                "Base Sub-20: Roger Gabriel (19a, AM, contrato 01/2027) registrou 0 min na Série A 2026 "
                "e David Martins (19a) somou 35 min — confirmando a necessidade de reposição externa."
            )

# ==============================================================================
# TAB 2: MAPA TÁTICO & RADAR COMPARATIVO
# ==============================================================================
with tab2:
    col_map, col_rad = st.columns([1.22, 1.0], gap="medium")

    with col_map:
        with st.container(border=True):
            render_panel_header(
                "Módulo B • UMAP + GMM (k=5 via BIC)",
                "Zapelli, E. Fernández e R. Hernandes orbitam o núcleo de Éverton",
            )
            f_col1, f_col2 = st.columns(2)
            leagues_sel = f_col1.multiselect(
                "Filtrar Ligas:",
                options=sorted(df_all["league_name"].unique()),
                default=sorted(df_all["league_name"].unique()),
            )
            arch_sel = f_col2.multiselect(
                "Filtrar Arquétipos:",
                options=sorted(df_all["archetype"].unique()),
                default=sorted(df_all["archetype"].unique()),
            )

            map_df = df_all[df_all["league_name"].isin(leagues_sel) & df_all["archetype"].isin(arch_sel)].copy()
            fig_u = px.scatter(
                map_df,
                x="umap_1",
                y="umap_2",
                color="archetype",
                size="minutes",
                size_max=14,
                hover_name="player_name",
                hover_data={
                    "team_name": True,
                    "country": True,
                    "age": True,
                    "market_value_eur_m": ":.2f",
                    "tactical_similarity_score": ":.1f",
                    "cfg_recruitment_score": ":.1f",
                    "umap_1": False,
                    "umap_2": False,
                },
                color_discrete_map={
                    "Construtor de Entrelinhas": BAHIA_BLUE,
                    "Meia-Atacante / Finalizador": BAHIA_RED,
                    "Regista / Volante Construtor": TEAL,
                    "Box-to-Box Dinâmico": AMBER,
                    "Volante de Contenção / Pressão": SLATE_500,
                    "Interior de Apoio / Rotação": "#6366F1",
                },
                labels={"umap_1": "UMAP 1", "umap_2": "UMAP 2", "archetype": "Arquétipo"},
                opacity=0.74,
                template="plotly_white",
            )
            er_row = df_all[(df_all["player_id"] == 263937) & (df_all["league_id"] == 268)].iloc[0]
            fig_u.add_trace(
                go.Scatter(
                    x=[er_row["umap_1"]],
                    y=[er_row["umap_2"]],
                    mode="markers",
                    marker=dict(symbol="star", size=17, color=BAHIA_RED, line=dict(color=SLATE_900, width=1.4)),
                    name="Éverton Ribeiro (Alvo)",
                    hovertemplate="<b>Éverton Ribeiro (Referência 2026)</b><extra></extra>",
                )
            )
            fig_u.add_annotation(
                x=float(er_row["umap_1"]),
                y=float(er_row["umap_2"]),
                text="<b>Éverton Ribeiro (Alvo)</b>",
                showarrow=True,
                arrowhead=2,
                arrowsize=0.8,
                arrowcolor=BAHIA_RED,
                ax=-54,
                ay=-30,
                bgcolor="rgba(255, 255, 255, 0.95)",
                bordercolor=BAHIA_RED,
                borderwidth=1,
                borderpad=4,
                font=dict(family=FONT_UI, color=SLATE_900, size=11),
            )
            fig_u.update_layout(
                template="plotly_white",
                font=dict(family=FONT_UI, color=SLATE_900, size=12),
                hoverlabel=HOVER_STYLE,
                height=520,
                margin=dict(l=10, r=10, t=12, b=112),
                xaxis=dict(
                    title="UMAP 1 (Criação & Progressão)",
                    tickfont=dict(color=SLATE_600, size=11),
                    title_font=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    zeroline=False,
                    automargin=True,
                ),
                yaxis=dict(
                    title="UMAP 2 (Volume Defensivo vs Chegada)",
                    tickfont=dict(color=SLATE_600, size=11),
                    title_font=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    zeroline=False,
                    automargin=True,
                ),
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.16,
                    x=0,
                    title_text="",
                    font=dict(family=FONT_UI, color=SLATE_900, size=11),
                ),
            )
            st.plotly_chart(fig_u, width="stretch", theme=None)

    with col_rad:
        with st.container(border=True):
            render_panel_header(
                "DNA Estatístico • Percentis Opta 2026 (0–100)",
                "Sobreposição direta contra Éverton Ribeiro",
            )
            cand_df = (
                df_all[~((df_all["player_id"] == 263937) & (df_all["league_id"] == 268))]
                .sort_values("tactical_similarity_score", ascending=False)
                .copy()
            )
            cand_df["display_label"] = (
                cand_df["player_name"] + " — " + cand_df["team_name"] + " (" + cand_df["country"] + ")"
            )
            if cand_df["display_label"].duplicated().any():
                cand_df["display_label"] = cand_df["display_label"] + " [" + cand_df["league_id"].astype(str) + "]"
            label_to_row = {row["display_label"]: row for _, row in cand_df.iterrows()}
            candidate_options = cand_df["display_label"].tolist()
            default_names = ["Bruno Zapelli", "Esteban Fernández"]
            default_picks = [
                lbl for lbl in candidate_options if any(lbl.startswith(f"{dn} — ") for dn in default_names)
            ][:2]
            picked = st.multiselect(
                "Selecione 1 a 3 atletas para comparar:",
                options=candidate_options,
                default=default_picks,
                max_selections=3,
            )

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
                "Passes-Chave",
                "Grandes Chances",
                "Quebra-Linha",
                "Passes Certos",
                "Dribles",
                "xG/90",
                "Ações Defensivas",
            ]

            fig_r = go.Figure()
            er_vals = [float(er_row[c]) for c in radar_cols]
            fig_r.add_trace(
                go.Scatterpolar(
                    r=er_vals + [er_vals[0]],
                    theta=radar_labels + [radar_labels[0]],
                    fill="toself",
                    name="Éverton Ribeiro (2026)",
                    line=dict(color=BAHIA_RED, dash="dash", width=2.2),
                    fillcolor="rgba(227, 6, 19, 0.10)",
                )
            )
            p_colors = [BAHIA_BLUE, TEAL, AMBER]
            for idx, plabel in enumerate(picked):
                prow = label_to_row[plabel]
                pvals = [float(prow[c]) for c in radar_cols]
                fig_r.add_trace(
                    go.Scatterpolar(
                        r=pvals + [pvals[0]],
                        theta=radar_labels + [radar_labels[0]],
                        fill="toself",
                        name=f"{prow['player_name']} ({prow['team_name']} | Sim {prow['tactical_similarity_score']:.1f})",
                        line=dict(color=p_colors[idx % len(p_colors)], width=2.2),
                        opacity=0.80,
                    )
                )
            fig_r.update_layout(
                template="plotly_white",
                font=dict(family=FONT_UI, color=SLATE_900, size=11),
                hoverlabel=HOVER_STYLE,
                polar=dict(
                    bgcolor="#FFFFFF",
                    radialaxis=dict(
                        visible=True,
                        range=[0, 100],
                        tickvals=[25, 50, 75, 100],
                        tickfont=dict(color=SLATE_500, size=10),
                        gridcolor="#E2E8F0",
                        linecolor="#E2E8F0",
                    ),
                    angularaxis=dict(
                        tickfont=dict(color=SLATE_900, size=11),
                        gridcolor="#E2E8F0",
                        linecolor="#CBD5E1",
                    ),
                ),
                height=520,
                margin=dict(l=98, r=98, t=36, b=120),
                paper_bgcolor="#FFFFFF",
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.16,
                    xanchor="center",
                    x=0.5,
                    font=dict(family=FONT_UI, color=SLATE_900, size=11),
                ),
            )
            st.plotly_chart(fig_r, width="stretch", theme=None)

# ==============================================================================
# TAB 3: SIMULADOR DE SHORTLIST CFG
# ==============================================================================
with tab3:
    sim_df = compute_cfg_scores(df_all, w_similarity=w_sim, w_age=w_age, w_cost=w_cost)

    shelves_active = [
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    ]
    c_f1, c_f2 = st.columns(2)
    shelf_sel = c_f1.multiselect("Prateleiras CFG:", options=shelves_active, default=shelves_active)
    country_sel = c_f2.multiselect(
        "Países / Ligas:",
        options=sorted(sim_df["country"].unique()),
        default=sorted(sim_df["country"].unique()),
    )

    filt = sim_df[
        (sim_df["team_id"] != 7877)
        & (sim_df["cfg_shelf"].isin(shelf_sel))
        & (sim_df["country"].isin(country_sel))
        & (sim_df["minutes"] >= min_mins)
        & (sim_df["age"].fillna(99) <= max_age)
        & (sim_df["market_value_eur_m"].fillna(99) <= max_mv)
    ].copy()
    if only_expiring:
        filt = filt[filt["contract_months_left"].fillna(99) <= 12.5]
    if only_cfg:
        filt = filt[filt["is_cfg_network"] == True]  # noqa: E712

    filt = filt.sort_values("cfg_recruitment_score", ascending=False).reset_index(drop=True)

    m1, m2, m3 = st.columns(3)
    with m1:
        render_kpi_card(
            "Candidatos Filtrados",
            f"{len(filt)}",
            "Sub-26 verificados no Transfermarkt",
            accent="blue",
        )
    with m2:
        top_name = filt.iloc[0]["player_name"] if len(filt) else "—"
        top_sub = (
            f"CFG {filt.iloc[0]['cfg_recruitment_score']:.1f} • {filt.iloc[0]['team_name']}"
            if len(filt)
            else "Ajuste os filtros laterais"
        )
        render_kpi_card("Top 1 Atual", top_name, top_sub, accent="teal")
    with m3:
        avg_mv = filt.head(10)["market_value_eur_m"].mean() if len(filt) else float("nan")
        avg_age = filt.head(10)["age"].mean() if len(filt) else float("nan")
        render_kpi_card(
            "Valor Médio (Top 10)",
            f"€{avg_mv:.2f}M" if pd.notna(avg_mv) else "—",
            f"Idade média: {avg_age:.1f} anos" if pd.notna(avg_age) else "",
            accent="amber",
        )

    st.markdown('<div style="height: 14px;"></div>', unsafe_allow_html=True)

    if len(filt) > 0:
        with st.container(border=True):
            render_panel_header(
                "Módulo C • Matriz Fit-to-Cost CFG",
                "Zona ótima destaca alvos com similaridade >= 75 e avaliação <= €5,0M",
            )
            fig_fc = px.scatter(
                filt,
                x="market_value_eur_m",
                y="tactical_similarity_score",
                color="cfg_shelf",
                size="minutes",
                size_max=17,
                hover_name="player_name",
                hover_data={
                    "team_name": True,
                    "country": True,
                    "age": True,
                    "contract_until": True,
                    "cfg_recruitment_score": ":.1f",
                    "market_value_eur_m": ":.2f",
                },
                color_discrete_map={
                    "Prateleira 1: Titular Pronto (2027)": BAHIA_BLUE,
                    "Prateleira 2: Aposta Sub-23 (Revenda CFG)": TEAL,
                    "Prateleira 3: Oportunidade / Rede CFG": AMBER,
                },
                labels={"cfg_shelf": "Prateleira CFG"},
                template="plotly_white",
            )
            # Optimal CFG Zone shaded rectangle (matches Executive PDF)
            fig_fc.add_shape(
                type="rect",
                x0=0,
                x1=5.0,
                y0=75,
                y1=100,
                fillcolor="rgba(13, 148, 136, 0.06)",
                line=dict(color=TEAL, width=1.2, dash="dash"),
                layer="below",
            )
            fig_fc.add_annotation(
                x=0.15,
                y=97.5,
                text="<b>ZONA ÓTIMA CFG</b> (Sim >= 75 | <= €5,0M)",
                showarrow=False,
                xanchor="left",
                yanchor="top",
                font=dict(family=FONT_UI, size=10.5, color=TEAL),
            )
            fig_fc.update_layout(
                template="plotly_white",
                font=dict(family=FONT_UI, color=SLATE_900, size=12),
                hoverlabel=HOVER_STYLE,
                height=410,
                xaxis=dict(
                    title="Valor de Mercado Transfermarkt (€M)",
                    tickfont=dict(color=SLATE_600, size=11),
                    title_font=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    zeroline=False,
                    automargin=True,
                ),
                yaxis=dict(
                    title="Similaridade Tática a Éverton Ribeiro (0–100)",
                    tickfont=dict(color=SLATE_600, size=11),
                    title_font=dict(color=SLATE_900, size=12),
                    gridcolor=GRID_LIGHT,
                    zeroline=False,
                    automargin=True,
                ),
                legend=dict(
                    title_text="Prateleira CFG",
                    font=dict(family=FONT_UI, color=SLATE_900, size=11),
                ),
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                margin=dict(l=10, r=10, t=12, b=48),
            )
            st.plotly_chart(fig_fc, width="stretch", theme=None)

        st.markdown('<div style="height: 12px;"></div>', unsafe_allow_html=True)

        with st.container(border=True):
            render_panel_header(
                "Shortlist Ranqueada • Top 50",
                "Classificação dinâmica conforme pesos calibrados na barra lateral",
            )
            export_cols = [
                "player_name",
                "team_name",
                "league_name",
                "country",
                "cfg_shelf",
                "is_cfg_network",
                "age",
                "preferred_foot",
                "market_value_eur_m",
                "contract_until",
                "minutes",
                "archetype",
                "tactical_similarity_score",
                "cfg_recruitment_score",
                "xa_per_90",
                "key_passes_per_90",
                "line_breaking_passes_per_90",
                "def_actions_per_90",
            ]
            disp = filt[export_cols].rename(
                columns={
                    "player_name": "Jogador",
                    "team_name": "Clube",
                    "league_name": "Liga",
                    "country": "País",
                    "cfg_shelf": "Prateleira CFG",
                    "is_cfg_network": "Rede CFG",
                    "age": "Idade",
                    "preferred_foot": "Pé",
                    "market_value_eur_m": "Valor (€M)",
                    "contract_until": "Fim Contrato",
                    "minutes": "Min",
                    "archetype": "Arquétipo",
                    "tactical_similarity_score": "Sim. Tática",
                    "cfg_recruitment_score": "CFG Score",
                    "xa_per_90": "xA/90",
                    "key_passes_per_90": "Passes-Chave/90",
                    "line_breaking_passes_per_90": "Quebra-Linha/90",
                    "def_actions_per_90": "Ações Def./90",
                }
            )
            st.dataframe(
                disp.head(50),
                width="stretch",
                hide_index=True,
                column_config={
                    "Jogador": st.column_config.TextColumn("Jogador", width="medium"),
                    "Clube": st.column_config.TextColumn("Clube", width="medium"),
                    "Rede CFG": st.column_config.CheckboxColumn("Rede CFG"),
                    "Idade": st.column_config.NumberColumn("Idade", format="%d"),
                    "Valor (€M)": st.column_config.NumberColumn("Valor (€M)", format="€ %.2fM"),
                    "Min": st.column_config.NumberColumn("Min", format="%d"),
                    "Sim. Tática": st.column_config.ProgressColumn(
                        "Sim. Tática", format="%.1f", min_value=0, max_value=100
                    ),
                    "CFG Score": st.column_config.ProgressColumn(
                        "CFG Score", format="%.1f", min_value=0, max_value=100
                    ),
                    "xA/90": st.column_config.NumberColumn("xA/90", format="%.2f"),
                    "Passes-Chave/90": st.column_config.NumberColumn("Passes-Chave/90", format="%.2f"),
                    "Quebra-Linha/90": st.column_config.NumberColumn("Quebra-Linha/90", format="%.1f"),
                    "Ações Def./90": st.column_config.NumberColumn("Ações Def./90", format="%.1f"),
                },
            )

            csv_bytes = disp.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="Exportar Shortlist Filtrada (CSV)",
                icon=":material/download:",
                data=csv_bytes,
                file_name="bahia_saf_2027_shortlist_cfg.csv",
                mime="text/csv",
            )
    else:
        st.warning("Nenhum candidato atende aos filtros selecionados. Amplie os limites na barra lateral.")
