# Movimentação 3R — controle de estoque

Painel interativo da **3R Indústria**.

## Como funciona (sem chave Omie no Streamlit)

1. **GitHub Actions** consulta a Omie (somente leitura) com secrets do repositório  
2. Gera `public/dashboard.html` + `public/last_publish.json` e faz commit  
3. **Streamlit Cloud** só exibe esse HTML (busca o arquivo fresco no GitHub)  
4. Botão **Atualizar** dispara uma solicitação de publicação **forçada**, processada no próximo ciclo elegível (mínimo de 6 h após a última publicação)

## Secrets no GitHub (Actions)

Repo → **Settings → Secrets and variables → Actions**:

| Secret | Uso |
|--------|-----|
| `OMIE_3R_APP_KEY` | App Key Omie 3R |
| `OMIE_3R_APP_SECRET` | App Secret Omie 3R |
| `STREAMLIT_APP_URL` | URL do app (anti-sono) |

## Publicar dados

- Automático: o cron roda **4×/dia (a cada 6 h)**; a coleta só acontece se já passaram **6 h** da última publicação
- Forçado: botão **Atualizar** no painel (ntfy) ou Actions → Run workflow com `force`. O botão entra na fila e é processado no próximo ciclo elegível (mínimo de 6 h após a última publicação); o dispatch manual com `force` pode forzar imediatamente

## Streamlit Cloud

- Main file: `streamlit_app.py`  
- **Não** cadastre chaves Omie (nem PAT) no Streamlit  
- Botão **Atualizar** sinaliza o Actions via canal ntfy (`public/force_channel.txt`); o workflow roda 4×/dia e processa o pedido no próximo ciclo elegível (mínimo de 6 h após a última publicação)

## Manter ativo

Workflow `Manter painel ativo` visita o app **1×/dia** (`30 14` UTC ≈ 11:30 BR), usando `STREAMLIT_APP_URL`.

## Regras de automação (anti-ToS GitHub)

- Publicação: mínimo de **6 h** entre publicações; cron `17 1,7,13,19` UTC (4×/dia); sem auto-chain.
- Manter-ativo: máximo de **1×/dia**; cron `30 14` UTC (≈11:30 BR); preferir UptimeRobot.
- Esses limites espelham `limites_github.py` do painel JCA e evitam bloqueio por ToS do GitHub.
- O botão/ntfy não força fora da janela; só o dispatch manual com `force` ignora a janela.

## Regras de negócio

- Entrada CFOP **1901** · Saída CFOP **5902** (NF origem na remessa)  
- CFOP **5124** só financeiro  
- Canceladas: filtro no painel; não entram no saldo  
