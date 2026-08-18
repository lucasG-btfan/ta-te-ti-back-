"""Modelos Pydantic de todos los mensajes del protocolo WebSocket."""

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Cliente → Servidor
# ---------------------------------------------------------------------------


class CrearMensaje(BaseModel):
    type: Literal["crear"]


class UnirseMensaje(BaseModel):
    type: Literal["unirse"]
    codigo: str


class JugadaMensaje(BaseModel):
    type: Literal["jugada"]
    posicion: int


class ReiniciarMensaje(BaseModel):
    type: Literal["reiniciar"]


MensajeCliente = Annotated[
    Union[CrearMensaje, UnirseMensaje, JugadaMensaje, ReiniciarMensaje],
    Field(discriminator="type"),
]

# ---------------------------------------------------------------------------
# Servidor → Cliente
# ---------------------------------------------------------------------------


class SalaCreadaMensaje(BaseModel):
    type: Literal["sala_creada"] = "sala_creada"
    codigo: str
    rol: str


class SalaUnidaMensaje(BaseModel):
    type: Literal["sala_unida"] = "sala_unida"
    rol: str


class EstadoMensaje(BaseModel):
    type: Literal["estado"] = "estado"
    tablero: list[Optional[str]]
    turno: str
    ganador: Optional[str]
    empate: bool
    puntajes: dict[str, int]
    esperando_oponente: bool = False


class ErrorMensaje(BaseModel):
    type: Literal["error"] = "error"
    mensaje: str


class OponenteSalioMensaje(BaseModel):
    type: Literal["oponente_salio"] = "oponente_salio"
