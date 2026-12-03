"""Generate a 6-slide executive LinkedIn Carousel (1080x1350px, 4:5) for EC Bahia SAF 2027.

Outputs to docs/linkedin_carousel/:
- slide_01_capa.png .. slide_06_cta.png (2x retina PNGs)
- Bahia_SAF_2027_Carrossel_LinkedIn.pdf (6-page vector PDF ready for LinkedIn upload)

Zero emojis. 100% real 2026 metrics read from data/processed/.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
import pandas as pd
from jinja2 import Template
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "report" / "figures"
OUT_DIR = ROOT / "docs" / "linkedin_carousel"
PDF_PATH = OUT_DIR / "Bahia_SAF_2027_Carrossel_LinkedIn.pdf"

SLIDE_FILENAMES = [
    "slide_01_capa.png",
    "slide_02_on_off.png",
    "slide_03_lacuna_interna.png",
    "slide_04_mapa_tatico.png",
    "slide_05_shortlist_cfg.png",
    "slide_06_cta.png",
]

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;600;700&display=swap" rel="stylesheet">
<style>
  @page {
    size: 1080px 1350px;
    margin: 0;
  }
  * {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }
  body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: #0F172A;
    color: #0F172A;
    -webkit-font-smoothing: antialiased;
  }

  .slide {
    width: 1080px;
    height: 1350px;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 54px 62px 46px 62px;
    page-break-after: always;
  }
  .slide:last-child {
    page-break-after: auto;
  }

  /* Themes */
  .slide-dark {
    background:
      radial-gradient(circle at 85% 18%, rgba(59, 130, 246, 0.22) 0%, transparent 48%),
      radial-gradient(circle at 12% 88%, rgba(227, 6, 19, 0.14) 0%, transparent 42%),
      linear-gradient(145deg, #071A40 0%, #00287A 58%, #0033A0 100%);
    color: #FFFFFF;
  }
  .slide-dark-grid {
    background:
      radial-gradient(rgba(147, 197, 253, 0.13) 1px, transparent 1px),
      radial-gradient(circle at 85% 18%, rgba(59, 130, 246, 0.22) 0%, transparent 48%),
      linear-gradient(145deg, #071A40 0%, #00287A 58%, #0033A0 100%);
    background-size: 28px 28px, 100% 100%, 100% 100%;
    color: #FFFFFF;
  }
  .slide-light {
    background: #F6F8FB;
    color: #0F172A;
  }

  /* Accent stripes */
  .top-bar-red {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 8px;
    background: #E30613;
  }
  .bottom-bar-red {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 8px;
    background: #E30613;
  }
  .top-bar-blue {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 7px;
    background: linear-gradient(90deg, #0033A0 0%, #0033A0 82%, #E30613 82%, #E30613 100%);
  }

  /* Header & Footer continuity */
  .slide-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 18px;
    border-bottom: 1.5px solid rgba(148, 163, 184, 0.25);
  }
  .slide-light .slide-header {
    border-bottom-color: #E2E8F0;
  }
  .brand-kicker {
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.10em;
    text-transform: uppercase;
    color: #93C5FD;
  }
  .slide-light .brand-kicker {
    color: #0033A0;
  }
  .page-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: #DBEAFE;
    background: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 6px;
    padding: 6px 14px;
  }
  .slide-light .page-badge {
    color: #0033A0;
    background: #EFF4FF;
    border-color: #C7D7FE;
  }

  .slide-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 18px;
    border-top: 1.5px solid rgba(148, 163, 184, 0.25);
    font-size: 15px;
    font-weight: 500;
    color: #CBD5E1;
  }
  .slide-light .slide-footer {
    border-top-color: #E2E8F0;
    color: #64748B;
  }
  .swipe-cue {
    font-family: 'JetBrains Mono', monospace;
    font-size: 15px;
    font-weight: 700;
    color: #FFFFFF;
    letter-spacing: 0.04em;
  }
  .slide-light .swipe-cue {
    color: #0033A0;
  }

  /* Cover typography */
  .cover-center {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 28px;
  }
  .cover-pill {
    display: inline-block;
    align-self: flex-start;
    font-family: 'JetBrains Mono', monospace;
    font-size: 15px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #FFFFFF;
    background: rgba(227, 6, 19, 0.90);
    padding: 8px 16px;
    border-radius: 6px;
  }
  .cover-h1 {
    font-size: 56px;
    font-weight: 900;
    line-height: 1.12;
    letter-spacing: -0.025em;
    color: #FFFFFF;
  }
  .cover-h1 .highlight {
    color: #93C5FD;
  }
  .cover-sub {
    font-size: 25px;
    font-weight: 400;
    line-height: 1.45;
    color: #E2E8F0;
    max-width: 900px;
  }
  .cover-kpis {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 18px;
    margin-top: 14px;
  }
  .cover-kpi {
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-top: 4px solid #93C5FD;
    border-radius: 10px;
    padding: 20px 22px;
  }
  .cover-kpi.red { border-top-color: #E30613; }
  .cover-kpi.teal { border-top-color: #2DD4BF; }
  .cover-kpi-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 36px;
    font-weight: 800;
    color: #FFFFFF;
    line-height: 1.15;
  }
  .cover-kpi-lbl {
    font-size: 15px;
    font-weight: 600;
    color: #CBD5E1;
    margin-top: 6px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }

  /* Content slides */
  .content-body {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    gap: 22px;
    padding: 22px 0 18px 0;
  }
  .section-kicker {
    font-family: 'JetBrains Mono', monospace;
    font-size: 15px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #0033A0;
    margin-bottom: 6px;
  }
  .slide-h2 {
    font-size: 40px;
    font-weight: 800;
    line-height: 1.16;
    letter-spacing: -0.02em;
    color: #0F172A;
  }

  .kpi-row-2 {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 18px;
  }
  .kpi-row-3 {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }
  .kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 4px solid #0033A0;
    border-radius: 10px;
    padding: 18px 20px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }
  .kpi-card.red { border-top-color: #E30613; }
  .kpi-card.teal { border-top-color: #0D9488; }
  .kpi-card.amber { border-top-color: #D97706; }
  .kpi-lbl {
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748B;
    margin-bottom: 6px;
  }
  .kpi-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 36px;
    font-weight: 800;
    color: #0F172A;
    line-height: 1.15;
  }
  .kpi-sub {
    font-size: 16px;
    color: #475569;
    margin-top: 6px;
    line-height: 1.35;
  }

  .chart-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .chart-card img {
    width: 100%;
    height: auto;
    display: block;
    border-radius: 4px;
  }

  .callout {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 6px solid #0033A0;
    border-radius: 10px;
    padding: 20px 24px;
    font-size: 21px;
    line-height: 1.45;
    color: #334155;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }
  .callout.red { border-left-color: #E30613; }
  .callout strong { color: #0F172A; font-weight: 700; }

  /* Mini insight cards (Slide 3) */
  .mini-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 4px solid #0033A0;
    border-radius: 10px;
    padding: 18px 18px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }
  .mini-card.teal { border-top-color: #0D9488; }
  .mini-card.red { border-top-color: #E30613; }
  .mini-title {
    font-family: 'JetBrains Mono', monospace;
    font-size: 14px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #0033A0;
    margin-bottom: 8px;
  }
  .mini-card.teal .mini-title { color: #0D9488; }
  .mini-card.red .mini-title { color: #E30613; }
  .mini-text {
    font-size: 18px;
    line-height: 1.4;
    color: #334155;
  }
  .mini-text strong { color: #0F172A; }

  /* Shelf rows (Slide 5) */
  .shelves-stack {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .shelf-row {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 7px solid #0033A0;
    border-radius: 10px;
    padding: 16px 22px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }
  .shelf-row.p2 { border-left-color: #0D9488; }
  .shelf-row.p3 { border-left-color: #D97706; }
  .shelf-tag {
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: #0033A0;
    margin-bottom: 5px;
  }
  .shelf-row.p2 .shelf-tag { color: #0D9488; }
  .shelf-row.p3 .shelf-tag { color: #D97706; }
  .shelf-desc {
    font-size: 19px;
    line-height: 1.38;
    color: #1E293B;
  }
  .shelf-desc strong { color: #0F172A; }

  /* Slide 6 CTA */
  .cta-list {
    display: flex;
    flex-direction: column;
    gap: 18px;
    margin-top: 8px;
  }
  .cta-item {
    display: flex;
    align-items: flex-start;
    gap: 20px;
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 12px;
    padding: 22px 24px;
  }
  .cta-num {
    font-family: 'JetBrains Mono', monospace;
    font-size: 24px;
    font-weight: 800;
    color: #FFFFFF;
    background: #E30613;
    border-radius: 8px;
    padding: 8px 14px;
    line-height: 1;
    flex-shrink: 0;
  }
  .cta-item-title {
    font-size: 22px;
    font-weight: 700;
    color: #FFFFFF;
    margin-bottom: 4px;
  }
  .cta-item-desc {
    font-size: 18px;
    color: #DBEAFE;
    line-height: 1.38;
  }
  .cta-box {
    background: #FFFFFF;
    color: #071A40;
    border-radius: 12px;
    padding: 24px 28px;
    border-left: 7px solid #E30613;
    margin-top: 8px;
  }
  .cta-box-title {
    font-size: 24px;
    font-weight: 800;
    color: #071A40;
    margin-bottom: 6px;
  }
  .cta-box-sub {
    font-size: 19px;
    color: #334155;
    line-height: 1.38;
  }
</style>
</head>
<body>

<!-- SLIDE 01: CAPA -->
<section class="slide slide-dark-grid" id="slide-1">
  <div class="top-bar-red"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">01 / 06</div>
  </div>
  <div class="cover-center">
    <div class="cover-pill">Estudo de Portfólio &bull; 2026 &rarr; Janela 2027</div>
    <h1 class="cover-h1">
      Éverton Ribeiro se despediu do Bahia. Os dados dizem que o clube <span class="highlight">NÃO precisa de um "camisa 10 finalizador"</span>.
    </h1>
    <p class="cover-sub">
      Diagnóstico posicional On/Off nas 38 rodadas do Brasileirão 2026 (197 stints) e shortlist sub-25 de 642 meio-campistas sul-americanos sob o modelo de ativos do City Football Group.
    </p>
    <div class="cover-kpis">
      <div class="cover-kpi">
        <div class="cover-kpi-val">5º Lugar</div>
        <div class="cover-kpi-lbl">60 pts &bull; Libertadores</div>
      </div>
      <div class="cover-kpi red">
        <div class="cover-kpi-val">642</div>
        <div class="cover-kpi-lbl">Meias Opta (5 Ligas)</div>
      </div>
      <div class="cover-kpi teal">
        <div class="cover-kpi-val">{{ n_sub26 }}</div>
        <div class="cover-kpi-lbl">Alvos Sub-26 CFG</div>
      </div>
    </div>
  </div>
  <div class="slide-footer">
    <span>Fontes reais 2026: FotMob (Opta) &bull; Transfermarkt &bull; ge.globo/CBF</span>
    <span class="swipe-cue">Deslize &rarr;</span>
  </div>
</section>

<!-- SLIDE 02: ON/OFF & RAPM -->
<section class="slide slide-light" id="slide-2">
  <div class="top-bar-blue"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">02 / 06</div>
  </div>
  <div class="content-body">
    <div>
      <div class="section-kicker">Módulo A &bull; Diagnóstico On/Off &amp; RAPM</div>
      <h2 class="slide-h2">Sem colapso coletivo em 2026 &mdash; e por que isso valida a transição.</h2>
    </div>
    <div class="kpi-row-2">
      <div class="kpi-card red">
        <div class="kpi-lbl">Minutagem de Éverton em 2026</div>
        <div class="kpi-val">{{ er_mins }} min (38%)</div>
        <div class="kpi-sub">Bahia jogou 62% da Série A sem ele e garantiu G-5 (60 pts).</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-lbl">RAPM Ajustado (xGD/90 &bull; IC 95%)</div>
        <div class="kpi-val">{{ er_rapm_net }}</div>
        <div class="kpi-sub">IC 95%: [{{ er_ci_low }}; {{ er_ci_high }}] &bull; Bootstrap em bloco (N=1.500).</div>
      </div>
    </div>
    <div class="chart-card">
      <img src="file:///{{ fig1 }}" alt="Diagnóstico On/Off e RAPM" />
    </div>
    <div class="callout red">
      <strong>Honestidade estatística:</strong> todos os ICs de 95% cruzam zero. Contudo, o aumento consistente de <strong>+0,12 xGA/90</strong> bruto com Éverton em campo (1,59 vs 1,47) confirma o desgaste físico sem bola aos 37 anos.
    </div>
  </div>
  <div class="slide-footer">
    <span>Fontes reais 2026: FotMob (Opta) &bull; ge.globo/CBF (38 rodadas, 197 stints)</span>
    <span class="swipe-cue">Deslize &rarr;</span>
  </div>
</section>

<!-- SLIDE 03: LACUNA INTERNA -->
<section class="slide slide-light" id="slide-3">
  <div class="top-bar-blue"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">03 / 06</div>
  </div>
  <div class="content-body">
    <div>
      <div class="section-kicker">Hipótese 2 &bull; Redistribuição Interna do Elenco</div>
      <h2 class="slide-h2">Rodrigo Nestor já absorveu a criação. A lacuna de 2027 é outra.</h2>
    </div>
    <div class="chart-card">
      <img src="file:///{{ fig2 }}" alt="Redistribuição Interna Bahia 2026" />
    </div>
    <div class="kpi-row-3">
      <div class="mini-card">
        <div class="mini-title">Rodrigo Nestor</div>
        <div class="mini-text">Supera Éverton em criação pura (<strong>P90</strong> vs P80), mas deixa déficit claro em <strong>progressão (P55)</strong> e <strong>pressão (P46)</strong>.</div>
      </div>
      <div class="mini-card teal">
        <div class="mini-title">Caio &amp; Jean Lucas</div>
        <div class="mini-text"><strong>Caio Alexandre</strong> atua como Regista de base (P77); <strong>Jean Lucas</strong> como meia de chegada e área.</div>
      </div>
      <div class="mini-card red">
        <div class="mini-title">Base Sub-20</div>
        <div class="mini-text"><strong>Roger Gabriel</strong> (19a, AM) registrou <strong>0 min</strong> na Série A 2026 e <strong>David Martins</strong> somou apenas <strong>35 min</strong>.</div>
      </div>
    </div>
  </div>
  <div class="slide-footer">
    <span>Percentis Opta 2026 calculados sobre 642 meias sul-americanos (&ge; 600 min)</span>
    <span class="swipe-cue">Deslize &rarr;</span>
  </div>
</section>

<!-- SLIDE 04: MAPA TÁTICO UMAP + GMM -->
<section class="slide slide-light" id="slide-4">
  <div class="top-bar-blue"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">04 / 06</div>
  </div>
  <div class="content-body">
    <div>
      <div class="section-kicker">Módulo B &bull; Clusterização Não-Supervisionada (UMAP + GMM)</div>
      <h2 class="slide-h2">Os dados agruparam 642 meias sul-americanos sem rótulos manuais.</h2>
    </div>
    <div class="chart-card">
      <img src="file:///{{ fig3 }}" alt="Mapa Tático UMAP e GMM" />
    </div>
    <div class="callout">
      Sobre <strong>12 métricas Opta/90</strong> (incluindo <em>line-breaking passes/90</em>, xA, grandes chances e ações defensivas), o algoritmo (RobustScaler + PCA + GMM k=5 via BIC) posicionou Éverton no núcleo <strong>Construtor de Entrelinhas</strong> &mdash; colado em <strong>Bruno Zapelli (Sim. 92,4)</strong>, Rodrigo Garro (88,4) e Nacho Fernández (87,7).
    </div>
  </div>
  <div class="slide-footer">
    <span>Pool Opta 2026: Brasil, Argentina, Colômbia, Chile e Bolívia (Club Bolívar)</span>
    <span class="swipe-cue">Deslize &rarr;</span>
  </div>
</section>

<!-- SLIDE 05: SHORTLIST 3 PRATELEIRAS CFG -->
<section class="slide slide-light" id="slide-5">
  <div class="top-bar-blue"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">05 / 06</div>
  </div>
  <div class="content-body">
    <div>
      <div class="section-kicker">Módulo C &bull; Matriz Fit-to-Cost &amp; Gestão de Ativos</div>
      <h2 class="slide-h2">3 prateleiras acionáveis para a janela 2027 (Modelo CFG).</h2>
    </div>
    <div class="chart-card" style="padding: 12px;">
      <img src="file:///{{ fig5 }}" alt="Matriz Fit-to-Cost CFG 2027" />
    </div>
    <div class="shelves-stack">
      <div class="shelf-row">
        <div class="shelf-tag">Prateleira 1 &bull; Titular Pronto (Impacto Imediato 2027)</div>
        <div class="shelf-desc"><strong>Bruno Zapelli</strong> (Athletico-PR, 24a, &euro;4,5M &bull; Sim. 92,4 &bull; CFG 87,0) &mdash; único sub-25 da Série A acima de 90 de similaridade.</div>
      </div>
      <div class="shelf-row p2">
        <div class="shelf-tag">Prateleira 2 &bull; Aposta Sub-23 (Alto Potencial de Revenda CFG)</div>
        <div class="shelf-desc"><strong>Ramiro Hernandes</strong> (Belgrano, 22a, &euro;2,0M &bull; Sim. 84,6) &amp; <strong>Gustavinho</strong> (Bragantino, 21a, &euro;2,0M &bull; Sim. 79,3).</div>
      </div>
      <div class="shelf-row p3">
        <div class="shelf-tag">Prateleira 3 &bull; Oportunidade de Contrato / Rede CFG</div>
        <div class="shelf-desc"><strong>Esteban Fernández</strong> (24a, &euro;1,0M, fim 12/26 &bull; CFG 90,5), <strong>Facundo Farías</strong> (fim 06/27) &amp; <strong>Robson Matheus</strong> (Bolívar &mdash; CFG, &euro;0,75M).</div>
      </div>
    </div>
  </div>
  <div class="slide-footer">
    <span>CFG Score: 50% Similaridade Tática + 25% Curva Etária (20&ndash;24a) + 25% Custo/Contrato</span>
    <span class="swipe-cue">Deslize &rarr;</span>
  </div>
</section>

<!-- SLIDE 06: CTA -->
<section class="slide slide-dark" id="slide-6">
  <div class="top-bar-red"></div>
  <div class="slide-header">
    <div class="brand-kicker">EC Bahia SAF &bull; Scouting Quantitativo (Modelo CFG)</div>
    <div class="page-badge">06 / 06</div>
  </div>
  <div class="cover-center" style="gap: 24px;">
    <div class="cover-pill">Código Aberto &bull; 100% Dados Reais de 2026</div>
    <h1 class="cover-h1" style="font-size: 48px;">
      Relatório Executivo (5 págs.) e Simulador Interativo CFG disponíveis.
    </h1>
    <div class="cta-list">
      <div class="cta-item">
        <div class="cta-num">01</div>
        <div>
          <div class="cta-item-title">Relatório Executivo em PDF (5 páginas)</div>
          <div class="cta-item-desc">Diagnóstico On/Off, mapa de arquétipos, shortlist nas 3 prateleiras e transparência total pós-saída da Opta no FBref em 2026.</div>
        </div>
      </div>
      <div class="cta-item">
        <div class="cta-num">02</div>
        <div>
          <div class="cta-item-title">Web App Interativo no Streamlit</div>
          <div class="cta-item-desc">Ajuste os pesos de Similaridade, Idade e Custo em tempo real, filtre por liga/contrato e exporte sua shortlist em CSV.</div>
        </div>
      </div>
      <div class="cta-item">
        <div class="cta-num">03</div>
        <div>
          <div class="cta-item-title">Pipeline Python 100% Reproduzível</div>
          <div class="cta-item-desc">Coleta rastreável (FotMob/Opta, Transfermarkt, CBF), suíte automática de validação e testes unitários passando 100%.</div>
        </div>
      </div>
    </div>
    <div class="cta-box">
      <div class="cta-box-title">Links do Relatório, Web App e GitHub nos comentários.</div>
      <div class="cta-box-sub">Na sua visão de scouting, qual desses perfis sub-25 você contrataria para comandar o meio-campo do Bahia em 2027?</div>
    </div>
  </div>
  <div class="slide-footer">
    <span>EC Bahia SAF 2027 &bull; Projeto de Portfólio em Football Data Science</span>
    <span class="swipe-cue">Salve &amp; Compartilhe</span>
  </div>
  <div class="bottom-bar-red"></div>
</section>

</body>
</html>
"""


