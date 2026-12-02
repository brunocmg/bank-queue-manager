import streamlit as st

from app.i18n import level_law, level_name, t
from app.services import error_message, require_repository
from bank_queue.core.models import PriorityLevel

st.title(t("app.title"))
st.markdown(t("home.intro"))

repo = require_repository()
try:
    stats = repo.stats()
except Exception as e:
    st.error(error_message(e))
    st.stop()

st.subheader(t("home.now"))
cols = st.columns(4)
cols[0].metric(t("home.waiting"), sum(stats.waiting.values()))
for col, level in zip(cols[1:], PriorityLevel):
    col.metric(level_name(level), stats.waiting[level])
calls = stats.total_calls
st.caption(t("home.calls_one" if calls == 1 else "home.calls_many", n=calls))

st.subheader(t("home.order"))
rules = {
    PriorityLevel.SUPER: t("home.rule.super"),
    PriorityLevel.PRIORITY: t("home.rule.priority"),
    PriorityLevel.CONVENTIONAL: t("home.rule.conventional"),
}
for col, level in zip(st.columns(3), PriorityLevel):
    with col, st.container(border=True):
        st.markdown(f"**{int(level) + 1}. {level_name(level)}**")
        st.caption(level_law(level))
        st.write(rules[level])

st.subheader(t("home.start"))
st.page_link("app/pages/panel.py", label=t("home.link.panel"), icon=":material/confirmation_number:")
st.page_link("app/pages/database.py", label=t("home.link.database"), icon=":material/database:")
