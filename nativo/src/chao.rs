//! GND de uma camada: distância até ele e caminho de retorno por ele.

use crate::grade::Grade;
use std::cmp::Ordering;
use std::collections::BinaryHeap;

/// Percorre as arestas com a área sólida sempre à esquerda, qualquer que seja o sentido do desenho.
pub fn arestas(xy: &[f64], fim: &[i64], furo: &[u8], mut f: impl FnMut([f64; 4])) {
    let mut ini = 0usize;
    for (&fim, &furo) in fim.iter().zip(furo) {
        let anel = &xy[2 * ini..2 * fim as usize];
        ini = fim as usize;
        let n = anel.len() / 2;
        if n < 3 {
            continue;
        }
        let p = |i: usize| (anel[2 * (i % n)], anel[2 * (i % n) + 1]);
        let (ox, oy) = p(0);
        let area: f64 = (0..n).map(|i| {
            let (a, b) = (p(i), p(i + 1));
            (a.0 - ox) * (b.1 - oy) - (b.0 - ox) * (a.1 - oy)
        }).sum();
        let direto = (area > 0.0) != (furo != 0);
        for i in 0..n {
            let (a, b) = if direto { (p(i), p(i + 1)) } else { (p(i + 1), p(i)) };
            if a != b {
                f([a.0, a.1, b.0, b.1]);
            }
        }
    }
}

const LADO: f64 = 1.0; // mm

pub struct Chao {
    e: Vec<[f64; 4]>,
    x0: f64,
    y0: f64,
    nx: usize,
    ny: usize,
    /// arestas que passam em cada quadrado de 1 mm
    ini: Vec<u32>,
    ids: Vec<u32>,
    /// arestas que passam em cada faixa de 1 mm em y
    fini: Vec<u32>,
    fids: Vec<u32>,
}

fn agrupar(n: usize, pares: impl Fn(&mut dyn FnMut(usize, u32))) -> (Vec<u32>, Vec<u32>) {
    let mut ini = vec![0u32; n + 1];
    pares(&mut |c, _| ini[c + 1] += 1);
    for i in 0..n {
        ini[i + 1] += ini[i];
    }
    let (mut pos, mut ids) = (ini.clone(), vec![0u32; ini[n] as usize]);
    pares(&mut |c, i| {
        ids[pos[c] as usize] = i;
        pos[c] += 1;
    });
    (ini, ids)
}

fn ao_segmento(x: f64, y: f64, e: &[f64; 4]) -> f64 {
    let (dx, dy) = (e[2] - e[0], e[3] - e[1]);
    let l2 = dx * dx + dy * dy;
    let t = if l2 > 0.0 { (((x - e[0]) * dx + (y - e[1]) * dy) / l2).clamp(0.0, 1.0) } else { 0.0 };
    let (px, py) = (x - e[0] - t * dx, y - e[1] - t * dy);
    px * px + py * py
}

impl Chao {
    pub fn novo(xy: &[f64], fim: &[i64], furo: &[u8]) -> Self {
        let mut e = Vec::with_capacity(xy.len() / 2);
        arestas(xy, fim, furo, |q| e.push(q));
        let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
        for q in &e {
            x0 = x0.min(q[0]);
            y0 = y0.min(q[1]);
            x1 = x1.max(q[0]);
            y1 = y1.max(q[1]);
        }
        if e.is_empty() {
            (x0, y0, x1, y1) = (0.0, 0.0, 0.0, 0.0);
        }
        let (nx, ny) = (((x1 - x0) / LADO) as usize + 1, ((y1 - y0) / LADO) as usize + 1);
        let faixa = |a: f64, b: f64, o: f64, n: usize| {
            let (a, b) = if a <= b { (a, b) } else { (b, a) };
            ((((a - o) / LADO) as usize).min(n - 1), (((b - o) / LADO) as usize).min(n - 1))
        };
        let (ini, ids) = agrupar(nx * ny, |f| {
            for (i, q) in e.iter().enumerate() {
                let (l0, l1) = faixa(q[1], q[3], y0, ny);
                for l in l0..=l1 {
                    // só a parte da aresta que está nesta faixa: aresta longa e inclinada não ocupa o retângulo inteiro
                    let (mut xa, mut xb) = (q[0], q[2]);
                    if l0 != l1 {
                        let x = |y: f64| q[0] + (q[2] - q[0]) * ((y - q[1]) / (q[3] - q[1])).clamp(0.0, 1.0);
                        (xa, xb) = (x(y0 + l as f64 * LADO), x(y0 + (l + 1) as f64 * LADO));
                    }
                    let (c0, c1) = faixa(xa.max(x0), xb.max(x0), x0, nx);
                    for c in c0..=c1 {
                        f(l * nx + c, i as u32);
                    }
                }
            }
        });
        let (fini, fids) = agrupar(ny, |f| {
            for (i, q) in e.iter().enumerate() {
                let (l0, l1) = faixa(q[1], q[3], y0, ny);
                for l in l0..=l1 {
                    f(l, i as u32);
                }
            }
        });
        Chao { e, x0, y0, nx, ny, ini, ids, fini, fids }
    }

