"""Entry point: streamlit run streamlit_app.py  (add ?lang=en to the URL for English)"""
import streamlit as st

from app.i18n import language_selector, t
from app.services import DEMO_SIZE, is_demo, password_required

st.set_page_config(page_title=t("app.title"), page_icon="🏦", layout="wide")

# Numbers in the same condensed style as the call panel (Archivo, width 62).
st.html("""<style>
[data-testid="stMetricValue"] { font-variation-settings: 'wdth' 62; font-weight: 800; font-variant-numeric: tabular-nums; }
</style>""")

with st.sidebar:
    language_selector()

pages = st.navigation([
    st.Page("app/pages/home.py", title=t("nav.home"), icon=":material/home:", default=True),
    st.Page("app/pages/panel.py", title=t("nav.panel"), icon=":material/confirmation_number:"),
    st.Page("app/pages/database.py", title=t("nav.database"), icon=":material/database:"),
])

with st.sidebar:
    if password_required():
        st.markdown(f"**{t('sidebar.operator')}**")
        st.text_input(t("sidebar.password"), type="password", key="operator_password",
                      help=t("sidebar.password_help"))
    elif is_demo():
        st.caption(t("sidebar.demo", size=DEMO_SIZE))

pages.run()
