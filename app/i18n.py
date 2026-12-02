"""Interface text in Portuguese and English.

The language comes from ?lang=pt|en in the URL (so a link can open the app in a given
language and F5 keeps it) and can be switched in the sidebar. Portuguese is the default:
the app is meant for Brazilian bank branches.
"""
from __future__ import annotations

import streamlit as st

from bank_queue.core.models import CustomerStatus, PriorityLevel

LANGUAGES = {"pt": "Português", "en": "English"}
DEFAULT = "pt"

TEXT: dict[str, dict[str, str]] = {
    "pt": {
        # app
        "app.title": "Fila Bancária",
        "nav.home": "Início",
        "nav.panel": "Painel de atendimento",
        "nav.database": "Banco de dados",
        "sidebar.language": "Idioma",
        "sidebar.operator": "Operador",
        "sidebar.password": "Senha do operador",
        "sidebar.password_help": "Libera chamar, finalizar e gerenciar os dados.",
        "sidebar.demo": "Modo demonstração: esta fila é só sua. Recarregue a página (F5) para voltar a {size} clientes.",
        # home
        "home.intro": "Organiza o atendimento da agência pelas prioridades legais. Quem tem 80 anos ou mais "
                      "é chamado sempre primeiro; entre prioridade padrão e convencional, o sistema chama "
                      "**2 prioritários para 1 convencional**, para ninguém ficar esperando para sempre.",
        "home.now": "Agora na agência",
        "home.waiting": "Aguardando",
        "home.calls_one": "{n} chamada registrada nos guichês.",
        "home.calls_many": "{n} chamadas registradas nos guichês.",
        "home.order": "Ordem de chamada",
        "home.rule.super": "Passa na frente de todos, por ordem de chegada.",
        "home.rule.priority": "Até 2 chamadas seguidas antes de chamar um convencional.",
        "home.rule.conventional": "1 chamada a cada ciclo, garantida mesmo com muitos prioritários.",
        "home.start": "Por onde começar",
        "home.link.panel": "Abrir o painel de atendimento",
        "home.link.database": "Ver e gerenciar os dados de demonstração",
        # panel
        "panel.start": "Iniciar atendimento",
        "panel.started": "Atendimento iniciado",
        "panel.counter": "Guichê",
        "panel.call": "Chamar próximo",
        "panel.finish": "Finalizar atendimento",
        "panel.need_password": "Digite a senha do operador na barra lateral para chamar e finalizar.",
        "panel.nobody": "Ninguém aguardando. Gere clientes de demonstração na página Banco de dados.",
        "panel.called": "Guichê {counter} chamou {name}.",
        "panel.finished": "Guichê {counter} finalizou o atendimento.",
        "panel.paused": "Painel pausado depois de {minutes} minutos sem uso, para não consultar o banco à toa.",
        "panel.resume": "Retomar",
        # database page
        "db.intro": "Os dados abaixo vêm direto do banco PostgreSQL. Use esta página para preparar uma "
                    "demonstração e para recomeçar do zero depois.",
        "db.demo_info": "Esta fila de demonstração é só sua: outras pessoas não veem nem mudam os seus dados. "
                        "Recarregue a página (F5) para começar de novo com {size} clientes.",
        "db.registered": "Clientes cadastrados",
        "db.tab.customers": "Clientes ({n})",
        "db.tab.services": "Atendimentos ({n})",
        "db.tab.manage": "Gerenciar dados",
        "db.no_customers": "Nenhum cliente no banco. Gere clientes de demonstração na aba Gerenciar dados.",
        "db.no_services": "Nenhum atendimento ainda. Os registros aparecem aqui quando um guichê chama alguém no painel.",
        "db.col.ticket": "Senha",
        "db.col.name": "Nome",
        "db.col.cpf": "CPF",
        "db.col.priority": "Prioridade",
        "db.col.reason": "Motivo",
        "db.col.status": "Situação",
        "db.col.arrived": "Chegada",
        "db.col.customer": "Cliente",
        "db.col.counter": "Guichê",
        "db.col.called": "Chamada",
        "db.col.finished": "Finalizado",
        "db.date_format": "DD/MM/YYYY HH:mm",
        "db.need_password": "Digite a senha do operador na barra lateral para gerar ou reiniciar os dados.",
        "db.generate.title": "Gerar clientes de demonstração",
        "db.generate.caption": "Nomes e CPFs fictícios. Distribuição do projeto: 15% superprioridade, "
                               "35% prioridade padrão e 50% convencional.",
        "db.generate.amount": "Quantidade",
        "db.generate.button": "Gerar {n} clientes",
        "db.generate.done": "{n} clientes de demonstração entraram na fila.",
        "db.generate.full": "A fila aceita até {max} pessoas aguardando. Chame alguns clientes ou reinicie a demonstração.",
        "db.reset.title": "Reiniciar demonstração",
        "db.reset.caption": "Apaga os {customers} clientes e os {services} atendimentos e coloca {size} clientes "
                            "novos na fila. Não dá para desfazer.",
        "db.reset.confirm": "Entendo que os dados atuais serão apagados",
        "db.reset.button": "Reiniciar demonstração",
        "db.reset.done": "Demonstração reiniciada com {size} clientes novos.",
        # shared messages
        "msg.need_password": "Digite a senha do operador na barra lateral.",
        "msg.no_database": "Defina DATABASE_URL no .env (local) ou em Secrets (Streamlit Cloud).",
        "msg.schema": "O banco não tem as tabelas desta versão do app. Rode `python scripts/init_db.py` "
                      "(ou `python scripts/init_db.py --reset` se ele foi criado por uma versão anterior).",
        "msg.db_error": "Erro ao acessar o banco de dados: {error}",
        "error.counter_busy": "O guichê {counter} ainda tem um atendimento em andamento. Finalize-o antes de chamar o próximo.",
        "error.already_called": "Este cliente já foi chamado por outro guichê.",
        "error.cycle_moved": "A fila mudou enquanto você chamava. Tente de novo.",
        "error.no_open_service": "O guichê {counter} não tem atendimento em andamento.",
        # labels
        "level.super": "Superprioridade",
        "level.priority": "Prioridade padrão",
        "level.conventional": "Convencional",
        "law.super": "80 anos ou mais (Lei 13.466/2017)",
        "law.priority": "Leis 10.048/2000 e 12.764/2012",
        "law.conventional": "Sem prioridade legal",
        "status.waiting": "Aguardando",
        "status.in_service": "Em atendimento",
        "status.served": "Atendido",
        "status.cancelled": "Cancelado",
        # call panel (HTML)
        "html.lang": "pt-BR",
        "html.locale": "pt-BR",
        "html.title": "Painel de atendimento",
        "html.branch": "Agência 001",
        "html.connecting": "Conectando ao banco",
        "html.connected": "Banco conectado",
        "html.disconnected": "Banco desconectado",
        "html.offline": "Não foi possível ler a fila no banco de dados. Confira a DATABASE_URL no .env ou em Secrets.",
        "html.not_started": "Atendimento não iniciado",
        "html.in_progress": "Atendimento em andamento",
        "html.current": "Senha atual",
        "html.none_called": "Nenhum cliente chamado ainda.",
        "html.use_call": "Use “Chamar próximo” para começar.",
        "html.counter": "Guichê",
        "html.called_at": "Chamada às {time}",
        "html.called": "Chamado",
        "html.waiting": "Aguardando",
        "html.calls": "Chamadas registradas",
        "html.avg_wait": "Espera média até a chamada",
        "html.next_turn": "Próxima vez no ciclo",
        "html.queue_empty": "Ninguém aguardando.",
        "html.more": "e mais {n} na fila",
        "html.days": "dias",
        "html.law.super": "80 anos ou mais",
        "html.law.priority": "Idosos 60+, gestantes, PCD, TEA",
        "html.law.conventional": "Sem prioridade legal",
    },
    "en": {
        "app.title": "Bank Queue",
        "nav.home": "Home",
        "nav.panel": "Call panel",
        "nav.database": "Database",
        "sidebar.language": "Language",
        "sidebar.operator": "Operator",
        "sidebar.password": "Operator password",
        "sidebar.password_help": "Unlocks calling, finishing and managing data.",
        "sidebar.demo": "Demo mode: this queue is yours alone. Reload the page (F5) to go back to {size} customers.",
        "home.intro": "Organizes a bank branch's queue by Brazilian priority law. People aged 80 or older "
                      "are always called first; between standard priority and conventional customers, the system "
                      "calls **2 priority customers for every conventional one**, so nobody waits forever.",
        "home.now": "Right now at the branch",
        "home.waiting": "Waiting",
        "home.calls_one": "{n} call recorded at the counters.",
        "home.calls_many": "{n} calls recorded at the counters.",
        "home.order": "Call order",
        "home.rule.super": "Goes ahead of everyone, in order of arrival.",
        "home.rule.priority": "Up to 2 calls in a row before a conventional customer is called.",
        "home.rule.conventional": "1 call in every cycle, guaranteed even with many priority customers.",
        "home.start": "Where to start",
        "home.link.panel": "Open the call panel",
        "home.link.database": "See and manage the demo data",
        "panel.start": "Start service",
        "panel.started": "Service started",
        "panel.counter": "Counter",
        "panel.call": "Call next",
        "panel.finish": "Finish service",
        "panel.need_password": "Enter the operator password in the sidebar to call and finish.",
        "panel.nobody": "Nobody is waiting. Generate demo customers on the Database page.",
        "panel.called": "Counter {counter} called {name}.",
        "panel.finished": "Counter {counter} finished the service.",
        "panel.paused": "Panel paused after {minutes} minutes without activity, to avoid querying the database for nothing.",
        "panel.resume": "Resume",
        "db.intro": "The data below comes straight from the PostgreSQL database. Use this page to set up a "
                    "demo and to start over afterwards.",
        "db.demo_info": "This demo queue is yours alone: other people cannot see or change your data. "
                        "Reload the page (F5) to start over with {size} customers.",
        "db.registered": "Registered customers",
        "db.tab.customers": "Customers ({n})",
        "db.tab.services": "Services ({n})",
        "db.tab.manage": "Manage data",
        "db.no_customers": "No customers in the database. Generate demo customers in the Manage data tab.",
        "db.no_services": "No services yet. Records show up here when a counter calls someone on the panel.",
        "db.col.ticket": "Ticket",
        "db.col.name": "Name",
        "db.col.cpf": "CPF",
        "db.col.priority": "Priority",
        "db.col.reason": "Reason",
        "db.col.status": "Status",
        "db.col.arrived": "Arrived",
        "db.col.customer": "Customer",
        "db.col.counter": "Counter",
        "db.col.called": "Called",
        "db.col.finished": "Finished",
        "db.date_format": "YYYY-MM-DD HH:mm",
        "db.need_password": "Enter the operator password in the sidebar to generate or reset data.",
        "db.generate.title": "Generate demo customers",
        "db.generate.caption": "Fake names and CPFs (Brazilian taxpayer IDs). Project distribution: 15% aged 80+, "
                               "35% standard priority and 50% conventional.",
        "db.generate.amount": "Amount",
        "db.generate.button": "Generate {n} customers",
        "db.generate.done": "{n} demo customers joined the queue.",
        "db.generate.full": "The queue takes at most {max} waiting customers. Call some customers or reset the demo.",
        "db.reset.title": "Reset demo",
        "db.reset.caption": "Deletes the {customers} customers and {services} services and puts {size} new "
                            "customers in the queue. This cannot be undone.",
        "db.reset.confirm": "I understand the current data will be deleted",
        "db.reset.button": "Reset demo",
        "db.reset.done": "Demo reset with {size} new customers.",
        "msg.need_password": "Enter the operator password in the sidebar.",
        "msg.no_database": "Set DATABASE_URL in .env (local) or in Secrets (Streamlit Cloud).",
        "msg.schema": "The database does not have this version's tables. Run `python scripts/init_db.py` "
                      "(or `python scripts/init_db.py --reset` if it was created by an earlier version).",
        "msg.db_error": "Database error: {error}",
        "error.counter_busy": "Counter {counter} is still serving someone. Finish that service before calling the next customer.",
        "error.already_called": "This customer was already called by another counter.",
        "error.cycle_moved": "The queue changed while you were calling. Please try again.",
        "error.no_open_service": "Counter {counter} has no service in progress.",
        "level.super": "Aged 80+",
        "level.priority": "Standard priority",
        "level.conventional": "Conventional",
        "law.super": "80 years or older (Law 13.466/2017)",
        "law.priority": "Laws 10.048/2000 and 12.764/2012",
        "law.conventional": "No legal priority",
        "status.waiting": "Waiting",
        "status.in_service": "In service",
        "status.served": "Served",
        "status.cancelled": "Cancelled",
        "html.lang": "en",
        "html.locale": "en-GB",
        "html.title": "Call panel",
        "html.branch": "Branch 001",
        "html.connecting": "Connecting to the database",
        "html.connected": "Database connected",
        "html.disconnected": "Database disconnected",
        "html.offline": "Could not read the queue from the database. Check DATABASE_URL in .env or in Secrets.",
        "html.not_started": "Service not started",
        "html.in_progress": "Service in progress",
        "html.current": "Now serving",
        "html.none_called": "No customer called yet.",
        "html.use_call": "Use “Call next” to start.",
        "html.counter": "Counter",
        "html.called_at": "Called at {time}",
        "html.called": "Called",
        "html.waiting": "Waiting",
        "html.calls": "Calls recorded",
        "html.avg_wait": "Average wait until called",
        "html.next_turn": "Next turn in the cycle",
        "html.queue_empty": "Nobody waiting.",
        "html.more": "and {n} more in the queue",
        "html.days": "days",
        "html.law.super": "80 years or older",
        "html.law.priority": "Seniors 60+, pregnant, disabled, autistic",
        "html.law.conventional": "No legal priority",
    },
}

