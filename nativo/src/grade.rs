//! Área exata de cobre em cada célula, sem amostragem.
//!
//! Cada aresta soma, na linha dela, a altura que ocupa; somando a linha da esquerda para a direita, sai a fração coberta.
//! É o método usado para desenhar letras com suavização.

pub struct Grade {
    pub x0: f64,
    pub y0: f64,
    pub p: f64,
    pub nx: usize,
    pub ny: usize,
    acc: Vec<f64>,
}

impl Grade {
    pub fn nova(x0: f64, y0: f64, p: f64, nx: usize, ny: usize) -> Self {
        Grade { x0, y0, p, nx, ny, acc: vec![0.0; (nx + 2) * ny] }
    }

    /// Aresta com a área sólida à esquerda de quem anda nela.
    pub fn aresta(&mut self, e: [f64; 4]) {
        let (x0, y0, x1, y1) = ((e[0] - self.x0) / self.p, (e[1] - self.y0) / self.p, (e[2] - self.x0) / self.p, (e[3] - self.y0) / self.p);
        if y0 == y1 {
            return;
        }
        // descendo, a área fica à direita da aresta (x maior): soma; subindo, subtrai
        let (s, xa, ya, xb, yb) = if y0 > y1 { (1.0, x1, y1, x0, y0) } else { (-1.0, x0, y0, x1, y1) };
        if yb <= 0.0 || ya >= self.ny as f64 {
            return;
        }
        let k = (xb - xa) / (yb - ya);
        let (de, ate) = (ya.max(0.0), yb.min(self.ny as f64));
        let mut y = de;
        let mut l = de as usize;
        while y < ate && l < self.ny {
            let y2 = ate.min((l + 1) as f64);
            self.trecho(l, xa + (y - ya) * k, xa + (y2 - ya) * k, s * (y2 - y));
            y = y2;
            l += 1;
        }
    }

    /// Pedaço de aresta dentro de uma linha, de x=a até x=b, com altura `h` (com sinal).
    fn trecho(&mut self, l: usize, a: f64, b: f64, h: f64) {
        let (a, b) = if a <= b { (a, b) } else { (b, a) };
        let (larg, base) = (self.nx as f64, l * (self.nx + 2));
        if a >= larg {
            return;
        }
        if b <= 0.0 {
            self.acc[base] += h;
            return;
        }
        if b - a < 1e-12 {
            let c = (a.max(0.0) as usize).min(self.nx);
            let f = a.max(0.0) - c as f64;
            self.acc[base + c] += h * (1.0 - f);
            self.acc[base + c + 1] += h * f;
            return;
        }
        let r = h / (b - a);
        if a < 0.0 {
            self.acc[base] += r * -a;
        }
        let (mut x, fim) = (a.max(0.0), b.min(larg));
        let mut c = x as usize;
        while x < fim && c < self.nx {
            let x2 = fim.min((c + 1) as f64);
            let (h, f) = (r * (x2 - x), (x + x2) / 2.0 - c as f64);
            self.acc[base + c] += h * (1.0 - f);
            self.acc[base + c + 1] += h * f;
            x = x2;
            c += 1;
        }
    }

    pub fn fechar(&self, saida: &mut [f64]) {
        for l in 0..self.ny {
            let mut s = 0.0;
            for c in 0..self.nx {
                s += self.acc[l * (self.nx + 2) + c];
                // resíduo de arredondamento não pode virar cobre
                saida[l * self.nx + c] = if s < 1e-9 { 0.0 } else { s.min(1.0) };
            }
        }
    }
}

/// Quanto de cada divisa entre células está coberto de cobre, de 0 a 1.
///
/// Usar isso como condutância entre vizinhos dá o valor certo em trilha de qualquer inclinação: em campo uniforme,
/// a corrente que cruza a divisa é proporcional ao cobre que está nela. Com a média de área, a trilha inclinada vira
/// uma escada e a resistência sai até duas vezes maior.
pub struct Divisas {
    x0: f64,
    y0: f64,
    p: f64,
    nx: usize,
    ny: usize,
    /// divisa entre a coluna c e a c+1, na linha l: ny linhas de nx-1
    v: Vec<f64>,
    /// divisa entre a linha l e a l+1, na coluna c: ny-1 linhas de nx
    h: Vec<f64>,
}

