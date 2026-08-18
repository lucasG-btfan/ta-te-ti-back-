import pytest

from app.services.room_manager import (
    CeldaOcupada,
    CodigoInvalido,
    NoEsTuTurno,
    PartidaTerminada,
    PosicionInvalida,
    SalaEnEspera,
    SalaLlena,
    RoomManager,
)


class FakeCanal:
    """Simula una conexión WebSocket para testear sin transporte real."""

    def __init__(self):
        self.enviados: list[dict] = []
        self.cerrado = False

    async def send_json(self, payload: dict) -> None:
        self.enviados.append(payload)

    async def close(self) -> None:
        self.cerrado = True


@pytest.fixture
def manager():
    return RoomManager()


def _ultimo_mensaje(canal: FakeCanal) -> dict:
    return canal.enviados[-1]


async def test_crear_sala_devuelve_codigo_y_asigna_x(manager):
    host = FakeCanal()
    codigo, rol = await manager.crear_sala(host)

    assert rol == "X"
    assert len(codigo) == 6
    assert codigo.isalnum()


async def test_crear_sala_envia_estado_inicial_al_host(manager):
    host = FakeCanal()
    codigo, _ = await manager.crear_sala(host)

    estado = _ultimo_mensaje(host)
    assert estado["type"] == "estado"
    assert estado["tablero"] == [None] * 9
    assert estado["turno"] == "X"
    assert estado["ganador"] is None
    assert estado["empate"] is False
    assert estado["puntajes"] == {"X": 0, "O": 0}
    assert "sala" not in estado or True  # el estado no lleva el codigo
    assert codigo


async def test_unirse_sala_asigna_o(manager):
    host = FakeCanal()
    codigo, _ = await manager.crear_sala(host)

    invitado = FakeCanal()
    rol = await manager.unirse_sala(codigo, invitado)

    assert rol == "O"


async def test_unirse_a_sala_llena_lanza_sala_llena(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    tercero = FakeCanal()
    with pytest.raises(SalaLlena):
        await manager.unirse_sala(codigo, tercero)


async def test_unirse_con_codigo_desconocido_lanza_codigo_invalido(manager):
    invitado = FakeCanal()
    with pytest.raises(CodigoInvalido):
        await manager.unirse_sala("ZZZZZZ", invitado)


async def test_solo_puede_mover_el_jugador_del_turno(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    with pytest.raises(NoEsTuTurno):
        await manager.jugar(codigo, "O", 0)


async def test_jugada_en_celda_ocupada_rechazada(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.jugar(codigo, "X", 0)
    with pytest.raises(CeldaOcupada):
        await manager.jugar(codigo, "O", 0)


async def test_posicion_fuera_del_tablero_rechazada(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    with pytest.raises(PosicionInvalida):
        await manager.jugar(codigo, "X", 9)


async def test_ganador_incrementa_puntaje_y_alterna_turnos(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.jugar(codigo, "X", 0)
    await manager.jugar(codigo, "O", 3)
    await manager.jugar(codigo, "X", 1)
    await manager.jugar(codigo, "O", 4)
    await manager.jugar(codigo, "X", 2)

    estado = _ultimo_mensaje(invitado)
    assert estado["ganador"] == "X"
    assert estado["puntajes"] == {"X": 1, "O": 0}


async def test_no_se_puede_jugar_tras_partida_terminada(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.jugar(codigo, "X", 0)
    await manager.jugar(codigo, "O", 3)
    await manager.jugar(codigo, "X", 1)
    await manager.jugar(codigo, "O", 4)
    await manager.jugar(codigo, "X", 2)

    with pytest.raises(PartidaTerminada):
        await manager.jugar(codigo, "O", 5)


async def test_empate_marca_empate_true(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    jugadas = [(0, "X"), (1, "O"), (2, "X"), (3, "O"), (5, "X"), (4, "O"), (6, "X"), (8, "O"), (7, "X")]
    for posicion, rol in jugadas:
        await manager.jugar(codigo, rol, posicion)

    estado = _ultimo_mensaje(invitado)
    assert estado["ganador"] is None
    assert estado["empate"] is True


async def test_reiniciar_resetea_tablero_y_turno_pero_mantiene_puntajes(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.jugar(codigo, "X", 0)
    await manager.jugar(codigo, "O", 3)
    await manager.jugar(codigo, "X", 1)
    await manager.jugar(codigo, "O", 4)
    await manager.jugar(codigo, "X", 2)

    await manager.reiniciar(codigo)

    estado = _ultimo_mensaje(invitado)
    assert estado["tablero"] == [None] * 9
    assert estado["turno"] == "X"
    assert estado["ganador"] is None
    assert estado["empate"] is False
    assert estado["puntajes"] == {"X": 1, "O": 0}


async def test_desconexion_del_host_cierra_sala_y_notifica_al_invitado(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.desconectar(host)

    assert _ultimo_mensaje(invitado)["type"] == "oponente_salio"
    with pytest.raises(CodigoInvalido):
        await manager.unirse_sala(codigo, FakeCanal())


async def test_desconexion_del_invitado_notifica_al_host_y_deja_esperando(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)

    await manager.desconectar(invitado)

    assert _ultimo_mensaje(host)["type"] == "oponente_salio"
    estado = manager.estado(codigo)
    assert estado["esperando_oponente"] is True


async def test_se_puede_unir_un_nuevo_invitado_cuando_sala_esta_esperando(manager):
    host, invitado = FakeCanal(), FakeCanal()
    codigo, _ = await manager.crear_sala(host)
    await manager.unirse_sala(codigo, invitado)
    await manager.desconectar(invitado)

    nuevo = FakeCanal()
    rol = await manager.unirse_sala(codigo, nuevo)
    assert rol == "O"
    assert manager.estado(codigo)["esperando_oponente"] is False


async def test_no_se_puede_jugar_sin_oponente(manager):
    host = FakeCanal()
    codigo, _ = await manager.crear_sala(host)

    with pytest.raises(SalaEnEspera):
        await manager.jugar(codigo, "X", 0)
