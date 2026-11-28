from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime


@dataclass
class Evento:
    """Evento del calendario económico normalizado (independiente de la fuente)."""
    fecha: datetime | None
    divisa: str
    titulo: str
    impacto: int                 # 0 (nulo) .. 3 (alto)
    actual: float | None = None
    prevision: float | None = None
    anterior: float | None = None
    actual_txt: str = ""
    prevision_txt: str = ""
    anterior_txt: str = ""
    fuente: str = ""

    @property
    def publicado(self) -> bool:
        return self.actual is not None

    def clave(self) -> tuple:
        """Para deduplicar el mismo evento venido de dos fuentes."""
        dia = self.fecha.date().isoformat() if self.fecha else ""
        return (dia, self.divisa, self.titulo.lower()[:25])

    def a_dict(self) -> dict:
        d = asdict(self)
        d["fecha"] = self.fecha.isoformat() if self.fecha else None
        return d


@dataclass
class Senal:
    """Una señal individual que explica parte de la puntuación final."""
    componente: str              # calendario | macro | noticias | tecnico | ...
    descripcion: str
    valor: float                 # -1..+1 (signo según convención USD o activo)
    peso: float = 1.0
    tipo: str = ""               # anticipado / coincidente / rezagado / ...
    extra: dict = field(default_factory=dict)


@dataclass
class ResultadoComponente:
    nombre: str
    puntuacion: float            # -1..+1
    senales: list[Senal] = field(default_factory=list)
    disponible: bool = True
    error: str = ""