impl Divisas {
    pub fn nova(x0: f64, y0: f64, p: f64, nx: usize, ny: usize) -> Self {
        Divisas { x0, y0, p, nx, ny, v: vec![0.0; (nx - 1) * (ny + 1)], h: vec![0.0; (ny - 1) * (nx + 1)] }
    }

    /// Aresta com a área sólida à esquerda de quem anda nela.
    pub fn aresta(&mut self, e: [f64; 4]) {
        let q = [(e[0] - self.x0) / self.p, (e[1] - self.y0) / self.p, (e[2] - self.x0) / self.p, (e[3] - self.y0) / self.p];
        let (nx, ny) = (self.nx, self.ny);
        // para a direita, o cobre fica acima; para baixo, o cobre fica à direita
        cruzar(q[0], q[1], q[2], q[3], nx - 1, ny, 1.0, |r, l, w| self.v[l * (nx - 1) + r] += w);
        cruzar(q[1], q[0], q[3], q[2], ny - 1, nx, -1.0, |r, c, w| self.h[r * (nx + 1) + c] += w);
    }

    pub fn fechar(&self, v: &mut [f64], h: &mut [f64]) {
        let limpa = |s: f64| if s < 1e-9 { 0.0 } else { s.min(1.0) };
        let n = self.nx - 1;
        for r in 0..n {
            let mut s = 0.0;
            for l in 0..self.ny {
                s += self.v[l * n + r];
                v[l * n + r] = limpa(s);
            }
        }
        for r in 0..self.ny - 1 {
            let mut s = 0.0;
            for c in 0..self.nx {
                s += self.h[r * (self.nx + 1) + c];
                h[r * self.nx + c] = limpa(s);
            }
        }
    }
}

/// Retas em u = 1, 2, …, `retas` cruzadas pela aresta; em cada uma, o cobre começa (ou acaba) no ponto do cruzamento.
#[allow(clippy::too_many_arguments)]
fn cruzar(u0: f64, w0: f64, u1: f64, w1: f64, retas: usize, casas: usize, sinal: f64, mut soma: impl FnMut(usize, usize, f64)) {
    if u0 == u1 {
        return;
    }
    let (s, a, b) = if u1 > u0 { (sinal, u0, u1) } else { (-sinal, u1, u0) };
    // intervalo aberto de um lado, para o vértice em cima da reta contar uma vez só
    let mut r = a.ceil().max(1.0);
    while r < b && r <= retas as f64 {
        let w = (w0 + (r - u0) / (u1 - u0) * (w1 - w0)).max(0.0);
        if w < casas as f64 {
            let c = w as usize;
            let f = w - c as f64;
            soma(r as usize - 1, c, s * (1.0 - f));
            soma(r as usize - 1, c + 1, s * f);
        }
        r += 1.0;
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn divisas_de_um_retangulo() {
        // de (0,5; 0,25) a (2,5; 1,5) em células de 1 mm
        let mut d = Divisas::nova(0.0, 0.0, 1.0, 3, 2);
        for e in [[0.5, 0.25, 2.5, 0.25], [2.5, 0.25, 2.5, 1.5], [2.5, 1.5, 0.5, 1.5], [0.5, 1.5, 0.5, 0.25]] {
            d.aresta(e);
        }
        let (mut v, mut h) = (vec![0.0; 4], vec![0.0; 3]);
        d.fechar(&mut v, &mut h);
        assert_eq!(v, [0.75, 0.75, 0.5, 0.5]);
        assert_eq!(h, [0.5, 1.0, 0.5]);
    }
}
