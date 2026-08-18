"""Tests de integración del endpoint WebSocket con TestClient."""

import pytest
from fastapi.testclient import TestClient

import app.api.ws as ws_module
from app.main import app
from app.services.room_manager import RoomManager

client = TestClient(app)


@pytest.fixture
def manager_fresco(monkeypatch):
    """Manager aislado por test para no arrastrar salas entre tests."""
    fresco = RoomManager()
    monkeypatch.setattr(ws_module, "manager", fresco)
    return fresco


def test_flujo_completo_crear_unirse_jugar_ganar(manager_fresco):
    with client.websocket_connect("/ws") as host:
        host.send_json({"type": "crear"})

        host.receive_json()  # estado inicial
        sala_creada = host.receive_json()
        assert sala_creada["type"] == "sala_creada"
        assert sala_creada["rol"] == "X"
        codigo = sala_creada["codigo"]
        assert len(codigo) == 6 and codigo.isalnum()

        with client.websocket_connect("/ws") as invitado:
            invitado.send_json({"type": "unirse", "codigo": codigo})

            invitado.receive_json()  # estado tras unirse
            sala_unida = invitado.receive_json()
            assert sala_unida["type"] == "sala_unida"
            assert sala_unida["rol"] == "O"

            host.receive_json()  # drenar estado del broadcast de unión

            host.send_json({"type": "jugada", "posicion": 0})
            estado_host = host.receive_json()
            assert estado_host["tablero"][0] == "X"
            assert estado_host["turno"] == "O"

            invitado.receive_json()  # drenar estado de la jugada del host
            invitado.send_json({"type": "jugada", "posicion": 3})
            estado_invitado = invitado.receive_json()
            assert estado_invitado["tablero"][3] == "O"
            assert estado_invitado["turno"] == "X"


def test_tercer_jugador_recibe_sala_llena(manager_fresco):
    with client.websocket_connect("/ws") as host:
        host.send_json({"type": "crear"})
        host.receive_json()
        codigo = host.receive_json()["codigo"]

        with client.websocket_connect("/ws") as invitado:
            invitado.send_json({"type": "unirse", "codigo": codigo})
            invitado.receive_json()
            invitado.receive_json()

            with client.websocket_connect("/ws") as tercero:
                tercero.send_json({"type": "unirse", "codigo": codigo})
                error = tercero.receive_json()
                assert error["type"] == "error"
                assert error["mensaje"] == "Sala llena"


def test_unirse_a_codigo_desconocido_envia_error(manager_fresco):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "unirse", "codigo": "ZZZZZZ"})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["mensaje"] == "Código inválido"


def test_jugada_sin_sala_envia_error(manager_fresco):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "jugada", "posicion": 4})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["mensaje"] == "No estás en una sala"


def test_mensaje_mal_formado_envia_error(manager_fresco):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "desconocido"})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["mensaje"] == "Mensaje inválido"


def test_desconexion_del_invitado_notifica_al_host(manager_fresco):
    with client.websocket_connect("/ws") as host:
        host.send_json({"type": "crear"})
        host.receive_json()
        codigo = host.receive_json()["codigo"]

        with client.websocket_connect("/ws") as invitado:
            invitado.send_json({"type": "unirse", "codigo": codigo})
            invitado.receive_json()
            invitado.receive_json()
            host.receive_json()  # drenar estado del broadcast de unión

        # El with de arriba cierra la conexión del invitado.
        aviso = host.receive_json()
        assert aviso["type"] == "oponente_salio"
