import streamlit as st

from app.labels import PRIORITY_LABELS
from app.services import error_message, require_repository
from bank_queue.core.models import PriorityLevel

st.title("Fila Bancária")
st.markdown(
    "Organiza o atendimento da agência pelas prioridades legais. Quem tem 80 anos ou mais "
    "é chamado sempre primeiro; entre prioridade padrão e convencional, o sistema chama "
    "**2 prioritários para 1 convencional**, para ninguém ficar esperando para sempre."
)

repo = require_repository()
try:
    stats = repo.stats()
except Exception as e:
    st.error(error_message(e))
    st.stop()

st.subheader("Agora na agência")
cols = st.columns(4)
cols[0].metric("Aguardando", sum(stats.waiting.values()))
for col, level in zip(cols[1:], PriorityLevel):
    col.metric(PRIORITY_LABELS[level][0], stats.waiting[level])
calls = stats.total_calls
st.caption(f"{calls} {'chamada registrada' if calls == 1 else 'chamadas registradas'} nos guichês.")

st.subheader("Ordem de chamada")
descriptions = {
    PriorityLevel.SUPER: "Passa na frente de todos, por ordem de chegada.",
    PriorityLevel.PRIORITY: "Até 2 chamadas seguidas antes de chamar um convencional.",
    PriorityLevel.CONVENTIONAL: "1 chamada a cada ciclo, garantida mesmo com muitos prioritários.",
}
for col, level in zip(st.columns(3), PriorityLevel):
    with col, st.container(border=True):
        name, law = PRIORITY_LABELS[level]
        st.markdown(f"**{int(level) + 1}. {name}**")
        st.caption(law)
        st.write(descriptions[level])

st.subheader("Por onde começar")
st.page_link("app/pages/panel.py", label="Abrir o painel de atendimento", icon=":material/confirmation_number:")
st.page_link("app/pages/database.py", label="Ver e gerenciar os dados de demonstração", icon=":material/database:")