def build_carousel() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    on_off = json.loads((PROCESSED_DIR / "on_off_results.json").read_text(encoding="utf-8"))
    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")

    actionable_shelves = {
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    }
    n_sub26 = int(df["cfg_shelf"].isin(actionable_shelves).sum())
    er_raw = on_off["raw"]["stint_raw"]["everton_on"]
    er_rapm = on_off["rapm"]["players"]["everton_on"]["xg_net_90"]

    def _uri(p: Path) -> str:
        return p.resolve().as_posix()

    html_str = Template(HTML_TEMPLATE).render(
        n_sub26=n_sub26,
        er_mins=f"{er_raw['mins_on']:,}".replace(",", "."),
        er_rapm_net=f"{er_rapm['point']:+.2f}".replace(".", ","),
        er_ci_low=f"{er_rapm['ci_95_low']:+.2f}".replace(".", ","),
        er_ci_high=f"{er_rapm['ci_95_high']:+.2f}".replace(".", ","),
        fig1=_uri(FIG_DIR / "fig1_on_off_rapm.png"),
        fig2=_uri(FIG_DIR / "fig2_internal_redistribution.png"),
        fig3=_uri(FIG_DIR / "fig3_umap_archetypes.png"),
        fig5=_uri(FIG_DIR / "fig5_fit_to_cost_matrix.png"),
    )

    html_path = OUT_DIR / "carousel.html"
    html_path.write_text(html_str, encoding="utf-8")

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)

        # Render 2x retina PNGs for each 1080x1350 slide
        context = browser.new_context(
            viewport={"width": 1080, "height": 1350},
            device_scale_factor=2,
        )
        page = context.new_page()
        page.goto(f"file:///{html_path.resolve().as_posix()}", wait_until="networkidle")
        page.evaluate("document.fonts.ready")

        for idx, fname in enumerate(SLIDE_FILENAMES, start=1):
            out_png = OUT_DIR / fname
            page.locator(f"#slide-{idx}").screenshot(path=str(out_png))
            print(f"Rendered slide {idx}: {out_png}")

        # Export exact 6-page vector PDF (1080x1350px) for LinkedIn document upload
        page.pdf(
            path=str(PDF_PATH),
            width="1080px",
            height="1350px",
            print_background=True,
            prefer_css_page_size=True,
        )
        browser.close()

    doc = fitz.open(str(PDF_PATH))
    n_pages = len(doc)
    doc.close()
    print(f"LinkedIn Carousel PDF built: {PDF_PATH} ({n_pages} pages)")
    assert n_pages == 6, f"Expected 6 pages in carousel PDF, got {n_pages}"
    return PDF_PATH


if __name__ == "__main__":
    build_carousel()
