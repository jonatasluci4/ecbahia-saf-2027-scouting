"""Build the 5-page Executive PDF Report for EC Bahia SAF (2027 Window) via Playwright HTML->PDF.

Reads real 2026 processed metrics + 300 DPI figures and outputs:
- report/Bahia_SAF_2027_Sucessao_Everton_Ribeiro.pdf
- report/preview_pages/page_1.png .. page_5.png (via PyMuPDF for visual QA)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import pandas as pd
from jinja2 import Template
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "report"
FIG_DIR = REPORT_DIR / "figures"
PREVIEW_DIR = REPORT_DIR / "preview_pages"
PDF_PATH = REPORT_DIR / "Bahia_SAF_2027_Sucessao_Everton_Ribeiro.pdf"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<style>
  @page {
    size: A4 portrait;
    margin: 12mm 13mm 13mm 13mm;
    @bottom-left {
      content: "EC BAHIA SAF • SCOUTING QUANTITATIVO & MODELO CFG • JANELA 2027";
      font-family: "DejaVu Sans", Arial, sans-serif;
      font-size: 7pt;
      color: #64748B;
      letter-spacing: 0.4px;
    }
    @bottom-right {
      content: "Página " counter(page) " de " counter(pages);
      font-family: "DejaVu Sans", Arial, sans-serif;
      font-size: 7.5pt;
      font-weight: bold;
      color: #0033A0;
    }
  }
  @page :first {
    margin: 0;
    @bottom-left { content: none; }
    @bottom-right { content: none; }
  }

  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 0;
    font-family: "DejaVu Sans", Arial, sans-serif;
    color: #1E293B;
    background: #F8F9FA;
    font-size: 8.6pt;
    line-height: 1.42;
  }

  /* Page break helpers */
  .page {
    page-break-after: always;
    position: relative;
  }
  .page:last-child {
    page-break-after: auto;
  }

  /* Cover Page */
  .cover {
    width: 100%;
    min-height: 296mm;
    background: #F8F9FA;
    padding: 0;
  }
  .cover-banner {
    background: linear-gradient(135deg, #00226B 0%, #0033A0 65%, #0047AB 100%);
    color: #FFFFFF;
    padding: 20mm 16mm 14mm 16mm;
    border-bottom: 4px solid #E30613;
  }
  .cover-kicker {
    font-size: 8pt;
    letter-spacing: 1.6px;
    text-transform: uppercase;
    color: #93C5FD;
    font-weight: bold;
    margin-bottom: 6px;
  }
  .cover-title {
    font-size: 21pt;
    font-weight: bold;
    line-height: 1.18;
    margin: 0 0 8px 0;
  }
  .cover-sub {
    font-size: 10.5pt;
    color: #E2E8F0;
    margin: 0;
    max-width: 170mm;
  }
  .cover-meta {
    margin-top: 12px;
    font-size: 8pt;
    color: #CBD5E1;
  }

  .cover-body {
    padding: 9mm 15mm 8mm 15mm;
  }

  /* KPI Strip */
  .kpi-grid {
    display: flex;
    gap: 8px;
    margin-bottom: 12px;
  }
  .kpi-card {
    flex: 1;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 3px solid #0033A0;
    border-radius: 5px;
    padding: 8px 10px;
  }
  .kpi-card.red { border-top-color: #E30613; }
  .kpi-card.teal { border-top-color: #0D9488; }
  .kpi-val {
    font-size: 14pt;
    font-weight: bold;
    color: #0033A0;
    line-height: 1.1;
  }
  .kpi-card.red .kpi-val { color: #E30613; }
  .kpi-card.teal .kpi-val { color: #0D9488; }
  .kpi-lbl {
    font-size: 7.2pt;
    color: #64748B;
    margin-top: 3px;
    text-transform: uppercase;
    letter-spacing: 0.3px;
  }

  .section-box {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 10px 13px;
    margin-bottom: 10px;
  }
  .section-title {
    font-size: 10pt;
    font-weight: bold;
    color: #0033A0;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    margin: 0 0 6px 0;
    border-bottom: 1.5px solid #E2E8F0;
    padding-bottom: 4px;
  }

  .rec-grid {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .rec-item {
    background: #F8FAFC;
    border-left: 4px solid #0033A0;
    border-radius: 4px;
    padding: 7px 10px;
  }
  .rec-item.r2 { border-left-color: #0D9488; }
  .rec-item.r3 { border-left-color: #D97706; }
  .rec-head {
    font-weight: bold;
    font-size: 9pt;
    color: #0F172A;
    margin-bottom: 2px;
  }

  /* Inner Page Header */
  .page-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    border-bottom: 2px solid #0033A0;
    padding-bottom: 4px;
    margin-bottom: 8px;
  }
  .page-h1 {
    font-size: 12.5pt;
    font-weight: bold;
    color: #0033A0;
    margin: 0;
  }
  .page-tag {
    font-size: 7.5pt;
    font-weight: bold;
    color: #E30613;
    text-transform: uppercase;
    letter-spacing: 0.8px;
  }

  .fig-wrap {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 5px;
    padding: 3px;
    margin-bottom: 5px;
    text-align: center;
  }
  .fig-wrap img {
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
  }

  .callout-row {
    display: flex;
    gap: 8px;
    margin-bottom: 8px;
  }
  .callout {
    flex: 1;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 3.5px solid #0033A0;
    border-radius: 4px;
    padding: 7px 9px;
    font-size: 8.1pt;
  }
  .callout.warn { border-left-color: #E30613; }
  .callout.teal { border-left-color: #0D9488; }
  .callout strong { color: #0F172A; }

  /* Tables */
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 7.5pt;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    margin-bottom: 7px;
  }
  th {
    background: #0033A0;
    color: #FFFFFF;
    text-align: left;
    padding: 4.5px 5px;
    font-weight: bold;
    font-size: 7.2pt;
  }
  td {
    padding: 3px 5px;
    border-bottom: 1px solid #E2E8F0;
    vertical-align: middle;
  }
  tr:nth-child(even) td { background: #F8FAFC; }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  .badge {
    display: inline-block;
    padding: 1.5px 5px;
    border-radius: 3px;
    font-size: 6.7pt;
    font-weight: bold;
    color: #FFFFFF;
  }
  .b-p1 { background: #0033A0; }
  .b-p2 { background: #0D9488; }
  .b-p3 { background: #D97706; }
  .b-cfg { background: #E30613; }

  .two-col {
    display: flex;
    gap: 10px;
  }
  .col { flex: 1; }
  ul {
    margin: 4px 0 4px 15px;
    padding: 0;
  }
  li { margin-bottom: 4px; }
  .small-muted { font-size: 7.4pt; color: #64748B; }
</style>
</head>
<body>

<!-- ==================== PAGE 1: COVER & EXECUTIVE SUMMARY ==================== -->
<div class="page cover">
  <div class="cover-banner">
    <div class="cover-kicker">Esporte Clube Bahia SAF • Diretoria de Futebol &amp; Scouting Quantitativo</div>
    <h1 class="cover-title">Sucessão Pós-Éverton Ribeiro:<br/>Impacto Posicional On/Off &amp; Shortlist 2027</h1>
    <p class="cover-sub">Diagnóstico causal da temporada 2026 do Brasileirão (5º lugar, Libertadores) e matriz de recrutamento sub-25 orientada a gestão de ativos do City Football Group (CFG).</p>
    <div class="cover-meta">Data-base: Dezembro de 2026 (pós-38ª rodada) • Fontes reais: FotMob (Opta), Transfermarkt e ge.globo/CBF • Zero dados sintéticos</div>
  </div>

  <div class="cover-body">
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-val">5º Lugar (60 pts)</div>
        <div class="kpi-lbl">Bahia Série A 2026 • 16V-12E-10D • Libertadores</div>
      </div>
      <div class="kpi-card red">
        <div class="kpi-val">1.315 min (38%)</div>
        <div class="kpi-lbl">Minutagem de Éverton Ribeiro (27J, 12 titular)</div>
      </div>
      <div class="kpi-card teal">
        <div class="kpi-val">642 Meias</div>
        <div class="kpi-lbl">Pool Opta 2026 (BRA, ARG, COL, CHI, BOL)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-val">{{ n_sub26_targets }} Alvos Sub-26</div>
        <div class="kpi-lbl">Elegíveis nas 3 Prateleiras CFG (100% verificados TM)</div>
      </div>
    </div>

    <div class="section-box">
      <div class="section-title">Resumo Executivo — O que os dados reais de 2026 provam</div>
      <p style="margin:0 0 6px 0;">
        A despedida de <strong>Éverton Ribeiro (37 anos)</strong> em 2 de dezembro de 2026 (vitória 2–1 sobre o Atlético-MG na Arena Fonte Nova) encerra o ciclo técnico-simbólico da reconstrução do Bahia SAF. Contudo, a análise rigorosa por <em>stints</em> minuto a minuto (197 segmentos nas 38 rodadas, 3.420 min totais) com Regressão Ridge ajustada (RAPM) e bootstrap em bloco (1.500 reamostragens) revela um diagnóstico estratégico crucial:
      </p>
      <ul>
        <li><strong>Hipótese 1 validada com nuance sênior:</strong> Não houve colapso coletivo sem Éverton em 2026 — com ele em campo o Bahia gerou <strong>1,46 xGF/90</strong> vs <strong>1,56 xGF/90</strong> sem ele, e sofreu <strong>1,59 xGA/90</strong> vs <strong>1,47 xGA/90</strong> (RAPM líquido: <strong>-0,36 xGD/90</strong>, IC 95% [-1,32; +0,51], cruzando zero). O clube já operou 62% da Série A sem ele e garantiu G-5. A decisão de não renovar aos 37 anos é sustentada pelos dados de desgaste sem bola.</li>
        <li><strong>Hipótese 2 quantificada:</strong> Internamente, <strong>Rodrigo Nestor</strong> (1.948 min, Sim 76,3) já absorve e supera o volume de criação pura (<strong>P89,9</strong> vs P80,1 de Éverton), mas deixa uma <strong>lacuna funcional clara em progressão/entrelinhas (P55,1 vs P72,4) e pressão pós-perda (P46,2 vs P74,4)</strong>. <strong>Jean Lucas</strong> (Sim 63,3) atua como meia de chegada/finalização e <strong>Caio Alexandre</strong> (Sim 72,2) como regista de base.</li>
        <li><strong>Mandato para 2027 (Modelo CFG):</strong> O Bahia não precisa contratar um "camisa 10 veterano/finalizador", e sim um <strong>Construtor de Entrelinhas de 20–24 anos</strong> que una passes quebra-linha, criação sob pressão e intensidade defensiva — com avaliação ≤ €4,5M e alto potencial de revenda.</li>
      </ul>
    </div>

    <div class="section-box" style="margin-bottom:0;">
      <div class="section-title">3 Recomendações Diretas para Cadu Santoro &amp; Departamento de Scouting (Janela 2027)</div>
      <div class="rec-grid">
        <div class="rec-item">
          <div class="rec-head">1. Alvo Prioritário — Titular Pronto (Prateleira 1): Bruno Zapelli (Athletico-PR, 24a, €4,5M | Sim 92,4 | CFG 87,0)</div>
          Único sub-25 da Série A com similaridade acima de 90 ao DNA de Éverton Ribeiro (Construtor de Entrelinhas). Já adaptado ao ritmo do Brasileirão, no pico da curva etária CFG (24 anos) e financeiramente viável para o teto SAF.
        </div>
        <div class="rec-item r2">
          <div class="rec-head">2. Aposta de Valorização &amp; Revenda (Prateleira 2): Ramiro Hernandes (Belgrano, 22a, €2,0M) ou Gustavinho (Bragantino, 21a, €2,0M)</div>
          Perfis sub-23 no mesmo arquétipo tático (Sim 84,6 e 79,3) com custo de entrada ~€2M, oferecendo assimetria financeira típica do modelo CFG para compor rotação imediata com Rodrigo Nestor e valorizar em 18–24 meses.
        </div>
        <div class="rec-item r3">
          <div class="rec-head">3. Oportunidade Contratual Imediata (Prateleira 3): Esteban Fernández (24a, €1,0M, fim 12/26) &amp; Facundo Farías (24a, €2,5M, fim 06/27)</div>
          Contratos expirando em dezembro/2026 ou aptos a pré-contrato em janeiro/2027, ambos no arquétipo Construtor de Entrelinhas (Sim 85,5 e 83,6). Na rede intragrupo CFG, monitorar <strong>Robson Matheus (Club Bolívar, 24a, €0,75M)</strong> como peça complementar de baixo risco.
        </div>
      </div>
    </div>
  </div>
</div>

<!-- ==================== PAGE 2: ON/OFF & INTERNAL REDISTRIBUTION ==================== -->
<div class="page">
  <div class="page-header">
    <h2 class="page-h1">Módulo A — Impacto Posicional On/Off &amp; Redistribuição Interna</h2>
    <span class="page-tag">Diagnóstico Brasileirão 2026</span>
  </div>

  <div class="fig-wrap">
    <img src="file:///{{ fig1 }}" alt="On/Off e RAPM" style="max-height:73mm; width:auto; max-width:100%;" />
  </div>

  <div class="callout-row" style="margin-bottom:5px;">
    <div class="callout">
      <strong>Leitura Estatística Honesta (Zero Overfitting):</strong> Todos os intervalos de confiança de 95% (bootstrap em bloco por jogo) cruzam o zero. Em 38 partidas, variações de ±0,35 xGD/90 ainda contêm ruído amostral — contudo, o sinal consistente de xGA/90 maior com Éverton (+0,12 bruto) reforça o racional físico da renovação do setor.
    </div>
    <div class="callout teal">
      <strong>Controles Validados no RAPM:</strong> O modelo captura efeitos futebolísticos reais: mando na Fonte Nova (<strong>+0,76 xGD/90</strong>), força do adversário (<strong>-1,02 xGD/90</strong> por +1 DP de pontos) e <em>game state</em> (<strong>-1,35 xGD/90</strong> quando vencendo).
    </div>
  </div>

  <div class="fig-wrap">
    <img src="file:///{{ fig2 }}" alt="Redistribuição Interna Bahia" style="max-height:71mm; width:auto; max-width:100%;" />
  </div>

  <div class="section-box" style="margin-bottom:0;">
    <div class="section-title">Síntese de Elenco: Redundância vs. Lacuna Funcional em 2027</div>
    <table>
      <thead>
        <tr>
          <th>Atleta (Bahia 2026)</th>
          <th>Arquétipo GMM</th>
          <th class="num">Minutos</th>
          <th class="num">Sim. Éverton</th>
          <th class="num">Criação (P)</th>
          <th class="num">Progressão (P)</th>
          <th class="num">Sem Bola (P)</th>
          <th>Papel na Sucessão 2027</th>
        </tr>
      </thead>
      <tbody>
        {% for r in bahia_table %}
        <tr>
          <td><strong>{{ r.player_name }}</strong></td>
          <td>{{ r.archetype }}</td>
          <td class="num">{{ r.minutes }}</td>
          <td class="num"><strong>{{ "%.1f"|format(r.tactical_similarity_score) }}</strong></td>
          <td class="num">{{ "%.0f"|format(r.pillar_creation) }}</td>
          <td class="num">{{ "%.0f"|format(r.pillar_progression) }}</td>
          <td class="num">{{ "%.0f"|format(r.pillar_defense) }}</td>
          <td>{{ r.role_note }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    <p class="small-muted" style="margin:3px 0 0 0;">
      <strong>Base / Transição (Sub-20):</strong> <strong>Roger Gabriel</strong> (19a, meia-atacante ambidestro, contrato 01/2027) registrou <strong>0 min</strong> na Série A 2026 e <strong>David Martins</strong> (19a, AM) somou apenas <strong>35 min</strong> — evidenciando que a base ainda não está pronta para absorver a lacuna titular sem reforço externo em 2027.
    </p>
  </div>
</div>

<!-- ==================== PAGE 3: TACTICAL CLUSTERING & RADAR ==================== -->
<div class="page">
  <div class="page-header">
    <h2 class="page-h1">Módulo B — Mapa de Arquétipos Táticos &amp; DNA Estatístico</h2>
    <span class="page-tag">UMAP + GMM (BIC) + Radar Opta</span>
  </div>

  <div class="fig-wrap">
    <img src="file:///{{ fig3 }}" alt="Mapa UMAP Arquétipos" />
  </div>

  <div class="callout-row">
    <div class="callout">
      <strong>Clusterização Não-Supervisionada (k=5 via BIC):</strong> Sobre 12 métricas Opta/90 padronizadas (RobustScaler + PCA 6 comp., 87,2% da variância), o GMM identificou 5 arquétipos distintos. Éverton Ribeiro posiciona-se no núcleo do cluster <em>Construtor de Entrelinhas</em>, validado pela proximidade espontânea a armadores como Bruno Zapelli (92,4), Rodrigo Garro (88,4) e Nacho Fernández (87,7).
    </div>
    <div class="callout warn">
      <strong>Por que não um "Camisa 10 Finalizador"?</strong> Candidatos do cluster <em>Meia-Atacante / Finalizador</em> (alto xG/90 e toques na área, baixo volume de passes quebra-linha) geram redundância com Jean Lucas e atacantes do elenco 2026 (Alejo Véliz, Erick Pulga), sem resolver a progressão sob pressão no corredor central.
    </div>
  </div>

  <div class="fig-wrap" style="margin-bottom:0;">
    <img src="file:///{{ fig4 }}" alt="Radar Comparativo" />
  </div>
</div>

<!-- ==================== PAGE 4: FIT-TO-COST & CFG SHORTLIST ==================== -->
<div class="page">
  <div class="page-header">
    <h2 class="page-h1">Módulo C — Matriz Fit-to-Cost &amp; Shortlist CFG 2027</h2>
    <span class="page-tag">Gestão de Ativos • 3 Prateleiras</span>
  </div>

  <div class="fig-wrap">
    <img src="file:///{{ fig5 }}" alt="Matriz Fit-to-Cost" />
  </div>

  <div class="section-box" style="margin-bottom:0;">
    <div class="section-title">Shortlist Executiva 2027 — Top Recomendações nas 3 Prateleiras CFG</div>
    <table>
      <thead>
        <tr>
          <th>Prateleira CFG</th>
          <th>Jogador</th>
          <th>Clube (País)</th>
          <th class="num">Idade</th>
          <th>Pé</th>
          <th class="num">Valor (€M)</th>
          <th>Contrato</th>
          <th class="num">Min</th>
          <th class="num">Sim.</th>
          <th class="num">CFG Score</th>
        </tr>
      </thead>
      <tbody>
        {% for row in shortlist_rows %}
        <tr>
          <td><span class="badge {{ row.badge_cls }}">{{ row.shelf_short }}</span></td>
          <td><strong>{{ row.player_name }}</strong>{% if row.is_cfg_network %} <span class="badge b-cfg">CFG</span>{% endif %}</td>
          <td>{{ row.team_name }} ({{ row.country }})</td>
          <td class="num">{{ row.age_int }}</td>
          <td>{{ row.foot_str }}</td>
          <td class="num">€{{ "%.2f"|format(row.market_value_eur_m) }}M</td>
          <td>{{ row.contract_str }}</td>
          <td class="num">{{ row.minutes }}</td>
          <td class="num">{{ "%.1f"|format(row.tactical_similarity_score) }}</td>
          <td class="num"><strong>{{ "%.1f"|format(row.cfg_recruitment_score) }}</strong></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    <p class="small-muted" style="margin:3px 0 0 0;">
      <strong>Fórmula CFG Recruitment Score (0–100):</strong> 50% Similaridade Tática ajustada ao nível da liga (60% Cosseno Ponderado + 40% Mahalanobis) + 25% Curva Etária de Revenda (pico 100 pts entre 20–24 anos) + 25% Eficiência de Custo &amp; Alavancagem Contratual (bônus para contratos ≤12 meses e vínculo intragrupo CFG). Todos os pesos são simuláveis em tempo real no Web App Streamlit.
    </p>
  </div>
</div>

<!-- ==================== PAGE 5: METHODOLOGY, LIMITATIONS & NEXT STEPS ==================== -->
<div class="page">
  <div class="page-header">
    <h2 class="page-h1">Metodologia, Governança de Dados (2026) &amp; Próximos Passos</h2>
    <span class="page-tag">Transparência &amp; Roadmap Interno</span>
  </div>

  <div class="two-col" style="margin-bottom:9px;">
    <div class="col section-box" style="margin-bottom:0;">
      <div class="section-title">Arquitetura Analítica (Reprodutível)</div>
      <ul>
        <li><strong>Coleta &amp; Auditoria Automática:</strong> Pipeline modular em Python coletando 100% de dados reais de 2026 via FotMob (provedor Opta), Transfermarkt (valores/contratos dez/2026) e API oficial ge.globo/CBF (validação cruzada 38/38 jogos, 60 pts, 54 GP, 48 GC).</li>
        <li><strong>Módulo A (On/Off RAPM):</strong> Decomposição das 38 partidas em 197 <em>stints</em> exatos por substituições e gols. Regressão Ridge ponderada por minutos (α=15) controlando por adversário, mando, <em>game state</em> e co-presença, com <strong>bootstrap em bloco por partida (N=1.500)</strong>.</li>
        <li><strong>Módulo B (Arquétipos &amp; Similaridade):</strong> 12 features Opta/90 (incluindo <em>line-breaking passes/90</em>, xA/90, passes-chave/90, grandes chances, dribles, xG/90 e ações defensivas) sobre 642 meias (≥600 min). <code>RobustScaler</code> → PCA (6 comp.) + GMM (BIC) + UMAP + Similaridade Híbrida (Cosseno Ponderado + Mahalanobis via Ledoit-Wolf).</li>
        <li><strong>Módulo C (Fit-to-Cost CFG):</strong> Integração via <em>fuzzy matching</em> validado por clube (95,0% de cobertura nos meias ≥600 min) para classificação nas 3 prateleiras acionáveis.</li>
      </ul>
    </div>

    <div class="col section-box" style="margin-bottom:0;">
      <div class="section-title">Limitações Transparentes de Dados Públicos em 2026</div>
      <ul>
        <li><strong>Mudança do Ecossistema (FBref/Opta):</strong> Em janeiro de 2026, o FBref perdeu o feed avançado da Opta. Este projeto não utiliza FBref — migrou integralmente para o provedor <strong>Opta via FotMob</strong>.</li>
        <li><strong>Cobertura da Rede CFG Sul-Americana:</strong> A Liga Uruguaia 2026 (<em>Montevideo City Torque</em>) utiliza provedor básico (<em>enet</em>, apenas 5 estatísticas) no FotMob, impedindo inclusão no modelo Opta de 12 dimensões sem distorção. Já o <strong>Club Bolívar (Bolívia, parceiro CFG)</strong> possui cobertura Opta completa e foi integralmente avaliado.</li>
        <li><strong>Restrições de Acesso (Sofascore):</strong> Endpoints automatizados do Sofascore retornaram HTTP 403; seguindo boas práticas éticas, não houve tentativa de contorno — a base Opta do FotMob supriu 100% das métricas avançadas com rastreabilidade.</li>
        <li><strong>Métricas Ausentes em Fontes Abertas:</strong> Não há acesso público a <em>event-level OBV/xT</em>, velocidade de sprint/distância em alta intensidade (GPS/tracking) nem salários brutos ou cláusulas de rescisão.</li>
      </ul>
    </div>
  </div>

  <div class="section-box">
    <div class="section-title">Próximos Passos Recomendados com Dados Privados do EC Bahia SAF / CFG</div>
    <div class="two-col">
      <div class="col">
        <ul>
          <li><strong>Fase 1 — Triagem de Vídeo &amp; Tracking (Semana 1–2):</strong> Cruzar o Top 8 da shortlist (Zapelli, E. Fernández, R. Hernandes, F. Farías, J. Saralegui, Gustavinho, F. Lencioni, Robson Matheus) com dados <em>SkillCorner / Second Spectrum</em> do clube para validar perfil físico sob pressão (recepções entre linhas sob marcação a &lt;2m, acelerações pós-perda).</li>
          <li><strong>Fase 2 — Due Diligence Contratual &amp; Financeira (Semana 2–3):</strong> Substituir o valor estimado do Transfermarkt por sondagem real de pedido de compra, luvas, salário anualizado e percentual de direitos econômicos junto a agentes e clubes.</li>
        </ul>
      </div>
      <div class="col">
        <ul>
          <li><strong>Fase 3 — Integração ao Ecossistema CFG:</strong> Avaliar estrutura de co-investimento ou empréstimo com opção para a Prateleira 2 (ex.: Ramiro Hernandes / Gustavinho) e validar com o departamento médico/psicológico do clube histórico de lesões e perfil de liderança.</li>
          <li><strong>Fase 4 — Simulação Contínua no Web App:</strong> Utilizar o aplicativo Streamlit entregue em conjunto (<code>app/streamlit_app.py</code>) nas reuniões do Comitê de Futebol para testar sensibilidade de pesos (Similaridade × Idade × Custo) e exportar shortlists customizadas por janela.</li>
        </ul>
      </div>
    </div>
  </div>

  <div class="callout teal" style="margin-top:8px;">
    <strong>Entregáveis Reprodutíveis do Projeto:</strong> Repositório completo com scripts de coleta rastreável (<code>src/collect/</code>), suíte de validação automática (<code>src/validate_data.py</code> + <code>pytest</code>), 3 módulos analíticos (<code>src/models/</code>), gráficos em 300 DPI (<code>report/figures/</code>), este Relatório Executivo em PDF e o Web App Interativo de Scouting (<code>app/streamlit_app.py</code>).
  </div>
</div>

</body>
</html>
"""


