# Ta-Te-Ti Online — Backend

Backend (Python + FastAPI + WebSockets) del ta-te-ti online. El servidor es la
**fuente de verdad** del tablero: los clientes solo envían intenciones
(crear / unirse / jugada / reiniciar) y el servidor responde con el estado
completo de la partida.

## Estructura

```
back/
├── app/
│   ├── main.py                 # App FastAPI, CORS, registra /ws
│   ├── core/                   # Lógica pura (sin framework)
│   │   ├── game.py             # create_empty_board, calculate_winner, is_board_full
│   │   └── codes.py            # generar_codigo() → 6 caracteres alfanuméricos
│   ├── schemas/
│   │   └── messages.py         # Modelos Pydantic del protocolo WS
│   ├── services/
│   │   └── room_manager.py     # RoomManager: salas, turnos, puntajes, desconexiones
│   └── api/
│       └── ws.py               # Endpoint /ws, traduce mensajes <-> manager
├── tests/                      # pytest (TDD)
└── requirements.txt
```

## Cómo correr

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

El endpoint queda en `ws://localhost:8000/ws`.

## Cómo correr los tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

## Protocolo WebSocket

### Cliente → Servidor (JSON)

| type       | campos                | Descripción                              |
|------------|-----------------------|------------------------------------------|
| `crear`    | —                     | El host crea una sala (rol X)            |
| `unirse`   | `codigo`              | Segundo jugador se une (rol O)           |
| `jugada`   | `posicion` (0..8)     | Marcar una celda                         |
| `reiniciar`| —                     | Resetea tablero/turno, conserva puntajes |

### Servidor → Cliente (JSON)

| type            | campos                                                    |
|-----------------|-----------------------------------------------------------|
| `sala_creada`   | `codigo`, `rol`                                           |
| `sala_unida`    | `rol`                                                     |
| `estado`        | `tablero`, `turno`, `ganador`, `empate`, `puntajes`, `esperando_oponente` |
| `error`         | `mensaje`                                                 |
| `oponente_salio`| —                                                         |

Al unirse o crear, el cliente recibe primero un `estado` (el broadcast de la
sala) y luego el mensaje de confirmación (`sala_creada` / `sala_unida`).

### Reglas del servidor

- Solo juega el jugador del turno; solo en celdas vacías.
- Al ganar, se envía `estado` con `ganador` y se suma 1 al `puntajes` del rol.
- Tablero lleno sin ganador → `estado` con `empate: true`.
- Al terminar la partida no se aceptan más jugadas hasta `reiniciar`.
- Solo 2 jugadores por sala; un tercero recibe `error: "Sala llena"`.
- Código desconocido → `error: "Código inválido"`.

### Desconexiones

- **Host (X)** se desconecta → la sala se elimina y el invitado recibe
  `oponente_salio`.
- **Invitado (O)** se desconecta → el host recibe `oponente_salio` y la sala
  queda **esperando**: un nuevo jugador puede unirse con el mismo código y la
  partida continúa (puntajes intactos). Decisión documentada del diseño.
