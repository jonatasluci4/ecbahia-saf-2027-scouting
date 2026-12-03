# EC Bahia SAF 2027 — Sucessão Pós-Éverton Ribeiro (Modelo CFG)

**Impacto Posicional *On/Off* (Brasileirão 2026) & *Shortlist* de Recrutamento Sub-25 Orientada a Gestão de Ativos do City Football Group (CFG)**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-0033A0?logo=python&logoColor=white)](https://python.org)
[![Dados Reais 2026](https://img.shields.io/badge/Dados-100%25%20Reais%202026-0D9488)](#fontes-e-governança-de-dados)
[![Streamlit App](https://img.shields.io/badge/Web%20App-Streamlit-E30613?logo=streamlit&logoColor=white)](app/streamlit_app.py)

---

## Pergunta de Negócio

Com a despedida de **Éverton Ribeiro (37 anos)** ao término da 38ª rodada do Brasileirão 2026 (vitória 2–1 sobre o Atlético-MG, **Bahia 5º lugar com 60 pontos e vaga na Libertadores**), qual foi o impacto líquido real do camisa 10 no funcionamento ofensivo do clube e quais perfis **sub-25** (Série A, ligas sul-americanas e rede CFG) conseguem absorver essa função em 2027 com encaixe tático e potencial de revenda?

---

## Principais Achados Reais (Temporada 2026)

1. **Sem colapso coletivo no *On/Off* (Honestidade Estatística):**
   - Éverton Ribeiro atuou **1.315 minutos** no Brasileirão 2026 (27 jogos, 12 titularidades — 38% da minutagem total).
   - **Bruto:** Com Éverton em campo, o Bahia produziu **1,46 xGF/90** vs **1,56 xGF/90** fora (-0,10) e sofreu **1,59 xGA/90** vs **1,47 xGA/90** fora (+0,12).
   - **RAPM Ajustado (Ridge α=15, bootstrap em bloco por partida N=1.500):** Efeito marginal líquido de **-0,36 xGD/90 [IC 95%: -1,32; +0,51; P>0 = 25%]**. Todos os ICs cruzam zero — o Bahia já operou 62% da campanha sem ele e terminou no G-5. A não renovação aos 37 anos é sustentada pelos dados de desgaste sem bola.
2. **Lacuna Funcional Interna Quantificada:**
   - **Rodrigo Nestor** (1.948 min, Sim. 76,3) já absorve e supera o volume de criação pura (**P89,9** vs P80,1 de Éverton), mas deixa lacuna clara em **progressão/entrelinhas (P55,1 vs P72,4)** e **pressão sem bola (P46,2 vs P74,4)**.
   - **Caio Alexandre** (Sim. 72,2) atua como *Regista* de base (Progressão P77,2; Criação P62,3) e **Jean Lucas** (Sim. 63,3) como *Meia-Atacante / Finalizador* de chegada. Na base, **Roger Gabriel** (19a, AM, contrato 01/2027) não atuou na Série A 2026 (0 min) e **David Martins** (19a) somou 35 min — confirmando a necessidade de reforço externo.
3. ***Shortlist* Acionável 2027 (3 Prateleiras CFG — 642 meias Opta, 95% match Transfermarkt):**
   - **Prateleira 1 — Titular Pronto (2027):** **Bruno Zapelli** (Athletico-PR, 24a, €4,5M, Sim. **92,4**, CFG **87,0**), Facundo Lencioni (Gimnasia Mza, 25a, €3,5M), César Pérez (Defensa y Justicia, 24a, €3,0M).
   - **Prateleira 2 — Aposta Sub-23 (Revenda CFG):** **Ramiro Hernandes** (Belgrano, 22a, €2,0M, Sim. **84,6**, CFG **84,4**), Jeremías Lucco (Defensa y Justicia, 20a, €0,15M), **Gustavinho** (RB Bragantino, 21a, €2,0M, Sim. **79,3**).
   - **Prateleira 3 — Oportunidade de Mercado / Rede CFG:** **Esteban Fernández** (Gimnasia Mza, 24a, €1,0M, contrato **12/2026**, Sim. **85,5**, CFG **90,5**), **Facundo Farías** (San Lorenzo, 24a, €2,5M, contrato **06/2027**, Sim. **83,6**), Jabes Saralegui (Tigre, 23a, €3,0M, contrato **12/2026**) e destaque intragrupo CFG **Robson Matheus** (Club Bolívar, 24a, €0,75M).

---

## Previews das Visualizações (300 DPI)

| Diagnóstico On/Off & RAPM | Redistribuição Interna |
| :---: | :---: |
| ![On/Off RAPM](report/figures/fig1_on_off_rapm.png) | ![Redistribuição Interna](report/figures/fig2_internal_redistribution.png) |

| Mapa de Arquétipos UMAP + GMM | Matriz Fit-to-Cost CFG 2027 |
| :---: | :---: |
| ![Mapa UMAP](report/figures/fig3_umap_archetypes.png) | ![Matriz Fit-to-Cost](report/figures/fig5_fit_to_cost_matrix.png) |

---

## Execução Rápida (2 Comandos)

```bash
# 1. Instalar dependências
pip install -e ".[dev]"

# 2. Iniciar o Web App Interativo de Scouting & Shortlist CFG
streamlit run app/streamlit_app.py
```

Para reproduzir todo o pipeline do zero (coleta → validação → modelagem → gráficos → PDF):

```bash
python -m src.collect.fotmob_bahia
python -m src.collect.ge_globo_validate
python -m src.collect.fotmob_scouting_pool
python -m src.collect.transfermarkt
python -m src.validate_data && python -m pytest -v
python -m src.models.on_off_impact
python -m src.models.tactical_clustering
python -m src.models.cfg_asset_scoring
python -m src.viz.generate_charts
python report/build_pdf.py
```

---

## Arquitetura do Repositório

```text
├── data/
│   ├── raw/                        # JSONs brutos com timestamp (FotMob, Transfermarkt, ge.globo)
│   └── processed/                  # Parquets limpos e resultados dos 3 módulos
├── src/
│   ├── collect/                    # Coletores rastreáveis (fotmob_bahia, ge_globo_validate, fotmob_scouting_pool, transfermarkt)
│   ├── validate_data.py            # Sanity checks obrigatórios (38 jogos, cross-check CBF, minutagem, duplicatas)
│   ├── models/
│   │   ├── on_off_impact.py        # Módulo A: Stints + Ridge RAPM + Bootstrap em bloco (N=1.500)
│   │   ├── tactical_clustering.py  # Módulo B: RobustScaler + PCA/UMAP + GMM (BIC) + Cosseno/Mahalanobis
│   │   └── cfg_asset_scoring.py    # Módulo C: CFG Recruitment Score + 3 Prateleiras Acionáveis
│   └── viz/
│       └── generate_charts.py      # 5 gráficos editoriais em 300 DPI
├── app/
│   └── streamlit_app.py            # Web App interativo (3 abas + sliders de peso + export CSV)
├── report/
│   ├── build_pdf.py                # Compilador HTML→PDF (5 páginas executivas)
│   ├── figures/                    # PNGs 300 DPI
│   └── Bahia_SAF_2027_Sucessao_Everton_Ribeiro.pdf
├── tests/                          # Testes unitários e de sanidade (pytest)
├── docs/
│   └── linkedin_outreach.md        # Roteiro de carrossel (6 slides) + templates de outreach
└── pyproject.toml
```

---

## Fontes e Governança de Dados (Zero Alucinação)

- **FotMob (provedor Opta — 2026):** 38 partidas do Bahia (shotmaps, lineups, substituições minuto a minuto) + 3.155 jogadores em 5 ligas sul-americanas (Brasil, Argentina, Colômbia, Chile e Bolívia/Bolívar).
- **Transfermarkt (dez/2026):** 104 elencos (3.074 atletas) com idade, pé dominante, posição, valor de mercado em euros e fim de contrato (95,0% de match nos 679 meias com ≥600 min).
- **ge.globo / CBF API (2026):** Validação cruzada independente das 38 rodadas (100% de concordância: 60 pts, 16V-12E-10D, 54 GP, 48 GC).
- **Nota metodológica 2026:** O FBref perdeu o feed avançado da Opta em janeiro de 2026 e não foi utilizado. O Sofascore retornou HTTP 403 e não foi contornado. A Liga Uruguaia (*Montevideo City Torque*) usa feed básico (*enet*, 5 métricas) no FotMob e foi excluída da clusterização de 12 dimensões para preservar comparabilidade Opta; o **Club Bolívar** (parceiro CFG) possui cobertura Opta completa e foi integralmente avaliado.

---

## Publicação (GitHub & Streamlit Community Cloud)

1. Crie um repositório no GitHub e faça push do projeto (incluindo `data/processed/` para o app subir instantaneamente sem depender de scraping em tempo de execução).
2. Acesse [share.streamlit.io](https://share.streamlit.io), conecte o repositório, selecione `app/streamlit_app.py` como arquivo principal e clique em **Deploy**.