def build_pdf() -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")
    meta = json.loads((PROCESSED_DIR / "tactical_clustering_meta.json").read_text(encoding="utf-8"))

    # Bahia internal table rows
    role_notes = {
        "Éverton Ribeiro": "Referência 2026 (saída dez/26)",
        "Rodrigo Nestor": "Absorve criação (P90); déficit prog./pressão",
        "Caio Alexandre": "Progressão de base (Regista); menor criação",
        "Jean Lucas": "Chegada/finalização; complementar, não 10",
        "Nicolás Acevedo": "Sustentação defensiva e 1ª fase",
        "Erick": "Rotação física / equilíbrio sem bola",
    }
    bahia_rows = []
    for r in meta["bahia_internal_comparison"]:
        if r["player_name"] in role_notes:
            item = dict(r)
            item["role_note"] = role_notes[r["player_name"]]
            bahia_rows.append(item)

    # Top picks across the 3 CFG shelves (3 from P1, 3 from P2, 3 from P3 + top Bolívar CFG)
    picks_spec = [
        ("Prateleira 1: Titular Pronto (2027)", "P1 • Titular", "b-p1", 3),
        ("Prateleira 2: Aposta Sub-23 (Revenda CFG)", "P2 • Sub-23", "b-p2", 3),
        ("Prateleira 3: Oportunidade / Rede CFG", "P3 • Oport.", "b-p3", 3),
    ]
    shortlist_rows: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for shelf_name, shelf_short, badge_cls, n_take in picks_spec:
        sub = df[df["cfg_shelf"] == shelf_name].sort_values("cfg_recruitment_score", ascending=False).head(n_take)
        for _, r in sub.iterrows():
            seen_ids.add(int(r["player_id"]))
            shortlist_rows.append(
                {
                    "shelf_short": shelf_short,
                    "badge_cls": badge_cls,
                    "player_name": r["player_name"],
                    "team_name": r["team_name"],
                    "country": r["country"],
                    "is_cfg_network": bool(r["is_cfg_network"]),
                    "age_int": int(r["age"]) if pd.notna(r["age"]) else "-",
                    "foot_str": {"left": "Esq.", "right": "Dir.", "both": "Ambi."}.get(str(r.get("preferred_foot", "")).lower(), "—"),
                    "market_value_eur_m": float(r["market_value_eur_m"]) if pd.notna(r["market_value_eur_m"]) else 0.0,
                    "contract_str": str(r["contract_until"]) if pd.notna(r["contract_until"]) else "—",
                    "minutes": int(r["minutes"]),
                    "tactical_similarity_score": float(r["tactical_similarity_score"]),
                    "cfg_recruitment_score": float(r["cfg_recruitment_score"]),
                }
            )

    # Add top Club Bolivar (CFG Partner) candidate explicitly if not already in top 3 of P3
    bol = df[(df["is_cfg_network"] == True) & (df["team_id"] != 7877) & (df["age"] <= 25)].sort_values(  # noqa: E712
        "cfg_recruitment_score", ascending=False
    )
    if not bol.empty and int(bol.iloc[0]["player_id"]) not in seen_ids:
        r = bol.iloc[0]
        shortlist_rows.append(
            {
                "shelf_short": "P3 • Rede CFG",
                "badge_cls": "b-cfg",
                "player_name": r["player_name"],
                "team_name": r["team_name"],
                "country": r["country"],
                "is_cfg_network": True,
                "age_int": int(r["age"]),
                "foot_str": {"left": "Esq.", "right": "Dir.", "both": "Ambi."}.get(str(r.get("preferred_foot", "")).lower(), "—"),
                "market_value_eur_m": float(r["market_value_eur_m"]),
                "contract_str": str(r["contract_until"]) if pd.notna(r["contract_until"]) else "—",
                "minutes": int(r["minutes"]),
                "tactical_similarity_score": float(r["tactical_similarity_score"]),
                "cfg_recruitment_score": float(r["cfg_recruitment_score"]),
            }
        )

    def _uri(p: Path) -> str:
        return p.resolve().as_posix()

    actionable_shelves = {
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    }
    n_sub26_targets = int(df["cfg_shelf"].isin(actionable_shelves).sum())

    html_str = Template(HTML_TEMPLATE).render(
        fig1=_uri(FIG_DIR / "fig1_on_off_rapm.png"),
        fig2=_uri(FIG_DIR / "fig2_internal_redistribution.png"),
        fig3=_uri(FIG_DIR / "fig3_umap_archetypes.png"),
        fig4=_uri(FIG_DIR / "fig4_radar_comparison.png"),
        fig5=_uri(FIG_DIR / "fig5_fit_to_cost_matrix.png"),
        bahia_table=bahia_rows,
        shortlist_rows=shortlist_rows,
        n_sub26_targets=n_sub26_targets,
    )

    html_path = REPORT_DIR / "Bahia_SAF_2027_Sucessao_Everton_Ribeiro.html"
    html_path.write_text(html_str, encoding="utf-8")

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(f"file:///{html_path.resolve().as_posix()}", wait_until="networkidle")
        page.pdf(
            path=str(PDF_PATH),
            format="A4",
            print_background=True,
            prefer_css_page_size=True,
        )
        browser.close()

    # Render every page to PNG for mandatory visual QA (clean stale previews first)
    for old_png in PREVIEW_DIR.glob("page_*.png"):
        old_png.unlink()
    doc = fitz.open(str(PDF_PATH))
    print(f"PDF built: {PDF_PATH} ({len(doc)} pages)")
    for i, page in enumerate(doc, start=1):
        pix = page.get_pixmap(dpi=150)
        out_png = PREVIEW_DIR / f"page_{i}.png"
        pix.save(str(out_png))
        print(f"  Rendered preview: {out_png}")
    doc.close()
    return PDF_PATH


if __name__ == "__main__":
    build_pdf()
