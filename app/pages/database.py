import pandas as pd
import streamlit as st

from app.i18n import level_name, reason, status_name, t
from app.services import (
    DEMO_SIZE, MAX_WAITING, error_message, fill_room, is_demo, operator_allowed, require_repository, reset_manager,
)
from bank_queue.core.models import CustomerStatus
from bank_queue.demo.customer_factory import CustomerFactory

TIMEZONE = "America/Sao_Paulo"

st.title(t("nav.database"))
st.markdown(t("db.intro"))
if is_demo():
    st.info(t("db.demo_info", size=DEMO_SIZE))

repo = require_repository()
allowed = operator_allowed()

if "db_notice" in st.session_state:
    kind, text = st.session_state.pop("db_notice")
    getattr(st, kind)(text)


def generate(amount: int) -> None:
    if not operator_allowed():
        st.session_state.db_notice = ("error", t("msg.need_password"))
        return
    try:
        waiting = sum(repo.stats().waiting.values())
        if waiting + amount > MAX_WAITING:
            st.session_state.db_notice = ("warning", t("db.generate.full", max=MAX_WAITING))
            return
        repo.add_customers(CustomerFactory().create_many(amount))
        st.session_state.db_notice = ("success", t("db.generate.done", n=amount))
    except Exception as e:
        st.session_state.db_notice = ("error", error_message(e))


def reset_demo() -> None:
    if not operator_allowed():
        st.session_state.db_notice = ("error", t("msg.need_password"))
        return
    try:
        fill_room(repo)
        reset_manager()  # the 2:1 cycle restarts with the queue
        st.session_state.confirm_reset = False
        st.session_state.db_notice = ("success", t("db.reset.done", size=DEMO_SIZE))
    except Exception as e:
        st.session_state.db_notice = ("error", error_message(e))


try:
    customers = repo.list_customers()
    services = repo.list_services()
except Exception as e:
    st.error(error_message(e))
    st.stop()

cols = st.columns(4)
cols[0].metric(t("db.registered"), len(customers))
for col, status in zip(cols[1:], [CustomerStatus.WAITING, CustomerStatus.IN_SERVICE, CustomerStatus.SERVED]):
    col.metric(status_name(status), sum(c.status == status for c in customers))

tab_customers, tab_services, tab_manage = st.tabs(
    [t("db.tab.customers", n=len(customers)), t("db.tab.services", n=len(services)), t("db.tab.manage")]
)


def local_time(values) -> pd.Series:
    return pd.to_datetime(pd.Series(values, dtype="object"), utc=True).dt.tz_convert(TIMEZONE)


date_format = st.column_config.DatetimeColumn(format=t("db.date_format"))
col = {key: t(f"db.col.{key}") for key in
       ("ticket", "name", "cpf", "priority", "reason", "status", "arrived", "customer", "counter", "called", "finished")}

with tab_customers:
    if not customers:
        st.info(t("db.no_customers"))
    else:
        table = pd.DataFrame({
            col["ticket"]: [c.ticket for c in customers],
            col["name"]: [c.name for c in customers],
            col["cpf"]: pd.Series([c.cpf or "" for c in customers]).str.replace(r"^\d{3}\.\d{3}", "***.***", regex=True),
            col["priority"]: [level_name(c.priority) for c in customers],
            col["reason"]: [reason(c.reason) for c in customers],
            col["status"]: [status_name(c.status) for c in customers],
            col["arrived"]: local_time([c.arrived_at for c in customers]),
        })
        st.dataframe(table, hide_index=True, width="stretch", column_config={col["arrived"]: date_format})

with tab_services:
    if not services:
        st.info(t("db.no_services"))
    else:
        table = pd.DataFrame({
            col["customer"]: [s.customer_name for s in services],
            col["counter"]: [s.counter for s in services],
            col["called"]: local_time([s.called_at for s in services]),
            col["finished"]: local_time([s.finished_at for s in services]),
        })
        st.dataframe(table, hide_index=True, width="stretch",
                     column_config={col["called"]: date_format, col["finished"]: date_format})

with tab_manage:
    if not allowed:
        st.warning(t("db.need_password"))

    with st.container(border=True):
        st.markdown(f"**{t('db.generate.title')}**")
        st.caption(t("db.generate.caption"))
        c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
        amount = c1.number_input(t("db.generate.amount"), min_value=1, max_value=200, value=20, step=5)
        c2.button(t("db.generate.button", n=amount), icon=":material/person_add:", disabled=not allowed,
                  on_click=generate, args=(int(amount),))

    with st.container(border=True):
        st.markdown(f"**{t('db.reset.title')}**")
        st.caption(t("db.reset.caption", customers=len(customers), services=len(services), size=DEMO_SIZE))
        confirmed = st.checkbox(t("db.reset.confirm"), key="confirm_reset", disabled=not allowed)
        st.button(t("db.reset.button"), icon=":material/restart_alt:", type="primary",
                  disabled=not (allowed and confirmed), on_click=reset_demo)
