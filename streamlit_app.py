# -*- coding: utf-8 -*-
"""Painel 3R — só exibe o HTML gerado pelo GitHub Actions (sem chaves Omie).

Botão Atualizar → dispatch manual do Actions (se GITHUB_DISPATCH_TOKEN estiver
configurado), com cooldown de 60 min; senão avisa o Actions via ntfy.sh e
espera o próximo ciclo elegível. Sem chaves Omie no Streamlit.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
DASHBOARD = ROOT / "public" / "dashboard.html"
CHANNEL_FILE = ROOT / "public" / "force_channel.txt"
REPO = "lelisson/MOVIMENTACAO3R"
RAW_DASHBOARD = (
    f"https://raw.githubusercontent.com/{REPO}/main/public/dashboard.html"
)
RAW_META = (
    f"https://raw.githubusercontent.com/{REPO}/main/public/last_publish.json"
)
RAW_CHANNEL = (
    f"https://raw.githubusercontent.com/{REPO}/main/public/force_channel.txt"
)
META_FILE = ROOT / "public" / "last_publish.json"
WORKFLOW_FILE = "publicar.yml"
# Sobrescrita manual do botão: 60 min evita abuso. Use 360 para piso rígido de 6 h.
MANUAL_FORCE_COOLDOWN_MIN = 60

st.set_page_config(
    page_title="Estoque · 3R Indústria",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      html, body, [data-testid="stAppViewContainer"] {
        background: #0a0d14 !important;
      }
      #MainMenu, footer, header {visibility: hidden; height: 0;}
      [data-testid="stHeader"] {display: none;}
      [data-testid="stToolbar"] {display: none;}
      [data-testid="stDecoration"] {display: none;}
      [data-testid="stSidebar"] {display: none !important;}
      .block-container {
        padding: 0 !important;
        margin: 0 !important;
        max-width: 100% !important;
        width: 100% !important;
      }
      div[data-testid="stVerticalBlock"] {gap: 0 !important;}
      iframe {
        border: none !important;
        width: 100% !important;
        min-height: 100vh !important;
      }
      section.main > div {padding-left: 0 !important; padding-right: 0 !important;}
    </style>
    """,
    unsafe_allow_html=True,
)


