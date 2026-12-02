import json
import time
from pathlib import Path

import streamlit as st

from app.services import error_message, get_manager, is_demo, operator_allowed, password_required, require_repository
from bank_queue.core.models import PriorityLevel

REFRESH_SECONDS = 5
# In demo mode the panel stops refreshing after this long without interaction, so a
# forgotten tab does not keep querying the database (and keep Neon awake) for hours.
IDLE_MINUTES = 15
HTML_PATH = Path(__file__).resolve().parents[1] / "static" / "panel.html"
QUEUE_KEYS = {PriorityLevel.SUPER: "super", PriorityLevel.PRIORITY: "priority", PriorityLevel.CONVENTIONAL: "conventional"}


def build_payload(started: bool) -> dict:
    repo = require_repository()
    manager, lock = get_manager()
    with lock:
        manager.sync(keep_cycle=True)
        queues = {
            QUEUE_KEYS[level]: [
                {
                    "ticket": c.ticket,
                    "name": c.name,
                    "priority": int(c.priority),
                    "reason": c.reason,
                    "arrived_at": c.arrived_at.isoformat(),
                }
                for c in manager.queue(level)
            ]
            for level in PriorityLevel
        }
        next_turn = manager.next_turn()

    stats = repo.stats()
    last = repo.latest_call()
    current = None
    if last:
        current = {
            "ticket": last.ticket,
            "name": last.customer_name,
            "reason": last.reason,
            "priority": int(last.priority),
            "counter": last.counter,
            "called_at": last.called_at.isoformat(),
            "status": last.customer_status.value,
        }

    # No clock time in the payload: if nothing changed the HTML is identical and the iframe is not reloaded.
    return {
        "started": started,
        "waiting": sum(stats.waiting.values()),
        "calls": stats.total_calls,
        "average_wait_ms": stats.average_wait_seconds * 1000 if stats.average_wait_seconds is not None else None,
        "current": current,
        "queues": queues,
        "next_turn": QUEUE_KEYS[next_turn] if next_turn is not None else None,
    }


def render_html(payload: dict | None) -> str:
    html = HTML_PATH.read_text(encoding="utf-8")
    # "</" escaped so a name coming from the database cannot close the <script> tag.
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return html.replace("const DATA = null;", f"const DATA = {data};", 1)


def mark_activity() -> None:
    st.session_state.last_activity = time.monotonic()


def resume() -> None:
    st.session_state.paused = False
    mark_activity()


def call_next(counter: int) -> None:
    resume()
    if not operator_allowed():
        st.session_state.notice = ("error", "Digite a senha do operador na barra lateral.")
        return
    manager, lock = get_manager()
    try:
        with lock:
            manager.sync(keep_cycle=True)
            customer = manager.call_next(counter)
    except Exception as e:
        st.session_state.notice = ("error", error_message(e))
        return
    if customer is None:
        st.session_state.notice = ("info", "Ninguém aguardando. Gere clientes de demonstração na página Banco de dados.")
    else:
        st.session_state.notice = ("success", f"Guichê {counter} chamou {customer.name}.")


def finish(counter: int) -> None:
    resume()
    if not operator_allowed():
        st.session_state.notice = ("error", "Digite a senha do operador na barra lateral.")
        return
    try:
        require_repository().finish_service(counter)
        st.session_state.notice = ("success", f"Guichê {counter} finalizou o atendimento.")
    except Exception as e:
        st.session_state.notice = ("error", error_message(e))


def render_panel() -> None:
    try:
        payload = build_payload(st.session_state.started)
    except Exception as e:
        payload = None  # the HTML shows "Banco desconectado"
        st.error(error_message(e))
    st.iframe(render_html(payload), height=1060)


@st.fragment(run_every=REFRESH_SECONDS)
def live_panel() -> None:
    idle = time.monotonic() - st.session_state.get("last_activity", 0)
    if is_demo() and idle > IDLE_MINUTES * 60:
        st.session_state.paused = True
        st.rerun()  # full rerun: the page switches to the paused view below
    render_panel()


require_repository()
st.session_state.setdefault("started", False)
st.session_state.setdefault("paused", False)
if not st.session_state.paused:
    mark_activity()  # every full rerun comes from the visitor (page load, click)
started = st.session_state.started
enabled = started and operator_allowed()

with st.container(border=True):
    c_start, c_counter, c_call, c_finish = st.columns([2, 1, 2, 2], vertical_alignment="bottom")
    with c_start:
        if st.button("Atendimento iniciado" if started else "Iniciar atendimento", icon=":material/play_arrow:",
                     disabled=started, width="stretch"):
            st.session_state.started = True
            resume()
            st.rerun()
    with c_counter:
        counter = st.number_input("Guichê", min_value=1, max_value=99, value=1, step=1)
    with c_call:
        st.button("Chamar próximo", icon=":material/campaign:", type="primary", disabled=not enabled,
                  width="stretch", on_click=call_next, args=(int(counter),))
    with c_finish:
        st.button("Finalizar atendimento", icon=":material/check_circle:", disabled=not enabled,
                  width="stretch", on_click=finish, args=(int(counter),))
    if started and password_required() and not operator_allowed():
        st.caption("Digite a senha do operador na barra lateral para chamar e finalizar.")

if "notice" in st.session_state:
    kind, text = st.session_state.pop("notice")
    getattr(st, kind)(text)

if st.session_state.paused:
    c_text, c_button = st.columns([4, 1], vertical_alignment="center")
    c_text.info(f"Painel pausado depois de {IDLE_MINUTES} minutos sem uso, para não consultar o banco à toa.")
    c_button.button("Retomar", icon=":material/play_arrow:", on_click=resume, width="stretch")
    render_panel()  # last state, without auto-refresh
else:
    live_panel()