# Legal reasons are stored in Portuguese (they quote Brazilian law); shown translated in English.
REASONS_EN = {
    "Idoso 80+ anos (Lei 13.466/2017)": "Senior aged 80+ (Law 13.466/2017)",
    "Idoso 60-79 anos (Lei 10.048/2000)": "Senior aged 60-79 (Law 10.048/2000)",
    "Gestante (Lei 10.048/2000)": "Pregnant (Law 10.048/2000)",
    "Lactante (Lei 10.048/2000)": "Nursing mother (Law 10.048/2000)",
    "Pessoa com criança de colo (Lei 10.048/2000)": "Person with an infant (Law 10.048/2000)",
    "Pessoa com deficiência - PCD (Lei 10.048/2000)": "Person with a disability (Law 10.048/2000)",
    "Pessoa com obesidade (Lei 10.048/2000)": "Person with obesity (Law 10.048/2000)",
    "Pessoa com Transtorno do Espectro Autista - TEA (Lei 12.764/2012)": "Autistic person (Law 12.764/2012)",
    "Atendimento Convencional": "Conventional service",
}

_LEVEL_KEYS = {PriorityLevel.SUPER: "super", PriorityLevel.PRIORITY: "priority", PriorityLevel.CONVENTIONAL: "conventional"}


