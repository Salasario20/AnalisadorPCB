"""Ponte com a biblioteca em Rust (pasta nativo/), que faz o cálculo pesado. Aqui só se convertem os vetores."""
from __future__ import annotations

import ctypes as C
import json
import os
import sys

import numpy as np
import shapely

ARQUIVO = "nucleo.dll" if sys.platform == "win32" else "libnucleo.so"
_i64, _f64, _u8 = (np.ctypeslib.ndpointer(t, flags="C_CONTIGUOUS") for t in (np.int64, np.float64, np.uint8))
_FUNCOES = {
    "resolver": (C.c_int64, [C.c_size_t, C.c_size_t, _i64, _i64, _f64, _f64, _f64, C.c_double, C.c_size_t, _f64]),
    "alcance": (C.c_int32, [C.c_size_t, C.c_size_t, _i64, _i64, _u8]),
    "cobertura": (C.c_int32, [_f64, _i64, _u8, C.c_size_t, C.c_double, C.c_double, C.c_double, C.c_size_t, C.c_size_t, _f64]),
    "divisas": (C.c_int32, [_f64, _i64, _u8, C.c_size_t, C.c_double, C.c_double, C.c_double, C.c_size_t, C.c_size_t, _f64, _f64]),
    "chao_novo": (C.c_void_p, [_f64, _i64, _u8, C.c_size_t]),
    "chao_fim": (None, [C.c_void_p]),
    "chao_distancia": (C.c_double, [C.c_void_p, C.c_double, C.c_double, C.c_double]),
    "volta": (C.c_int64, [C.POINTER(C.c_void_p), C.c_size_t, _f64, C.c_size_t, C.c_double, C.c_double, _f64, C.c_size_t]),
    "arvore": (C.c_void_p, [C.c_char_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int32)]),
    "texto_fim": (None, [C.c_void_p, C.c_size_t]),
}


def _carregar():
    arq = os.path.join(os.path.dirname(os.path.abspath(__file__)), ARQUIVO)
    try:
        lib = C.CDLL(arq)
    except OSError as e:
        raise RuntimeError(f"A biblioteca de cálculo {ARQUIVO} não abriu ({e}). Instale o programa novamente ou libere o arquivo no antivírus.") from None
    for nome, (volta, args) in _FUNCOES.items():
        f = getattr(lib, nome)
        f.restype, f.argtypes = volta, args
    return lib


_lib = _carregar()


def _certo(codigo, onde):
    if codigo < 0:
        raise RuntimeError(f"Falha interna no cálculo ({onde}).")
    return codigo


def _v(x, t):
    return np.ascontiguousarray(x, dtype=t)


def resolver(n, a, b, g, diag, fonte, tol=1e-6, limite=6000):
    """Tensão (ou temperatura) de cada nó: ligações a-b de condutância g, condutância `diag` para o zero e fonte por nó."""
    x = np.zeros(n)
    _certo(_lib.resolver(n, len(a), _v(a, np.int64), _v(b, np.int64), _v(g, np.float64), _v(diag, np.float64), _v(fonte, np.float64), tol, limite, x), "rede de condutâncias")
    return x


def alcance(n, a, b, ini):
    """Quais nós têm ligação com os nós `ini`."""
    v = np.zeros(n, np.uint8)
    v[ini] = 1
    _certo(_lib.alcance(n, len(a), _v(a, np.int64), _v(b, np.int64), v), "ligações")
    return v.astype(bool)


def aneis(geometrias):
    """(xy, fim de cada anel, é furo) de um Polygon, um MultiPolygon ou uma lista deles."""
    ps = np.atleast_1d(np.asarray(geometrias, dtype=object))
    while (shapely.get_type_id(ps) > 3).any():
        ps = shapely.get_parts(ps)
    ps = ps[(shapely.get_type_id(ps) == 3) & ~shapely.is_empty(ps)]
    rs, de = shapely.get_rings(ps, return_index=True)
    furo = np.zeros(len(rs), np.uint8)
    furo[1:] = de[1:] == de[:-1]            # o primeiro anel de cada polígono é o de fora
    xy = shapely.get_coordinates(rs)
    return _v(xy, np.float64).ravel(), np.cumsum(shapely.get_num_coordinates(rs)).astype(np.int64), furo


def cobertura(geometrias, x0, y0, p, nx, ny):
    """Fração exata de cada célula coberta pelos polígonos, que não podem se sobrepor. A linha 0 é o y menor."""
    s = np.zeros((ny, nx))
    xy, fim, furo = aneis(geometrias)
    if len(fim):
        _certo(_lib.cobertura(xy, fim, furo, len(fim), x0, y0, p, nx, ny, s), "área de cobre")
    return s


def divisas(geometrias, x0, y0, p, nx, ny):
    """Fração de cobre em cada divisa: (entre colunas, ny × nx-1; entre linhas, ny-1 × nx)."""
    v, h = np.zeros((ny, nx - 1)), np.zeros((ny - 1, nx))
    xy, fim, furo = aneis(geometrias)
    if len(fim):
        _certo(_lib.divisas(xy, fim, furo, len(fim), x0, y0, p, nx, ny, v, h), "divisas da grade")
    return v, h


class Chao:
    """GND de uma camada, preparado para muitas consultas."""

    def __init__(self, geometrias):
        xy, fim, furo = aneis(geometrias)
        self._p = _lib.chao_novo(xy, fim, furo, len(fim))
        if not self._p:
            raise RuntimeError("Falha interna no cálculo (plano de GND).")

    def __del__(self, fim=_lib.chao_fim):
        if getattr(self, "_p", None):
            fim(self._p)
            self._p = None

    def distancia(self, x, y, limite):
        """0 em cima do cobre; None além do limite."""
        d = _lib.chao_distancia(self._p, x, y, limite)
        return None if d == float("inf") else d


def volta(chaos, ida, h, margem):
    """Caminho de retorno pelo GND, do fim da trilha até o começo. Lista vazia se não há."""
    ida = _v(ida, np.float64)
    saida = np.empty((60000, 2))
    n = _certo(_lib.volta((C.c_void_p * len(chaos))(*(c._p for c in chaos)), len(chaos), ida, len(ida), h, margem, saida, len(saida)), "caminho de retorno")
    return [(float(x), float(y)) for x, y in saida[:n]]


def arvore(texto):
    """Texto do KiCad como listas dentro de listas."""
    b = texto.encode("utf-8", "replace")
    n, erro = C.c_size_t(), C.c_int32()
    p = _lib.arvore(b, len(b), C.byref(n), C.byref(erro))
    if not p:
        raise ValueError("parêntese sobrando" if erro.value == 1 else "arquivo cortado no meio")
    try:
        return json.loads(C.string_at(p, n.value))[0]
    finally:
        _lib.texto_fim(p, n.value)
