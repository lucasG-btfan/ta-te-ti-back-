"""Lógica pura del ta-te-ti. Sin imports de frameworks."""

from typing import Optional

Cell = Optional[str]
Board = list[Cell]

_COMBINACIONES_GANADORAS = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


def create_empty_board() -> Board:
    """Devuelve un tablero de 9 celdas vacías."""
    return [None] * 9


def calculate_winner(board: Board) -> Optional[str]:
    """Devuelve 'X', 'O' o None si no hay ganador."""
    for a, b, c in _COMBINACIONES_GANADORAS:
        if board[a] is not None and board[a] == board[b] == board[c]:
            return board[a]
    return None


def is_board_full(board: Board) -> bool:
    """True si todas las celdas están ocupadas."""
    return all(celda is not None for celda in board)
