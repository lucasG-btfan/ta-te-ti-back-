import pytest

from app.core.game import calculate_winner, create_empty_board, is_board_full


def test_create_empty_board_tiene_9_celdas_vacias():
    tablero = create_empty_board()

    assert len(tablero) == 9
    assert all(celda is None for celda in tablero)


def test_calculate_winner_gana_x_por_fila():
    tablero = ["X", "X", "X", None, None, None, None, None, None]
    assert calculate_winner(tablero) == "X"


def test_calculate_winner_gana_x_por_columna():
    tablero = ["X", None, None, "X", None, None, "X", None, None]
    assert calculate_winner(tablero) == "X"


def test_calculate_winner_gana_x_por_diagonal():
    tablero = ["X", None, None, None, "X", None, None, None, "X"]
    assert calculate_winner(tablero) == "X"


def test_calculate_winner_gana_o_por_anti_diagonal():
    tablero = [None, None, "O", None, "O", None, "O", None, None]
    assert calculate_winner(tablero) == "O"


def test_calculate_winner_devuelve_none_en_mitad_de_partida():
    tablero = ["X", "O", "X", None, "O", None, None, None, None]
    assert calculate_winner(tablero) is None


def test_calculate_winner_devuelve_none_en_empate():
    tablero = ["X", "O", "X", "O", "O", "X", "X", "X", "O"]
    assert calculate_winner(tablero) is None


def test_is_board_full_falso_con_celdas_libres():
    tablero = ["X", "O", "X", None, "O", None, None, None, None]
    assert is_board_full(tablero) is False


def test_is_board_full_true_cuando_todo_ocupado():
    tablero = ["X", "O", "X", "O", "O", "X", "X", "X", "O"]
    assert is_board_full(tablero) is True