def _http_text(url: str, *, bust: bool = True, timeout: int = 60) -> str:
    full = f"{url}?t={int(time.time())}" if bust else url
    req = urllib.request.Request(
        full,
        headers={
            "User-Agent": "MOVIMENTACAO3R-streamlit",
            "Cache-Control": "no-cache",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def _http_post(url: str, body: bytes, content_type: str = "text/plain") -> None:
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": "MOVIMENTACAO3R-streamlit",
            "Content-Type": content_type,
            "Title": "force-omie-3r",
            "Priority": "high",
            "Tags": "arrows_counterclockwise",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()


def _meta_published_at() -> str:
    try:
        text = _http_text(RAW_META)
        return str(json.loads(text).get("published_at") or "")
    except Exception:
        return ""


def _last_publish_age_minutes() -> float | None:
    text = ""
    try:
        text = _http_text(RAW_META, timeout=15)
    except Exception:
        try:
            text = META_FILE.read_text(encoding="utf-8")
        except Exception:
            return None
    try:
        data = json.loads(text)
        raw = str(data.get("published_at_utc") or data.get("published_at") or "")
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_min = (
            datetime.now(timezone.utc) - dt.astimezone(timezone.utc)
        ).total_seconds() / 60
        return max(0.0, age_min)
    except Exception:
        return None


def _manual_force_block() -> str | None:
    age = _last_publish_age_minutes()
    if age is None:
        return "Não consegui verificar a última publicação. Tente novamente em instantes."
    remaining = MANUAL_FORCE_COOLDOWN_MIN - int(age)
    if remaining > 0:
        return (
            f"Última publicação há {int(age)} min; "
            f"aguarde {remaining} min para forçar."
        )
    return None


def _dispatch_force() -> tuple[bool, str]:
    try:
        token = st.secrets["GITHUB_DISPATCH_TOKEN"]
    except Exception:
        return False, "GITHUB_DISPATCH_TOKEN não configurado no Streamlit."

    url = (
        f"https://api.github.com/repos/{REPO}/actions/workflows/"
        f"{WORKFLOW_FILE}/dispatches"
    )
    body = json.dumps(
        {"ref": "main", "inputs": {"force": "true"}}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "MOVIMENTACAO3R-streamlit",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
        return True, "Dispatch aceito pelo GitHub."
    except urllib.error.HTTPError as exc:
        return False, f"GitHub recusou o dispatch (HTTP {exc.code})."
    except Exception:
        return False, "Falha ao comunicar com o GitHub."


def _force_channel() -> str:
    if CHANNEL_FILE.exists():
        ch = CHANNEL_FILE.read_text(encoding="utf-8").strip()
        if ch:
            return ch
    try:
        return _http_text(RAW_CHANNEL).strip()
    except Exception:
        return ""


def _load_html() -> str:
    try:
        html = _http_text(RAW_DASHBOARD)
        if html and len(html) > 1000 and "<html" in html.lower():
            return html
    except Exception:
        pass
    if DASHBOARD.exists():
        return DASHBOARD.read_text(encoding="utf-8")
    return ""


def _wait_new_publish(
    before: str, status, started_at: float, timeout_s: int = 120
) -> bool:
    # aguarda até timeout_s para o last_publish.json mudar
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        elapsed = int(time.time() - started_at)
        status.update(
            label=f"Coletando Omie… aguardando publicação ({elapsed}s)",
            state="running",
        )
        now = _meta_published_at()
        if now and now != before:
            status.update(label="Dados atualizados.", state="complete")
            return True
        time.sleep(8)
    status.update(
        label="Ainda não saiu publicação nova. O Actions pode levar alguns minutos; atualize a página para conferir.",
        state="error",
    )
    return False


def _force_refresh() -> None:
    blocked = _manual_force_block()
    if blocked:
        st.error(blocked)
        if st.button("Voltar ao painel"):
            st.query_params.clear()
            st.rerun()
        return

    before = _meta_published_at()
    started = time.time()
    status = st.status("Disparando atualização forçada na Omie…", expanded=True)

    try:
        token = st.secrets["GITHUB_DISPATCH_TOKEN"]
    except Exception:
        token = None

    if token:
        ok_dispatch, msg = _dispatch_force()
        if not ok_dispatch:
            status.update(label=msg, state="error")
            status.write(
                "Configure GITHUB_DISPATCH_TOKEN no Streamlit ou use o Actions "
                "manual com `force`."
            )
            if st.button("Voltar ao painel"):
                st.query_params.clear()
                st.rerun()
            return
        status.write("Dispatch aceito. Aguardando a publicação…")
        ok = _wait_new_publish(before, status, started, timeout_s=600)
    else:
        channel = _force_channel()
        if not channel:
            status.update(
                label="Canal de atualização forçada não encontrado.",
                state="error",
            )
            if st.button("Voltar ao painel"):
                st.query_params.clear()
                st.rerun()
            return
        try:
            _http_post(
                f"https://ntfy.sh/{channel}",
                b"force omie atualizar",
            )
            status.write(
                "Pedido ntfy enviado. Sem GITHUB_DISPATCH_TOKEN, a coleta ocorre "
                "no próximo ciclo elegível (mínimo de 6 h)."
            )
        except Exception as exc:  # noqa: BLE001
            status.update(label=f"Falha ao sinalizar force: {exc}", state="error")
            if st.button("Voltar ao painel"):
                st.query_params.clear()
                st.rerun()
            return
        ok = _wait_new_publish(before, status, started, timeout_s=120)

    st.query_params.clear()
    if ok:
        try:
            st.cache_data.clear()
        except Exception:
            pass
        time.sleep(1)
        st.rerun()
    elif st.button("Voltar ao painel"):
        st.rerun()


def main() -> None:
    if st.query_params.get("force_refresh"):
        _force_refresh()
        return

    if st.query_params.get("refresh"):
        st.query_params.clear()
        st.rerun()

    html = _load_html()
    if not html:
        st.markdown(
            """
            <div style="max-width:720px;margin:48px auto;padding:28px 32px;background:#111622;
                        border:1px solid #1e2636;border-radius:12px;color:#e7ecf5;font-family:system-ui,sans-serif">
              <h2 style="margin:0 0 12px;font-size:20px">Painel ainda não publicado</h2>
              <p style="margin:0;color:#9ba7ba;line-height:1.5">
                Os dados vêm de <code>public/dashboard.html</code>, gerado pelo GitHub Actions.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    components.html(html, height=1400, scrolling=True)


if __name__ == "__main__":
    main()
