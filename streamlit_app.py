"""Entry point: streamlit run streamlit_app.py"""
import streamlit as st

from app.services import DEMO_SIZE, is_demo, password_required

st.set_page_config(page_title="Fila Bancária", page_icon="🏦", layout="wide")

# Numbers in the same condensed style as the call panel (Archivo, width 62).
st.html("""<style>
[data-testid="stMetricValue"] { font-variation-settings: 'wdth' 62; font-weight: 800; font-variant-numeric: tabular-nums; }
</style>""")

pages = st.navigation([
    st.Page("app/pages/home.py", title="Início", icon=":material/home:", default=True),
    st.Page("app/pages/panel.py", title="Painel de atendimento", icon=":material/confirmation_number:"),
    st.Page("app/pages/database.py", title="Banco de dados", icon=":material/database:"),
])

with st.sidebar:
    if password_required():
        st.markdown("**Operador**")
        st.text_input("Senha do operador", type="password", key="operator_password",
                      help="Libera chamar, finalizar e gerenciar os dados.")
    elif is_demo():
        st.caption(f"Modo demonstração: esta fila é só sua. Recarregue a página (F5) para voltar a {DEMO_SIZE} clientes.")

pages.run()
