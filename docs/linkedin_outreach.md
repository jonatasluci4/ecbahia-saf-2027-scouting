# Kit de Divulgação & Outreach — EC Bahia SAF 2027 (LinkedIn)

---

## Roteiro de Carrossel LinkedIn (6 Slides — Baseado nos Achados Reais de 2026)

### Slide 1 — Capa (Gancho Executivo)
- **Título:** Éverton Ribeiro se despediu do Bahia. Os dados de 2026 dizem que o clube NÃO precisa de um "camisa 10 finalizador" para 2027.
- **Subtítulo:** Uma análise de *Scouting Quantitativo* (Modelo CFG) sobre as 38 rodadas do Brasileirão 2026 + 642 meio-campistas sul-americanos.
- **Visual:** Identidade limpa `#F8F9FA` + azul Bahia `#0033A0` + filete `#E30613`.

### Slide 2 — O Diagnóstico *On/Off* (Honestidade Estatística)
- **Título:** Sem colapso coletivo em 2026 — e por que isso valida a decisão da diretoria.
- **Dados reais:**
  - Bahia terminou em **5º lugar (60 pts, Libertadores)** jogando **62% do campeonato sem Éverton** (1.315 min em campo, 27J, 12 titular).
  - **Bruto:** 1,46 xGF/90 com ele vs 1,56 fora | **1,59 xGA/90 com ele vs 1,47 fora (+0,12)**.
  - **RAPM Ajustado (Ridge + Bootstrap N=1.500):** -0,36 xGD/90 (IC 95%: -1,32 a +0,51 — cruza zero).
- **Insight:** O modelo mostra que não havia dependência estrutural, mas sim desgaste sem bola aos 37 anos.
- **Visual:** `report/figures/fig1_on_off_rapm.png`.

### Slide 3 — A Lacuna Interna Quantificada (Nestor vs. Éverton)
- **Título:** Rodrigo Nestor já absorveu a criação. A lacuna real de 2027 é outra.
- **Dados reais:**
  - **Rodrigo Nestor (1.948 min):** Percentil **89,9 em Criação** (já supera os **80,1** de Éverton!).
  - **Onde está o déficit?** Progressão/Entrelinhas (**P55,1** vs P72,4) e Pressão sem bola (**P46,2** vs P74,4).
  - **Caio Alexandre** é *Regista* de base (Prog. P77,2); **Jean Lucas** é meia de chegada/finalização.
- **Visual:** `report/figures/fig2_internal_redistribution.png`.

### Slide 4 — Mapa Tático UMAP + GMM (642 Meias Opta em 5 Ligas)
- **Título:** Deixamos os dados agruparem 642 meias sul-americanos — sem rótulos manuais.
- **Dados reais:**
  - 12 métricas Opta/90 (incluindo *line-breaking passes/90*, xA, grandes chances, ações defensivas) → RobustScaler + PCA + GMM (k=5 via BIC) + UMAP.
  - O algoritmo posicionou Éverton no núcleo **Construtor de Entrelinhas** — e quem apareceu colado nele? **Bruno Zapelli (Sim. 92,4)**, Rodrigo Garro (88,4) e Nacho Fernández (87,7).
- **Visual:** `report/figures/fig3_umap_archetypes.png`.

### Slide 5 — A *Shortlist* 2027 nas 3 Prateleiras CFG (Fit-to-Cost)
- **Título:** 3 prateleiras acionáveis para a janela 2027 (gestão de ativos CFG).
- **Dados reais:**
  1. **Titular Pronto:** **Bruno Zapelli** (Athletico-PR, 24a, €4,5M | Sim. 92,4 | CFG 87,0)
  2. **Aposta Sub-23 (Revenda):** **Ramiro Hernandes** (Belgrano, 22a, €2,0M | Sim. 84,6) & **Gustavinho** (Bragantino, 21a, €2,0M | Sim. 79,3)
  3. **Oportunidade de Contrato / Rede CFG:** **Esteban Fernández** (24a, €1,0M, fim 12/26 | CFG 90,5), **Facundo Farías** (24a, €2,5M, fim 06/27) e **Robson Matheus** (Club Bolívar — parceiro CFG, 24a, €0,75M).
- **Visual:** `report/figures/fig5_fit_to_cost_matrix.png`.

### Slide 6 — CTA (Relatório + Web App Interativo)
- **Título:** Código aberto, 100% dados reais de 2026 e simulador interativo no ar.
- **Texto:** "Subi o relatório executivo completo em PDF (5 páginas), todo o código reproduzível em Python e um Web App no Streamlit onde qualquer scout pode ajustar os pesos de Similaridade, Idade e Custo em tempo real. Links no primeiro comentário!"

---

## Templates de Mensagem Direta (Outreach)

### Template 1 — Para Analistas de Desempenho / Scouts (Tom Técnico & Peer-to-Peer)
> Olá [Nome], tudo bem? Acompanho o trabalho de análise/scouting no [Clube/Bahia SAF] e queria compartilhar um estudo técnico que acabei de fechar sobre a sucessão pós-Éverton Ribeiro para 2027.
>
> Usei dados reais da Opta/FotMob + Transfermarkt das 38 rodadas de 2026 (197 *stints* minuto a minuto com Ridge RAPM + bootstrap em bloco) e mapeei 642 meias sul-americanos em 5 ligas (UMAP + GMM + similaridade Cosseno/Mahalanobis). Um achado bem interessante: o Rodrigo Nestor já supera o Éverton em criação pura (P90 vs P80), mas deixa um déficit claro em progressão entre linhas e pressão pós-perda — onde nomes como Bruno Zapelli (24a, €4,5M), Ramiro Hernandes (22a, €2M) e Esteban Fernández (fim de contrato 12/26) aparecem no topo do Fit-to-Cost.
>
> Deixei o relatório executivo (5 páginas) e um simulador Streamlit abertos aqui: [LINK]. Se puder dar um feedback técnico sobre a modelagem, seria uma honra!

### Template 2 — Para Liderança / Diretoria Executiva de Futebol (Tom Executivo & Conciso)
> Olá [Nome], parabéns pela campanha de G-5 e classificação à Libertadores 2026!
>
> Como cientista de dados focado em futebol e gestão orientada a ativos no modelo CFG, desenvolvi um estudo executivo independente sobre a sucessão de Éverton Ribeiro para a janela 2027, usando 100% de dados reais de 2026 (Opta + Transfermarkt + CBF).
>
> O material quantifica o impacto líquido real do camisa 10 (validando com dados a transição do setor), mede exatamente o que o elenco atual absorve internamente e entrega uma *shortlist* sub-25 em 3 prateleiras acionáveis (Titular Pronto, Aposta Sub-23 de Revenda e Oportunidade Contratual/Rede CFG), além de um Web App interativo para simulação de pesos de recrutamento.
>
> Segue o link do relatório executivo (5 min de leitura) e do simulador: [LINK]. Fico à disposição caso faça sentido trocar uma ideia sobre como esse tipo de pipeline pode apoiar o departamento de scouting do Bahia SAF.
