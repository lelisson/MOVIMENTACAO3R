# Movimentação 3R — controle de estoque

Painel interativo da **3R Indústria**.

## Como funciona (sem chave Omie no Streamlit)

1. **GitHub Actions** consulta a Omie (somente leitura) com secrets do repositório  
2. Gera `public/dashboard.html` + `public/last_publish.json` e faz commit  
3. **Streamlit Cloud** só exibe esse HTML (busca o arquivo fresco no GitHub)  
4. Botão **Atualizar** dispara o workflow na hora (se `GITHUB_DISPATCH_TOKEN` estiver configurado), com cooldown de 60 min; sem o token, usa ntfy e o próximo ciclo elegível

## Secrets no GitHub (Actions)

Repo → **Settings → Secrets and variables → Actions**:

| Secret | Uso |
|--------|-----|
| `OMIE_3R_APP_KEY` | App Key Omie 3R |
| `OMIE_3R_APP_SECRET` | App Secret Omie 3R |
| `STREAMLIT_APP_URL` | URL do app (anti-sono) |

## Publicar dados

- Automático: o cron roda **4×/dia (a cada 6 h)**; a coleta só acontece se já passaram **6 h** da última publicação
- Forçado: botão **Atualizar** no Streamlit (com `GITHUB_DISPATCH_TOKEN`) dispõe o workflow na hora, com cooldown de **60 min**; sem o token, usa ntfy e o próximo ciclo elegível (mínimo de 6 h). O Actions → Run workflow com `force` também pode forçar imediatamente

## Streamlit Cloud

- Main file: `streamlit_app.py`
- **Não** cadastre chaves Omie no Streamlit. O único token aceito é `GITHUB_DISPATCH_TOKEN`: um PAT fine-grained com permissão apenas de **Actions: write** neste repositório, usado apenas para disparar o workflow `publicar.yml`.
- Para atualização imediata pelo botão, adicione em **Settings → Secrets** do Streamlit:
  `GITHUB_DISPATCH_TOKEN = "seu_token"`
  Sem esse token, o botão usa o canal ntfy (`public/force_channel.txt`) e o pedido é processado no próximo ciclo elegível (mínimo de 6 h).
- O botão tem **cooldown de 60 min** para evitar abuso; é uma sobrescrita manual, não um agendamento. O schedule automático continua 4×/dia, 6 h de intervalo.
- Use expiração curta no PAT (ex.: 90 dias) e rotacione; nunca commite o token.

## Manter ativo

Workflow `Manter painel ativo` visita o app **1×/dia** (`30 14` UTC ≈ 11:30 BR), usando `STREAMLIT_APP_URL`.

## Regras de automação (anti-ToS GitHub)

- Publicação automática: mínimo de **6 h** entre publicações; cron `17 1,7,13,19` UTC (4×/dia); sem auto-chain.
- Manter-ativo: máximo de **1×/dia**; cron `30 14` UTC (≈11:30 BR); preferir UptimeRobot.
- O botão **Atualizar** é uma sobrescrita manual com cooldown de **60 min**; pode publicar antes das 6 h por demanda explícita do usuário. O schedule automático continua respeitando as 6 h.
- Esses limites espelham `limites_github.py` do painel JCA e evitam bloqueio por ToS do GitHub.
- Para manter o piso rígido de 6 h, aumente `MANUAL_FORCE_COOLDOWN_MIN` para 360 em `streamlit_app.py`.

## Regras de negócio

- Entrada CFOP **1901** · Saída CFOP **5902** (NF origem na remessa)  
- CFOP **5124** só financeiro  
- Canceladas: filtro no painel; não entram no saldo  
