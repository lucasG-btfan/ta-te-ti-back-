"""RoomManager: orquesta salas, jugadores y partidas.

Hexagonal-lite: este servicio NO conoce FastAPI ni WebSocket. Trabaja con
canales (Protocol) que solo necesitan send_json/close, lo que permite
testearlo con fakes.
"""

from dataclasses import dataclass, field
from typing import Optional, Protocol

from app.core.codes import generar_codigo
from app.core.game import Board, calculate_winner, create_empty_board, is_board_full


class Canal(Protocol):
    """Mínima interfaz de transporte que el manager necesita."""

    async def send_json(self, payload: dict) -> None: ...

    async def close(self) -> None: ...


class RoomError(Exception):
    """Error de sala. Su mensaje se envía al cliente tal cual."""


class SalaLlena(RoomError):
    def __init__(self) -> None:
        super().__init__("Sala llena")


class CodigoInvalido(RoomError):
    def __init__(self) -> None:
        super().__init__("Código inválido")


class NoEsTuTurno(RoomError):
    def __init__(self) -> None:
        super().__init__("No es tu turno")


class CeldaOcupada(RoomError):
    def __init__(self) -> None:
        super().__init__("Casilla ocupada")


class PosicionInvalida(RoomError):
    def __init__(self) -> None:
        super().__init__("Posición inválida")


class PartidaTerminada(RoomError):
    def __init__(self) -> None:
        super().__init__("La partida terminó")


class SalaEnEspera(RoomError):
    def __init__(self) -> None:
        super().__init__("Esperando oponente")


@dataclass
class Sala:
    codigo: str
    host: Canal
    invitado: Optional[Canal] = None
    tablero: Board = field(default_factory=create_empty_board)
    turno: str = "X"
    ganador: Optional[str] = None
    empate: bool = False
    puntajes: dict[str, int] = field(default_factory=lambda: {"X": 0, "O": 0})
    esperando_oponente: bool = False


class RoomManager:
    def __init__(self, generador_codigo=generar_codigo) -> None:
        self._generar_codigo = generador_codigo
        self._salas: dict[str, Sala] = {}

    def estado(self, codigo: str) -> dict:
        """Snapshot serializable del estado de una sala."""
        sala = self._salas[codigo]
        return {
            "tablero": list(sala.tablero),
            "turno": sala.turno,
            "ganador": sala.ganador,
            "empate": sala.empate,
            "puntajes": dict(sala.puntajes),
            "esperando_oponente": sala.esperando_oponente,
        }

    def _sala_o_raise(self, codigo: str) -> Sala:
        sala = self._salas.get(codigo)
        if sala is None:
            raise CodigoInvalido()
        return sala

    def _codigo_de_canal(self, canal: Canal) -> Optional[str]:
        for codigo, sala in self._salas.items():
            if canal in (sala.host, sala.invitado):
                return codigo
        return None

    def rol_de_canal(self, canal: Canal) -> Optional[str]:
        """Resuelve el rol ('X'/'O') de un canal, o None si no está en una sala."""
        codigo = self._codigo_de_canal(canal)
        if codigo is None:
            return None
        sala = self._salas[codigo]
        if canal is sala.host:
            return "X"
        if canal is sala.invitado:
            return "O"
        return None

    async def _broadcast(self, sala: Sala, payload: dict) -> None:
        canales = [c for c in (sala.host, sala.invitado) if c is not None]
        for canal in canales:
            await canal.send_json(payload)

    async def crear_sala(self, host: Canal) -> tuple[str, str]:
        """Crea una sala, asigna rol X y devuelve (codigo, rol)."""
        codigo = self._generar_codigo()
        sala = Sala(codigo=codigo, host=host)
        self._salas[codigo] = sala
        await host.send_json({"type": "estado", **self.estado(codigo)})
        return codigo, "X"

    async def unirse_sala(self, codigo: str, invitado: Canal) -> str:
        """Une a un invitado con rol O. Levanta CodigoInvalido/SalaLlena."""
        sala = self._sala_o_raise(codigo)
        if sala.invitado is not None and not sala.esperando_oponente:
            raise SalaLlena()
        sala.invitado = invitado
        sala.esperando_oponente = False
        await self._broadcast(sala, {"type": "estado", **self.estado(codigo)})
        return "O"

    async def jugar(self, codigo: str, rol: str, posicion: int) -> None:
        """Valida y aplica una jugada. El server es la fuente de verdad."""
        sala = self._sala_o_raise(codigo)
        if sala.esperando_oponente or sala.invitado is None:
            raise SalaEnEspera()
        if not isinstance(posicion, int) or posicion < 0 or posicion > 8:
            raise PosicionInvalida()
        if sala.ganador is not None or sala.empate:
            raise PartidaTerminada()
        if sala.turno != rol:
            raise NoEsTuTurno()
        if sala.tablero[posicion] is not None:
            raise CeldaOcupada()

        sala.tablero[posicion] = rol
        ganador = calculate_winner(sala.tablero)
        if ganador is not None:
            sala.ganador = ganador
            sala.puntajes[ganador] += 1
        elif is_board_full(sala.tablero):
            sala.empate = True
        else:
            sala.turno = "O" if sala.turno == "X" else "X"

        await self._broadcast(sala, {"type": "estado", **self.estado(codigo)})

    async def reiniciar(self, codigo: str) -> None:
        """Resetea tablero y turno; mantiene puntajes."""
        sala = self._sala_o_raise(codigo)
        sala.tablero = create_empty_board()
        sala.turno = "X"
        sala.ganador = None
        sala.empate = False
        await self._broadcast(sala, {"type": "estado", **self.estado(codigo)})

    async def desconectar(self, canal: Canal) -> None:
        """Maneja la desconexión de un jugador.

        - Host (X) se va: la sala se elimina y el invitado recibe oponente_salio.
        - Invitado (O) se va: la sala queda esperando a un nuevo oponente y el
          host recibe oponente_salio. Un nuevo unirse con el mismo codigo reutiliza
          la sala (decision documentada).
        """
        codigo = self._codigo_de_canal(canal)
        if codigo is None:
            return
        sala = self._salas[codigo]
        if canal is sala.host:
            if sala.invitado is not None:
                await sala.invitado.send_json({"type": "oponente_salio"})
            del self._salas[codigo]
        else:
            sala.esperando_oponente = True
            sala.invitado = None
            await sala.host.send_json({"type": "oponente_salio"})