    fn dentro(&self, x: f64, y: f64) -> bool {
        let l = (y - self.y0) / LADO;
        if self.e.is_empty() || l < 0.0 || l as usize >= self.ny || x < self.x0 {
            return false;
        }
        let l = l as usize;
        let mut d = false;
        for &i in &self.fids[self.fini[l] as usize..self.fini[l + 1] as usize] {
            let q = &self.e[i as usize];
            if (q[1] > y) != (q[3] > y) && x < q[0] + (y - q[1]) / (q[3] - q[1]) * (q[2] - q[0]) {
                d = !d;
            }
        }
        d
    }

    pub fn distancia(&self, x: f64, y: f64, limite: f64) -> f64 {
        if self.e.is_empty() {
            return f64::INFINITY;
        }
        if self.dentro(x, y) {
            return 0.0;
        }
        let cel = |v: f64, o: f64, n: usize| (((v - o) / LADO).floor().max(0.0) as usize).min(n - 1);
        let (c0, c1) = (cel(x - limite, self.x0, self.nx), cel(x + limite, self.x0, self.nx));
        let (l0, l1) = (cel(y - limite, self.y0, self.ny), cel(y + limite, self.y0, self.ny));
        let mut m = limite * limite;
        let mut achou = false;
        for l in l0..=l1 {
            for c in c0..=c1 {
                let k = l * self.nx + c;
                for &i in &self.ids[self.ini[k] as usize..self.ini[k + 1] as usize] {
                    let d = ao_segmento(x, y, &self.e[i as usize]);
                    if d <= m {
                        m = d;
                        achou = true;
                    }
                }
            }
        }
        if achou {
            m.sqrt()
        } else {
            f64::INFINITY
        }
    }

    /// Soma na grade só as faixas que ela alcança.
    fn na_grade(&self, g: &mut Grade) {
        let (a, b) = (((g.y0 - self.y0) / LADO).floor().max(0.0) as usize, ((g.y0 + g.ny as f64 * g.p - self.y0) / LADO).floor());
        if self.e.is_empty() || b < 0.0 || a >= self.ny {
            return;
        }
        for l in a..=(b as usize).min(self.ny - 1) {
            for &i in &self.fids[self.fini[l] as usize..self.fini[l + 1] as usize] {
                let q = self.e[i as usize];
                // a aresta aparece em toda faixa que toca: conta só na primeira visitada
                let primeira = (((q[1].min(q[3]) - self.y0) / LADO) as usize).max(a);
                if l == primeira {
                    g.aresta(q);
                }
            }
        }
    }
}

#[derive(PartialEq)]
struct No(f64, usize);
impl Eq for No {}
impl PartialOrd for No {
    fn partial_cmp(&self, o: &Self) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}
impl Ord for No {
    fn cmp(&self, o: &Self) -> Ordering {
        o.0.total_cmp(&self.0).then(o.1.cmp(&self.1)) // o menor sai primeiro
    }
}

