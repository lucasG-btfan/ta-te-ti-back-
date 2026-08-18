"""Endpoint WebSocket: transporte. Traduce mensajes JSON <-> RoomManager."""

from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import TypeAdapter, ValidationError

from app.schemas.messages import (
    CrearMensaje,
    JugadaMensaje,
    MensajeCliente,
    ReiniciarMensaje,
    SalaCreadaMensaje,
    SalaUnidaMensaje,
    UnirseMensaje,
)
from app.services.room_manager import RoomError, RoomManager

router = APIRouter()
manager = RoomManager()
_adapter = TypeAdapter(MensajeCliente)


class CanalWS:
    """Adapta un WebSocket de Starlette a la interfaz Canal del manager."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws

    async def send_json(self, payload: dict) -> None:
        await self._ws.send_json(payload)

    async def close(self) -> None:
        await self._ws.close()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    """Loop por conexión: recibe mensajes, delega en el manager.

    La fuente de verdad del estado vive en el servidor; el cliente solo
    manda intenciones (crear/unirse/jugada/reiniciar).
    """
    await ws.accept()
    canal = CanalWS(ws)
    codigo_sala: Optional[str] = None

    try:
        while True:
            datos = await ws.receive_text()
            try:
                mensaje = _adapter.validate_json(datos)
            except ValidationError:
                await ws.send_json({"type": "error", "mensaje": "Mensaje inválido"})
                continue

            try:
                codigo_sala = await _procesar(mensaje, codigo_sala, ws, canal)
            except RoomError as exc:
                await ws.send_json({"type": "error", "mensaje": str(exc)})
    except WebSocketDisconnect:
        await manager.desconectar(canal)


async def _procesar(
    mensaje: MensajeCliente,
    codigo_sala: Optional[str],
    ws: WebSocket,
    canal: CanalWS,
) -> Optional[str]:
    """Despacha un mensaje del cliente y devuelve el codigo de sala actualizado."""
    if isinstance(mensaje, CrearMensaje):
        codigo, rol = await manager.crear_sala(canal)
        await ws.send_json(SalaCreadaMensaje(codigo=codigo, rol=rol).model_dump())
        return codigo

    if isinstance(mensaje, UnirseMensaje):
        rol = await manager.unirse_sala(mensaje.codigo, canal)
        await ws.send_json(SalaUnidaMensaje(rol=rol).model_dump())
        return mensaje.codigo

    if isinstance(mensaje, JugadaMensaje):
        _requiere_sala(codigo_sala)
        rol = manager.rol_de_canal(canal)
        if rol is None:
            raise RoomError("No estás en una sala")
        await manager.jugar(codigo_sala, rol, mensaje.posicion)
        return codigo_sala

    if isinstance(mensaje, ReiniciarMensaje):
        _requiere_sala(codigo_sala)
        await manager.reiniciar(codigo_sala)
        return codigo_sala

    return codigo_sala


def _requiere_sala(codigo_sala: Optional[str]) -> None:
    if codigo_sala is None:
        raise RoomError("No estás en una sala")
