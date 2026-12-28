//! Cálculo pesado do Analisador de PCB, chamado pelo Python (analisador/nucleo.py) por uma interface C simples.
//!
//! Regras da interface: quem chama é dono dos vetores e informa os tamanhos; nada aqui guarda ponteiro de fora.
//! Só `chao_novo` e `arvore` devolvem memória daqui, liberada por `chao_fim` e `texto_fim`.
//! Nenhuma função altera a placa: todas só leem coordenadas e devolvem números.

mod arvore;
mod chao;
mod grade;
mod rede;

use std::panic::{catch_unwind, AssertUnwindSafe};
use std::slice::{from_raw_parts, from_raw_parts_mut};

/// Um pânico do Rust não pode atravessar a interface C: vira o valor de erro.
fn protegido<T>(erro: T, f: impl FnOnce() -> T) -> T {
    catch_unwind(AssertUnwindSafe(f)).unwrap_or(erro)
}

/// Sistema linear da grade. Devolve o número de iterações, ou -1.
/// # Safety
/// `a`, `b`, `g` têm `m` itens; `diag`, `fonte` e `x` têm `n`.
#[no_mangle]
pub unsafe extern "C" fn resolver(n: usize, m: usize, a: *const i64, b: *const i64, g: *const f64, diag: *const f64, fonte: *const f64, tol: f64, limite: usize, x: *mut f64) -> i64 {
    let (a, b, g) = (from_raw_parts(a, m), from_raw_parts(b, m), from_raw_parts(g, m));
    let (diag, fonte, x) = (from_raw_parts(diag, n), from_raw_parts(fonte, n), from_raw_parts_mut(x, n));
    protegido(-1, || rede::resolver(a, b, g, diag, fonte, tol, limite, x) as i64)
}

/// Marca com 1 os nós ligados aos nós que já chegam marcados em `v`.
/// # Safety
/// `a` e `b` têm `m` itens; `v` tem `n`.
#[no_mangle]
pub unsafe extern "C" fn alcance(n: usize, m: usize, a: *const i64, b: *const i64, v: *mut u8) -> i32 {
    let (a, b, v) = (from_raw_parts(a, m), from_raw_parts(b, m), from_raw_parts_mut(v, n));
    protegido(-1, || {
        rede::alcance(a, b, v);
        0
    })
}

/// Fração exata de cada célula coberta pelos polígonos. `xy` traz x,y intercalados; `fim[i]` é onde acaba o anel i, em pontos;
/// `furo[i]` é 1 para furo. A linha 0 é o y menor.
/// # Safety
/// `xy` tem `2*fim[aneis-1]` itens; `saida` tem `nx*ny`.
#[no_mangle]
pub unsafe extern "C" fn cobertura(xy: *const f64, fim: *const i64, furo: *const u8, aneis: usize, x0: f64, y0: f64, p: f64, nx: usize, ny: usize, saida: *mut f64) -> i32 {
    let (fim, furo, saida) = (from_raw_parts(fim, aneis), from_raw_parts(furo, aneis), from_raw_parts_mut(saida, nx * ny));
    let xy = from_raw_parts(xy, 2 * fim.last().copied().unwrap_or(0) as usize);
    protegido(-1, || {
        let mut g = grade::Grade::nova(x0, y0, p, nx, ny);
        chao::arestas(xy, fim, furo, |e| g.aresta(e));
        g.fechar(saida);
        0
    })
}

/// Fração de cobre em cada divisa entre células: `v` entre colunas (ny linhas de nx-1), `h` entre linhas (ny-1 linhas de nx).
/// # Safety
/// Mesmas regras de `cobertura`; `nx` e `ny` são pelo menos 2.
#[no_mangle]
pub unsafe extern "C" fn divisas(xy: *const f64, fim: *const i64, furo: *const u8, aneis: usize, x0: f64, y0: f64, p: f64, nx: usize, ny: usize, v: *mut f64, h: *mut f64) -> i32 {
    let (fim, furo) = (from_raw_parts(fim, aneis), from_raw_parts(furo, aneis));
    let (v, h) = (from_raw_parts_mut(v, (nx - 1) * ny), from_raw_parts_mut(h, nx * (ny - 1)));
    let xy = from_raw_parts(xy, 2 * fim.last().copied().unwrap_or(0) as usize);
    protegido(-1, || {
        let mut d = grade::Divisas::nova(x0, y0, p, nx, ny);
        chao::arestas(xy, fim, furo, |e| d.aresta(e));
        d.fechar(v, h);
        0
    })
}