def current() -> str:
    """Active language: session first, then ?lang= in the URL, then the default."""
    if st.session_state.get("lang") not in LANGUAGES:
        requested = st.query_params.get("lang", DEFAULT)
        st.session_state.lang = requested if requested in LANGUAGES else DEFAULT
    return st.session_state.lang


def t(key: str, **values) -> str:
    text = TEXT[current()].get(key) or TEXT[DEFAULT][key]
    return text.format(**values) if values else text


def level_name(level: PriorityLevel) -> str:
    return t(f"level.{_LEVEL_KEYS[PriorityLevel(level)]}")


def level_law(level: PriorityLevel) -> str:
    return t(f"law.{_LEVEL_KEYS[PriorityLevel(level)]}")


def status_name(status: CustomerStatus) -> str:
    return t(f"status.{CustomerStatus(status).value}")


def reason(text: str) -> str:
    return REASONS_EN.get(text, text) if current() == "en" else text


def html_strings() -> dict[str, str]:
    """Every string the call panel (static/panel.html) needs, in the active language."""
    strings = {key[5:]: value for key, value in TEXT[current()].items() if key.startswith("html.")}
    for level, key in _LEVEL_KEYS.items():
        strings[f"level.{key}"] = level_name(level)
    for status in CustomerStatus:
        strings[f"status.{status.value}"] = status_name(status)
    return strings


def language_selector() -> None:
    """Sidebar control. Writes the choice to the URL so F5 keeps the language."""
    current()

    def _changed():
        if st.session_state.lang not in LANGUAGES:  # clicking the selected option deselects it
            st.session_state.lang = st.query_params.get("lang", DEFAULT)
        st.query_params["lang"] = st.session_state.lang

    st.segmented_control(
        t("sidebar.language"), options=list(LANGUAGES), format_func=lambda code: code.upper(),
        key="lang", on_change=_changed, selection_mode="single",
    )
    if st.query_params.get("lang") != st.session_state.lang:
        st.query_params["lang"] = st.session_state.lang
