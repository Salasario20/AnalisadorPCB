//! Rede de condutâncias: o mesmo sistema serve para o calor (W/K) e para a queda de tensão (S).

/// Matriz simétrica guardada por linhas, sem a diagonal.
struct Linhas {
    ini: Vec<usize>,
    col: Vec<u32>,
    val: Vec<f64>,
}

fn montar(n: usize, a: &[i64], b: &[i64], g: &[f64]) -> Linhas {
    let mut ini = vec![0usize; n + 1];
    for (&i, &j) in a.iter().zip(b) {
        ini[i as usize + 1] += 1;
        ini[j as usize + 1] += 1;
    }
    for i in 0..n {
        ini[i + 1] += ini[i];
    }
    let mut pos = ini.clone();
    let mut par = vec![(0u32, 0f64); ini[n]];
    for ((&i, &j), &g) in a.iter().zip(b).zip(g) {
        let (i, j) = (i as usize, j as usize);
        par[pos[i]] = (j as u32, g);
        pos[i] += 1;
        par[pos[j]] = (i as u32, g);
        pos[j] += 1;
    }
    // coluna em ordem e ligações repetidas somadas: a decomposição abaixo depende disso
    let (mut col, mut val, mut novo) = (Vec::with_capacity(par.len()), Vec::with_capacity(par.len()), vec![0usize; n + 1]);
    for i in 0..n {
        let l = &mut par[ini[i]..ini[i + 1]];
        l.sort_unstable_by_key(|q| q.0);
        for &(j, g) in l.iter() {
            if j as usize == i {
                continue;
            }
            if col.len() > novo[i] && *col.last().unwrap() == j {
                *val.last_mut().unwrap() += g;
            } else {
                col.push(j);
                val.push(g);
            }
        }
        novo[i + 1] = col.len();
    }
    Linhas { ini: novo, col, val }
}

fn escalar(a: &[f64], b: &[f64]) -> f64 {
    // somas em 4 filas: o compilador usa instruções vetoriais
    let mut s = [0f64; 4];
    let (ca, cb) = (a.chunks_exact(4), b.chunks_exact(4));
    let resto: f64 = ca.remainder().iter().zip(cb.remainder()).map(|(x, y)| x * y).sum();
    for (x, y) in ca.zip(cb) {
        for k in 0..4 {
            s[k] += x[k] * y[k];
        }
    }
    s.iter().sum::<f64>() + resto
}

/// Gradiente conjugado com pré-condicionador de Cholesky incompleto, IC(0).
/// A matriz é de condutâncias (fora da diagonal, tudo negativo ou zero), caso em que a decomposição sempre existe.
#[allow(clippy::too_many_arguments)]
pub fn resolver(a: &[i64], b: &[i64], g: &[f64], diag: &[f64], fonte: &[f64], tol: f64, limite: usize, x: &mut [f64]) -> usize {
    let n = x.len();
    let m = montar(n, a, b, g);
    let mut d: Vec<f64> = (0..n).map(|i| diag[i] + m.val[m.ini[i]..m.ini[i + 1]].iter().sum::<f64>()).collect();
    for v in d.iter_mut() {
        if *v <= 0.0 {
            *v = 1.0; // nó solto: fica em zero
        }
    }
    // A grade só liga vizinhos, sem triângulos: em IC(0) apenas a diagonal muda.
    let mut inv = vec![0f64; n];
    for i in 0..n {
        let mut v = d[i];
        for k in m.ini[i]..m.ini[i + 1] {
            let j = m.col[k] as usize;
            if j >= i {
                break;
            }
            v -= m.val[k] * m.val[k] * inv[j];
        }
        inv[i] = 1.0 / if v > 1e-12 * d[i] { v } else { d[i] };
    }
    let corte: Vec<usize> = (0..n).map(|i| m.ini[i] + m.col[m.ini[i]..m.ini[i + 1]].partition_point(|&j| (j as usize) < i)).collect();
    let pre = |r: &[f64], z: &mut [f64]| {
        for i in 0..n {
            let mut s = r[i];
            for k in m.ini[i]..corte[i] {
                s += m.val[k] * z[m.col[k] as usize];
            }
            z[i] = s * inv[i];
        }
        for i in (0..n).rev() {
            let mut s = 0.0;
            for k in corte[i]..m.ini[i + 1] {
                s += m.val[k] * z[m.col[k] as usize];
            }
            z[i] += s * inv[i];
        }
    };
    x.fill(0.0);
    let mut r = fonte.to_vec();
    let alvo = tol * escalar(fonte, fonte).sqrt();
    let (mut z, mut q) = (vec![0f64; n], vec![0f64; n]);
    pre(&r, &mut z);
    let mut p = z.clone();
    let mut rz = escalar(&r, &z);
    for volta in 0..limite {
        if escalar(&r, &r).sqrt() <= alvo {
            return volta;
        }
        for i in 0..n {
            let mut s = d[i] * p[i];
            for k in m.ini[i]..m.ini[i + 1] {
                s -= m.val[k] * p[m.col[k] as usize];
            }
            q[i] = s;
        }
        let k = rz / escalar(&p, &q);
        for i in 0..n {
            x[i] += k * p[i];
            r[i] -= k * q[i];
        }
        pre(&r, &mut z);
        let novo = escalar(&r, &z);
        let beta = novo / rz;
        for i in 0..n {
            p[i] = z[i] + beta * p[i];
        }
        rz = novo;
    }
    limite
}

pub fn alcance(a: &[i64], b: &[i64], v: &mut [u8]) {
    let m = montar(v.len(), a, b, &vec![1.0; a.len()]);
    let mut fila: Vec<usize> = (0..v.len()).filter(|&i| v[i] != 0).collect();
    while let Some(i) = fila.pop() {
        for &j in &m.col[m.ini[i]..m.ini[i + 1]] {
            if v[j as usize] == 0 {
                v[j as usize] = 1;
                fila.push(j as usize);
            }
        }
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn tres_resistores_em_serie() {
        // 1 A entra na ponta de três resistores de 0,5 Ω; a outra ponta está presa em 0 V
        let mut x = [0.0; 4];
        resolver(&[0, 1, 2], &[1, 2, 3], &[2.0; 3], &[1e9, 0.0, 0.0, 0.0], &[0.0, 0.0, 0.0, 1.0], 1e-12, 100, &mut x);
        for (i, v) in x.iter().enumerate() {
            assert!((v - 0.5 * i as f64).abs() < 1e-6, "{x:?}");
        }
    }

    #[test]
    fn ligacao_repetida_soma_e_no_solto_fica_em_zero() {
        let mut x = [0.0; 3];
        resolver(&[0, 1], &[1, 0], &[1.0, 1.0], &[1e9, 0.0, 0.0], &[0.0, 1.0, 0.0], 1e-12, 100, &mut x);
        assert!((x[1] - 0.5).abs() < 1e-6 && x[2] == 0.0);
        let mut v = [1, 0, 0];
        alcance(&[0], &[1], &mut v);
        assert_eq!(v, [1, 1, 0]);
    }
}