/// Prepara o GND de uma camada para consultas rápidas.
/// # Safety
/// Mesmas regras de `cobertura`.
#[no_mangle]
pub unsafe extern "C" fn chao_novo(xy: *const f64, fim: *const i64, furo: *const u8, aneis: usize) -> *mut chao::Chao {
    let (fim, furo) = (from_raw_parts(fim, aneis), from_raw_parts(furo, aneis));
    let xy = from_raw_parts(xy, 2 * fim.last().copied().unwrap_or(0) as usize);
    protegido(std::ptr::null_mut(), || Box::into_raw(Box::new(chao::Chao::novo(xy, fim, furo))))
}

/// # Safety
/// `c` veio de `chao_novo` e não é usado depois.
#[no_mangle]
pub unsafe extern "C" fn chao_fim(c: *mut chao::Chao) {
    if !c.is_null() {
        drop(Box::from_raw(c));
    }
}

/// Distância do ponto até o cobre: 0 em cima dele, infinito além de `limite`.
/// # Safety
/// `c` veio de `chao_novo`.
#[no_mangle]
pub unsafe extern "C" fn chao_distancia(c: *const chao::Chao, x: f64, y: f64, limite: f64) -> f64 {
    let c = &*c;
    protegido(f64::INFINITY, || c.distancia(x, y, limite))
}

/// Caminho de retorno pelo GND. Devolve a quantidade de pontos gravados em `saida`, 0 se não há caminho, -1 em erro.
/// # Safety
/// `cs` tem `k` ponteiros de `chao_novo`; `ida` tem `2*n` itens; `saida` tem `2*cabe`.
#[no_mangle]
pub unsafe extern "C" fn volta(cs: *const *const chao::Chao, k: usize, ida: *const f64, n: usize, h: f64, margem: f64, saida: *mut f64, cabe: usize) -> i64 {
    let cs: Vec<&chao::Chao> = from_raw_parts(cs, k).iter().map(|c| &**c).collect();
    let (ida, saida) = (from_raw_parts(ida, 2 * n), from_raw_parts_mut(saida, 2 * cabe));
    protegido(-1, || {
        let ida: Vec<(f64, f64)> = ida.chunks_exact(2).map(|q| (q[0], q[1])).collect();
        let r = chao::volta(&cs, &ida, h, margem);
        if r.len() > cabe {
            return -1;
        }
        for (i, (x, y)) in r.iter().enumerate() {
            saida[2 * i] = *x;
            saida[2 * i + 1] = *y;
        }
        r.len() as i64
    })
}

/// Lê o texto do KiCad (parênteses aninhados) e devolve o mesmo conteúdo em JSON. `erro`: 1, parêntese sobrando; 2, arquivo cortado.
/// # Safety
/// `t` tem `n` bytes; `tam` e `erro` apontam para um item cada.
#[no_mangle]
pub unsafe extern "C" fn arvore(t: *const u8, n: usize, tam: *mut usize, erro: *mut i32) -> *mut u8 {
    let t = from_raw_parts(t, n);
    match protegido(Err(2), || arvore::para_json(t)) {
        Ok(v) => {
            let b = v.into_boxed_slice();
            *tam = b.len();
            *erro = 0;
            Box::into_raw(b) as *mut u8
        }
        Err(e) => {
            *tam = 0;
            *erro = e;
            std::ptr::null_mut()
        }
    }
}

/// # Safety
/// `p` e `n` vieram de `arvore`.
#[no_mangle]
pub unsafe extern "C" fn texto_fim(p: *mut u8, n: usize) {
    if !p.is_null() {
        drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, n)));
    }
}
