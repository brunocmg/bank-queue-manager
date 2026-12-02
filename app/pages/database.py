import pandas as pd
import streamlit as st

from app.labels import PRIORITY_LABELS, STATUS_LABELS
from app.services import (
    DEMO_SIZE, MAX_WAITING, error_message, fill_room, is_demo, operator_allowed, require_repository, reset_manager,
)
from bank_queue.core.models import CustomerStatus
from bank_queue.demo.customer_factory import CustomerFactory

TIMEZONE = "America/Sao_Paulo"

st.title("Banco de dados")
st.markdown("Os dados abaixo vêm direto do banco PostgreSQL. Use esta página para preparar uma "
            "demonstração e para recomeçar do zero depois.")
if is_demo():
    st.info(f"Esta fila de demonstração é só sua: outras pessoas não veem nem mudam os seus dados. "
            f"Recarregue a página (F5) para começar de novo com {DEMO_SIZE} clientes.")

repo = require_repository()
allowed = operator_allowed()

if "db_notice" in st.session_state:
    kind, text = st.session_state.pop("db_notice")
    getattr(st, kind)(text)


def generate(amount: int) -> None:
    if not operator_allowed():
        st.session_state.db_notice = ("error", "Digite a senha do operador na barra lateral.")
        return
    try:
        waiting = sum(repo.stats().waiting.values())
        if waiting + amount > MAX_WAITING:
            st.session_state.db_notice = ("warning", f"A fila aceita até {MAX_WAITING} pessoas aguardando. "
                                                     "Chame alguns clientes ou reinicie a demonstração.")
            return
        repo.add_customers(CustomerFactory().create_many(amount))
        st.session_state.db_notice = ("success", f"{amount} clientes de demonstração entraram na fila.")
    except Exception as e:
        st.session_state.db_notice = ("error", error_message(e))


def reset_demo() -> None:
    if not operator_allowed():
        st.session_state.db_notice = ("error", "Digite a senha do operador na barra lateral.")
        return
    try:
        fill_room(repo)
        reset_manager()  # the 2:1 cycle restarts with the queue
        st.session_state.confirm_reset = False
        st.session_state.db_notice = ("success", f"Demonstração reiniciada com {DEMO_SIZE} clientes novos.")
    except Exception as e:
        st.session_state.db_notice = ("error", error_message(e))


try:
    customers = repo.list_customers()
    services = repo.list_services()
except Exception as e:
    st.error(error_message(e))
    st.stop()

cols = st.columns(4)
cols[0].metric("Clientes cadastrados", len(customers))
for col, status in zip(cols[1:], [CustomerStatus.WAITING, CustomerStatus.IN_SERVICE, CustomerStatus.SERVED]):
    col.metric(STATUS_LABELS[status], sum(c.status == status for c in customers))

tab_customers, tab_services, tab_manage = st.tabs(
    [f"Clientes ({len(customers)})", f"Atendimentos ({len(services)})", "Gerenciar dados"]
)


def local_time(values) -> pd.Series:
    return pd.to_datetime(pd.Series(values, dtype="object"), utc=True).dt.tz_convert(TIMEZONE)


date_format = st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")

with tab_customers:
    if not customers:
        st.info("Nenhum cliente no banco. Gere clientes de demonstração na aba Gerenciar dados.")
    else:
        table = pd.DataFrame({
            "Senha": [c.ticket for c in customers],
            "Nome": [c.name for c in customers],
            "CPF": pd.Series([c.cpf or "" for c in customers]).str.replace(r"^\d{3}\.\d{3}", "***.***", regex=True),
            "Prioridade": [PRIORITY_LABELS[c.priority][0] for c in customers],
            "Motivo": [c.reason for c in customers],
            "Situação": [STATUS_LABELS[c.status] for c in customers],
            "Chegada": local_time([c.arrived_at for c in customers]),
        })
        st.dataframe(table, hide_index=True, width="stretch", column_config={"Chegada": date_format})

with tab_services:
    if not services:
        st.info("Nenhum atendimento ainda. Os registros aparecem aqui quando um guichê chama alguém no painel.")
    else:
        table = pd.DataFrame({
            "Cliente": [s.customer_name for s in services],
            "Guichê": [s.counter for s in services],
            "Chamada": local_time([s.called_at for s in services]),
            "Finalizado": local_time([s.finished_at for s in services]),
        })
        st.dataframe(table, hide_index=True, width="stretch",
                     column_config={"Chamada": date_format, "Finalizado": date_format})

with tab_manage:
    if not allowed:
        st.warning("Digite a senha do operador na barra lateral para gerar ou reiniciar os dados.")

    with st.container(border=True):
        st.markdown("**Gerar clientes de demonstração**")
        st.caption("Nomes e CPFs fictícios. Distribuição do projeto: 15% superprioridade, "
                   "35% prioridade padrão e 50% convencional.")
        c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
        amount = c1.number_input("Quantidade", min_value=1, max_value=200, value=20, step=5)
        c2.button(f"Gerar {amount} clientes", icon=":material/person_add:", disabled=not allowed,
                  on_click=generate, args=(int(amount),))

    with st.container(border=True):
        st.markdown("**Reiniciar demonstração**")
        st.caption(f"Apaga os {len(customers)} clientes e os {len(services)} atendimentos e coloca "
                   f"{DEMO_SIZE} clientes novos na fila. Não dá para desfazer.")
        confirmed = st.checkbox("Entendo que os dados atuais serão apagados", key="confirm_reset", disabled=not allowed)
        st.button("Reiniciar demonstração", icon=":material/restart_alt:", type="primary",
                  disabled=not (allowed and confirmed), on_click=reset_demo)
