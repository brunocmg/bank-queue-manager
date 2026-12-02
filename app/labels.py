"""Portuguese labels for the interface. The code uses English names; the screens
stay in Portuguese because the app is meant for Brazilian bank branches."""
from bank_queue.core.models import CustomerStatus, PriorityLevel

PRIORITY_LABELS = {
    PriorityLevel.SUPER: ("Superprioridade", "80 anos ou mais (Lei 13.466/2017)"),
    PriorityLevel.PRIORITY: ("Prioridade padrão", "Leis 10.048/2000 e 12.764/2012"),
    PriorityLevel.CONVENTIONAL: ("Convencional", "Sem prioridade legal"),
}

STATUS_LABELS = {
    CustomerStatus.WAITING: "Aguardando",
    CustomerStatus.IN_SERVICE: "Em atendimento",
    CustomerStatus.SERVED: "Atendido",
    CustomerStatus.CANCELLED: "Cancelado",
}