/// Por onde a corrente volta: anda no GND de qualquer camada, grudada na trilha, contornando o que corta a malha.
/// Vai do fim da trilha até o começo. Vazio quando não há caminho.
pub fn volta(cs: &[&Chao], ida: &[(f64, f64)], h: f64, m: f64) -> Vec<(f64, f64)> {
    let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
    for &(x, y) in ida {
        x0 = x0.min(x);
        y0 = y0.min(y);
        x1 = x1.max(x);
        y1 = y1.max(y);
    }
    let (lx, ly) = (x1 - x0 + 2.0 * m, y1 - y0 + 2.0 * m);
    let p = (lx * ly / 14000.0).sqrt().max(0.25);
    let (nx, ny) = (((lx / p).ceil() as usize).max(2), ((ly / p).ceil() as usize).max(2));
    let (gx, gy) = (x0 - m, y0 - m);
    let mut livre = vec![false; nx * ny];
    let mut cob = vec![0f64; nx * ny];
    for c in cs {
        let mut g = Grade::nova(gx, gy, p, nx, ny);
        c.na_grade(&mut g);
        g.fechar(&mut cob);
        for (l, &v) in livre.iter_mut().zip(&cob) {
            *l |= v > 0.35;
        }
    }
    let centro = |i: usize| (gx + ((i % nx) as f64 + 0.5) * p, gy + ((i / nx) as f64 + 0.5) * p);
    let h2 = h.max(0.2).powi(2);
    let custo: Vec<f64> = (0..nx * ny).map(|i| {
        if !livre[i] {
            return 0.0;
        }
        let (x, y) = centro(i);
        let d2 = ida.windows(2).map(|q| ao_segmento(x, y, &[q[0].0, q[0].1, q[1].0, q[1].1])).fold(f64::INFINITY, f64::min);
        (1.0 + d2 / h2) * p
    }).collect();
    let perto = |q: (f64, f64)| {
        (0..nx * ny).filter(|&i| livre[i]).map(|i| {
            let (x, y) = centro(i);
            No((x - q.0).powi(2) + (y - q.1).powi(2), i)
        }).max().map(|n| n.1)
    };
    let (Some(ini), Some(fim)) = (perto(ida[ida.len() - 1]), perto(ida[0])) else {
        return vec![];
    };
    let mut dist = vec![f64::INFINITY; nx * ny];
    let mut ant = vec![usize::MAX; nx * ny];
    let mut fila = BinaryHeap::from([No(0.0, ini)]);
    dist[ini] = 0.0;
    const DIAG: f64 = std::f64::consts::SQRT_2;
    while let Some(No(d, i)) = fila.pop() {
        if i == fim {
            break;
        }
        if d > dist[i] {
            continue;
        }
        let (c, l) = ((i % nx) as isize, (i / nx) as isize);
        for (dc, dl, k) in [(1, 0, 1.0), (0, 1, 1.0), (-1, 0, 1.0), (0, -1, 1.0), (1, 1, DIAG), (-1, 1, DIAG), (1, -1, DIAG), (-1, -1, DIAG)] {
            let (c, l) = (c + dc, l + dl);
            if c < 0 || l < 0 || c >= nx as isize || l >= ny as isize {
                continue;
            }
            let v = l as usize * nx + c as usize;
            if !livre[v] {
                continue;
            }
            let nd = d + k * (custo[i] + custo[v]) / 2.0;
            if nd < dist[v] {
                dist[v] = nd;
                ant[v] = i;
                fila.push(No(nd, v));
            }
        }
    }
    if dist[fim].is_infinite() {
        return vec![];
    }
    let mut r = vec![centro(fim)];
    let mut i = fim;
    while ant[i] != usize::MAX {
        i = ant[i];
        r.push(centro(i));
    }
    r.reverse();
    r
}

#[cfg(test)]
mod testes {
    use super::*;

    /// quadrado de 10 mm com furo de 2 mm no meio; sentidos trocados de propósito
    fn placa() -> (Vec<f64>, Vec<i64>, Vec<u8>) {
        (vec![0., 0., 0., 10., 10., 10., 10., 0., 4., 4., 4., 6., 6., 6., 6., 4.], vec![4, 8], vec![0, 1])
    }

    #[test]
    fn distancia_dentro_fora_e_no_furo() {
        let (xy, f, h) = placa();
        let c = Chao::novo(&xy, &f, &h);
        assert_eq!(c.distancia(1.0, 1.0, 2.0), 0.0);
        assert!((c.distancia(5.0, 5.0, 2.0) - 1.0).abs() < 1e-12);
        assert!((c.distancia(11.5, 5.0, 2.0) - 1.5).abs() < 1e-12);
        assert!(c.distancia(13.0, 5.0, 2.0).is_infinite());
        assert!((c.distancia(-1.0, -1.0, 2.0) - 2f64.sqrt()).abs() < 1e-12);
    }

    #[test]
    fn area_exata_na_grade() {
        let (xy, f, h) = placa();
        for p in [0.3, 0.7, 1.0, 3.0] {
            let n = (14.0 / p) as usize + 1;
            let mut g = Grade::nova(-2.0, -2.0, p, n, n);
            arestas(&xy, &f, &h, |e| g.aresta(e));
            let mut s = vec![0.0; n * n];
            g.fechar(&mut s);
            assert!((s.iter().sum::<f64>() * p * p - 96.0).abs() < 1e-9, "passo {p}");
            // a grade cortada pela janela dá o mesmo valor na mesma célula
            let mut j = Grade::nova(-2.0 + p * 3.0, -2.0 + p * 2.0, p, n / 2, n / 2);
            Chao::novo(&xy, &f, &h).na_grade(&mut j);
            let mut t = vec![0.0; (n / 2) * (n / 2)];
            j.fechar(&mut t);
            for l in 0..n / 2 {
                for c in 0..n / 2 {
                    if l + 2 < n && c + 3 < n {
                        assert!((t[l * (n / 2) + c] - s[(l + 2) * n + c + 3]).abs() < 1e-9);
                    }
                }
            }
        }
    }

    #[test]
    fn retorno_contorna_o_furo() {
        let (xy, f, h) = placa();
        let c = Chao::novo(&xy, &f, &h);
        let r = volta(&[&c], &[(1.0, 5.0), (9.0, 5.0)], 0.2, 8.0);
        assert!(r.len() > 10 && (r[0].0 - 9.0).abs() < 0.3 && (r[r.len() - 1].0 - 1.0).abs() < 0.3);
        assert!(r.iter().all(|&(x, y)| !(x > 4.2 && x < 5.8 && y > 4.2 && y < 5.8)));
        assert!(volta(&[], &[(1.0, 5.0), (9.0, 5.0)], 0.2, 8.0).is_empty());
    }
}
