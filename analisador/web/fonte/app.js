// Tela do programa. Todo texto vindo da placa entra por textContent, nunca como HTML.
import { Palco } from './palco.js';
import { Leitor } from './leitor.js';
import { Esquema } from './esquema.js';

const $ = (s) => document.querySelector(s);
const el = (tag, cls, txt, filhos = []) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; e.append(...filhos); return e; };
const n = (v, c = 1) => { const s = Number(v).toFixed(c).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, ''); return lingua === 'en' ? s : s.replace('.', ','); };
// textos: o português é a chave do catálogo; as lacunas da frase viram {0}, {1}…
let lingua = 'pt', catalogo = {};
const tr = (s, ...v) => { const m = typeof s === 'string' ? s : s.reduce((a, b, i) => `${a}{${i - 1}}${b}`); const x = catalogo[m] ?? m; return v.length ? x.replace(/\{(\d)\}/g, (_, i) => v[i]) : x; };
const CLASSE = { 'Corrigir': 'fora', 'Recomendação': 'atencao', 'Em avaliação': 'neutro', 'Ensaio': 'nao', 'Aceito': 'ok', 'Conforme': 'ok', 'Sem referência': 'neutro', 'Não se aplica': 'neutro' };
const ORDEM = ['Corrigir', 'Em avaliação', 'Recomendação', 'Ensaio', 'Aceito', 'Conforme', 'Não se aplica'];

let ponte, palco, R = null, filtro = null, seq = 0, conversa = [], iaPronta = false;
const espera = new Map();
const pedir = (metodo, args = {}) => new Promise((ok, no) => { const id = ++seq; espera.set(id, [ok, no]); ponte.pedir(id, metodo, JSON.stringify(args)); });
let tRecado;
function recado(t) { const r = $('#recado'); r.textContent = t; r.hidden = false; clearTimeout(tRecado); tRecado = setTimeout(() => { r.hidden = true; }, 3500 + t.length * 45); }
let tOcup, iniOcup;
function ocupado(t) {
  $('#espera').hidden = !t; $('#espera-t').textContent = t || ''; clearInterval(tOcup); $('#espera-s').textContent = '';
  if (t) { iniOcup = Date.now(); tOcup = setInterval(() => { const s = Math.round((Date.now() - iniOcup) / 1000); if (s > 2) $('#espera-s').textContent = `${s} s`; }, 500); }
}
const quadro = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 20)));
async function tentar(texto, f) { ocupado(texto); await quadro(); try { return await f(); } catch (e) { recado(e.message || String(e)); return null; } finally { ocupado(''); } }

// ---------- abrir ----------
let vez = 0;
async function abrir(caminho, denovo) {
  if (naEntrada) { if (caminho) { guardada = caminho; recado(tr('A placa será aberta assim que a conta for conectada.')); } return; }
  const antes = denovo && R ? R : null;
  const d = await tentar(antes ? tr('Arquivo alterado. Atualizando…') : tr('Lendo a placa…'), () => pedir('abrir', { caminho: caminho || '' }));
  if (!d || d.cancelado) return;
  const minha = ++vez; dispensar();
  $('#inicio').hidden = true; $('#trabalho').hidden = false; $('#b-pdf').hidden = false; filtro = null;
  if (!antes) { conversa = []; desenharConversa(); espera_ia(true); }
  await quadro();
  if (palco) { palco.medir(); await tentar(tr('Montando a visualização 3D…'), async () => palco.montar(JSON.parse(new TextDecoder().decode(await lerArquivo(d.cena))), !!antes)); }
  receber(d.resumo); fecharCartao(); abrirMapa(antes ? mapaAtual : ''); pecasReais(minha); carregarEsquema(!!antes);
  if (antes) {
    const n = R.claude.avaliando; recado(R.claude.velha ? tr('O circuito foi alterado. Execute a análise novamente.') : n ? tr('Placa atualizada. Concluindo os pontos alterados…') : tr('Placa atualizada.'));
    if (!R.claude.velha && n) reavaliar(minha);
  } else if (R.claude.pronta) { espera_ia(false); if (R.claude.traduzir && iaPronta) traduzir(); } else analisar(minha);
}
// as peças de verdade entram sem travar a tela: primeiro as que já estão prontas, depois os STEP do projeto e do KiCad instalado
let leitor = null;
async function pecasReais(minha) {
  const E = $('#estado-3d'); E.textContent = ''; semModelo = 0; leitor?.fechar(); leitor = null; if (!palco) return; const conta = () => minha === vez;
  const m = await pedir('pecas_3d').catch(() => null); if (!m || !conta()) return; $('#b-glb').hidden = m.usos.length > 0; if (!m.usos.length) return;
    if (m.prontos.length) { const b = new Uint8Array(await lerArquivo(m.url)); if (!conta()) return; palco.usarPecas(m.usos, m.prontos.map(([id, i, n]) => [id, b.subarray(i, i + n)])); } else palco.usarPecas(m.usos, []);
  const L = leitor = new Leitor(lerArquivo); let k = 0;
  for (const c of m.converter) {
    E.textContent = tr`Convertendo os modelos 3D… ${++k} de ${m.converter.length}`;
    try { const b = await L.converter(c.url); if (!conta()) return; palco.usarPecas(m.usos, [[c.id, b]]); if (b.length < 6e6) pedir('guardar_peca_3d', { chave: c.chave, dado: await b64(b) }).catch(() => {}); }
    catch (e) { if (!conta()) return; console.warn('peça 3D', c.url, e.message); }
  }
  L.fechar(); semModelo = palco.semModelo(); avisoModelos();
}
let semModelo = 0;
function avisoModelos() { const sem = semModelo; $('#estado-3d').textContent = sem ? sem === 1 ? tr('1 componente sem modelo 3D, com representação simplificada.') : tr`${sem} componentes sem modelo 3D, com representação simplificada.` : ''; }
const b64 = (u8) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',', 2)[1]); r.onerror = no; r.readAsDataURL(new Blob([u8])); });
// ---------- modelo do Claude: o nome escolhido aponta sempre para a versão mais nova da família ----------
const MODELOS = [['opus', 'Opus', 'Recomendado. Equilíbrio entre rigor e consumo do plano.'], ['sonnet', 'Sonnet', 'Menor consumo do plano. Indicado para placas simples.'], ['fable', 'Fable', 'Maior capacidade de análise e maior consumo do plano.']];
let modelo = 'opus', nMod = 0;
function pintarModelos(...onde) {
  for (const C of onde.length ? onde : document.querySelectorAll('.modelos')) {
    const g = `modelo-${++nMod}`, F = el('fieldset', 'modelos');
    F.append(el('legend', '', tr('Modelo do Claude')), el('div', 'op', null, MODELOS.map(([v, nome, texto]) => { const i = el('input'); i.type = 'radio'; i.name = g; i.value = v; i.checked = v === modelo; i.onchange = () => { escolherModelo(v); }; return el('label', '', null, [i, el('b', '', nome), el('span', '', tr(texto))]); })),
      el('p', 'suave', tr('É utilizada a versão mais recente disponível para a conta conectada.'))); C.replaceWith(F);
  }
}
function refazer() {
  const j = janela(tr('Refazer a análise'), tr('A análise guardada é substituída. Os aceites registrados pelo responsável são mantidos.')), M = el('div'), x = el('button', 'botao', tr('Cancelar')), ok = el('button', 'botao principal', tr('Refazer análise')); x.onclick = fechar;
  ok.onclick = async () => { fechar(); try { await pedir('ia_refazer'); } catch (e) { recado(e.message); return; } analisar(vez); }; j.append(M, el('div', 'acoes', null, [x, ok])); pintarModelos(M); ok.focus();
}
function escolherModelo(v, avisa) {
  modelo = opcoes.modelo = v; pedir('modelo', { modelo: v }).catch(() => {}); $('#s-modelo').value = v; for (const o of document.querySelectorAll('.modelos input')) o.checked = o.value === v;
  if (!avisa) return; const nome = MODELOS.find((m) => m[0] === v)[1];
  recado(!$('#analise').hidden ? tr`Modelo ${nome} selecionado. Vale a partir da próxima etapa da análise.` : R ? tr`Modelo ${nome} selecionado para as próximas perguntas. Para usar em toda a placa, selecione Refazer análise.` : tr`Modelo ${nome} selecionado.`);
}
// ---------- idioma ----------
let opcoes = {}, fixos = null;
const IDIOMAS = [['pt', 'Português'], ['en', 'English'], ['de', 'Deutsch']];
function textosFixos() {        // os textos do index.html, guardados em português
  const l = [], a = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (a.nextNode()) { const x = a.currentNode, s = x.data.trim(); if (s && !['SCRIPT', 'STYLE'].includes(x.parentNode.tagName)) { const [i, f] = x.data.split(s); l.push((c) => { x.data = i + (c[s] ?? s) + (f ?? ''); }); } }
  for (const e of document.querySelectorAll('[title],[placeholder],[aria-label]')) for (const k of ['title', 'placeholder', 'aria-label']) { const s = e.getAttribute(k); if (s) l.push((c) => e.setAttribute(k, c[s] ?? s)); }
  return l;
}
function ligarIdioma(l, cat) {
  fixos ??= textosFixos(); lingua = l; catalogo = cat; document.documentElement.lang = { pt: 'pt-BR', en: 'en', de: 'de' }[l]; for (const f of fixos) f(cat);
  $('#s-idioma').value = l; $('#s-modelo').value = modelo; document.title = R ? `${R.nome} · ${tr('Analisador de PCB')}` : tr('Analisador de PCB'); pintarModelos(); mostrarConta(); desenharConversa(); avisoModelos(); if (esq?.d) desenharDiferencas(esq.d.diferencas); else if (temEsquema === false && esq && R) carregarEsquema(true);
}
async function mudarIdioma(l) {
  $('#recado').hidden = true;
  const d = await tentar(tr('Aplicando o idioma…'), () => pedir('idioma', { idioma_: l })); if (!d) { $('#s-idioma').value = lingua; return; }
  opcoes.idioma = l; ligarIdioma(l, d.catalogo); situacaoIa(); if (!R || !d.resumo) return;
  const m = mapaAtual; fecharCartao(); receber(d.resumo); if (m) abrirMapa(m); if (R.claude.traduzir && iaPronta) await traduzir();
}
async function traduzir() {
  const minha = vez, r = await tentar(tr('Traduzindo os textos da análise…'), () => pedir('ia_traduzir')); if (!r || r.cancelado || minha !== vez) return false;
  const m = mapaAtual; receber(r.resumo); if (m) abrirMapa(m); return true;
}
// ---------- configurações ----------
async function escala(v) { v = Math.round(Math.min(2, Math.max(.6, v)) * 20) / 20; opcoes.escala = v; await pedir('escala', { valor: v }).catch(() => {}); const o = $('#esc-valor'); if (o) { o.textContent = `${Math.round(v * 100)} %`; $('#esc-barra').value = v * 100; } if (palco) { palco.medir(); if (R && !mapaAtual && $('#cartao').hidden) palco.vista('3d'); } }
function configurar() {
  const j = janela(tr('Configurações')), G = el('div', 'form config'), sel = (id, nome, ops, v, f, nota) => { const s = el('select'); s.id = id; for (const [a, b] of ops) { const o = el('option', '', b); o.value = a; o.selected = a === v; s.append(o); } s.onchange = () => f(s.value); G.append(el('label', 'campo', null, [el('span', '', nome), s, ...(nota ? [el('small', '', nota)] : [])])); };
  const barra = el('input'); Object.assign(barra, { type: 'range', min: 60, max: 200, step: 5, value: opcoes.escala * 100, id: 'esc-barra' }); barra.setAttribute('aria-label', tr('Escala da interface')); barra.onchange = () => escala(barra.value / 100); barra.oninput = () => { $('#esc-valor').textContent = `${barra.value} %`; };
  const bt = (t, nome, f) => { const b = el('button', 'botao', t); b.type = 'button'; b.title = nome; b.setAttribute('aria-label', nome); b.onclick = f; return b; }, val = el('b', '', `${Math.round(opcoes.escala * 100)} %`); val.id = 'esc-valor';
  G.append(el('div', 'campo inteiro', null, [el('span', '', tr('Escala da interface')), el('div', 'escala', null, [bt('−', tr('Diminuir'), () => escala(opcoes.escala - .1)), barra, bt('+', tr('Aumentar'), () => escala(opcoes.escala + .1)), val, bt(tr('Tamanho normal'), tr('Tamanho normal'), () => escala(1))]), el('small', '', tr('Atalhos: Ctrl e +, Ctrl e -, Ctrl e 0.'))]));
  sel('cf-idioma', tr('Idioma'), IDIOMAS, lingua, (v) => { fechar(); mudarIdioma(v).then(configurar); }, tr('Vale para a tela e para o relatório. A análise e os aceites são mantidos.'));
  sel('cf-modelo', tr('Modelo do Claude'), MODELOS.map((m) => [m[0], m[1]]), modelo, (v) => escolherModelo(v), tr('É utilizada a versão mais recente disponível para a conta conectada.'));
  sel('c-video', tr('Modo de vídeo'), [['opengl', 'OpenGL'], ['direto', 'Direct3D']], opcoes.video, (v) => pedir('video', { modo: v }).then(() => { opcoes.video = v; recado(tr('O modo de vídeo será aplicado na próxima abertura do programa.')); }).catch((x) => recado(x.message)), tr('Se a imagem 3D aparecer incompleta, escolha o outro modo.'));
  const ok = el('button', 'botao principal', tr('Fechar')); ok.onclick = fechar; j.append(G, el('div', 'acoes', null, [ok])); if (!$('#analise').hidden) j.querySelector('#cf-idioma').disabled = true;
}
// ---------- análise obrigatória: o resultado só aparece com todos os pontos concluídos ----------
let relAn = null, fimPrev = 0, iniAn = 0, fracao = 0;
const tempo = (s) => s >= 90 ? tr`${Math.round(s / 60)} minutos` : s >= 55 ? tr('1 minuto') : tr`${Math.max(5, Math.round(s / 5) * 5)} segundos`;
function espera_ia(liga) {
  $('#trabalho').classList.toggle('analisando', liga); $('#analise').hidden = !liga; $('#s-idioma').disabled = liga; $('#b-pdf').hidden = liga; $('#b-sch').hidden = liga || !R; $('#b-abrir').hidden = liga;
  if (!liga) { clearInterval(relAn); relAn = null; } if (liga) $('#an-etapas').replaceChildren(), $('#an-texto').replaceChildren(), $('#an-tempo').textContent = tr('Preparando a placa…'), $('#an-erro').hidden = true, $('#an-barra i').style.width = '0';
  if (palco) { palco.gMarcas && (palco.ver.marcas = !liga && $('#v-marcas').checked); palco.ver.nomes = !liga && $('#v-nomes').checked; palco.grupo && palco.aplicarVer(); palco.medir(); palco.girar(liga); if (!liga && palco.grupo) palco.vista('3d'); }
}
function relogioAn() {
  const falta = (fimPrev - Date.now()) / 1000, foi = (Date.now() - iniAn) / 1000, T = $('#an-tempo');
  T.replaceChildren(...(falta > 4 ? [tr('Tempo restante previsto: '), el('b', '', tempo(falta))] : [el('b', '', tr('Finalizando')), tr(' · A etapa atual está levando mais que o previsto.')]));
  // a barra nunca volta: a previsão pode crescer, o que já foi feito não
  fracao = Math.max(fracao, Math.min(0.97, foi / (foi + Math.max(falta, 6)))); $('#an-barra i').style.width = `${fracao * 100}%`; $('#an-barra').setAttribute('aria-valuenow', Math.round(fracao * 100));
}
function progresso(d) {
  if ($('#analise').hidden) return; fimPrev = Date.now() + d.resta * 1000; relogioAn();
  $('#an-etapas').replaceChildren(...d.etapas.map((e) => el('li', e.estado, null, [el('span', 'marca-et', e.estado === 'feito' ? '✓' : ''), el('span', '', e.nome)])));
  const X = $('#an-texto'); X.replaceChildren(); if (d.resumo) X.append(el('h3', '', tr('Descrição do circuito')), el('p', '', d.resumo)); for (const n of d.notas) X.append(el('p', '', n));
}
async function analisar(minha) {
  espera_ia(true); $('#analise h2').textContent = tr('Análise em andamento'); iniAn = Date.now(); fracao = 0; fimPrev = iniAn + 240e3; $('#an-cancela').hidden = false; clearInterval(relAn); relAn = setInterval(relogioAn, 1000);
  let r; try { r = await pedir('ia_analisar'); } catch (e) { if (minha === vez) await falhaAn(e.message); return; }
  if (minha !== vez) return; clearInterval(relAn); relAn = null;
  if (r.cancelado) { voltarInicio(); return; }
  $('#an-barra i').style.width = '100%'; receber(r.resumo); espera_ia(false);
  const n = R.claude.corrigir; recado(n ? (n === 1 ? tr('Análise concluída: 1 correção necessária.') : tr`Análise concluída: ${n} correções necessárias.`) : tr('Análise concluída: nenhuma correção necessária.'));
}
async function falhaAn(texto) {
  clearInterval(relAn); relAn = null; $('#analise h2').textContent = tr('Análise interrompida'); $('#an-tempo').textContent = ''; $('#an-cancela').hidden = true; for (const l of $('#an-etapas').children) if (l.className === 'fazendo') l.className = '';
  const st = await pedir('ia_situacao').catch(() => ({})), E = $('#an-erro'); E.hidden = false;
  const bt = (t, f, forte) => { const b = el('button', 'botao' + (forte ? ' principal' : ''), t); b.onclick = f; return b; }, M = el('div');
  E.replaceChildren(el('b', '', tr('Não foi possível concluir a análise')), el('p', '', texto), ...(st.conta ? [el('p', 'suave', tr`Conta conectada: ${st.conta}`)] : []),
    el('p', 'suave', tr('As etapas concluídas estão guardadas e não serão repetidas.')), M,
    el('div', 'acoes', null, [bt(tr('Tentar novamente'), () => analisar(vez), true), bt(tr('Trocar de conta'), () => { guardada = R.caminho; mostrarEntrada(); terminalIa('trocar'); }), bt(tr('Voltar ao início'), voltarInicio)])); pintarModelos(M);
}
function voltarInicio() { vez++; R = null; espera_ia(false); $('#trabalho').hidden = true; $('#b-pdf').hidden = $('#b-sch').hidden = true; $('#inicio').hidden = false; $('#nome-placa').textContent = ''; document.title = tr('Analisador de PCB'); mostrarConta(); listarRecentes(); }
async function reavaliar(minha) {
  try { const r = await pedir('ia_reavaliar'); if (minha !== vez || r.cancelado) return true; receber(r.resumo); if (mapaAtual) abrirMapa(mapaAtual); return true; } catch (e) { recado(tr`Os pontos alterados não foram concluídos. ${e.message}`); return false; }
}
function cartaoClaude() {
  const C = $('#claude'), c = R.claude; C.className = ''; C.hidden = !c.resumo; if (C.hidden) return;
  const bt = (t, f, forte) => { const b = el('button', 'botao' + (forte ? ' principal' : ''), t); b.onclick = f; return b; };
  C.replaceChildren();
  if (c.velha) { C.className = 'falta'; C.append(el('h3', '', tr('O circuito foi alterado')), el('p', '', tr('Os resultados correspondem à versão anterior.')), bt(tr('Analisar novamente'), () => analisar(vez), true)); return; }
  C.append(el('h3', '', tr('Descrição do circuito')), el('p', '', c.resumo));
  const mais = el('details', '', null, [el('summary', 'suave', tr('Características e premissas'))]);
  if (c.bons.length) mais.append(el('b', '', tr('Características positivas')), el('ul', '', null, c.bons.map((t) => el('li', '', t))));
  if (c.premissas.length) mais.append(el('b', '', tr('Premissas de cálculo')), el('ul', '', null, c.premissas.map((t) => el('li', '', t))));
  mais.append(el('small', '', c.modelos.length ? tr`Análise concluída em ${c.quando}, com ${c.modelos.join(' + ')}.` : tr`Análise concluída em ${c.quando}.`)); const rf = bt(tr('Refazer análise'), refazer); mais.append(el('div', '', null, [rf])); C.append(mais);
}
function receber(r) {
  R = r; cartaoClaude(); $('#nome-placa').textContent = r.arquivo; document.title = tr`${r.nome} · Analisador de PCB`;
  const l = [`${n(r.largura)} × ${n(r.altura)} mm`, (r.camadas > 1 ? tr`${r.camadas} camadas` : tr('1 camada')) + ` · ${n(r.espessura, 2)} mm${r.material ? ' · ' + r.material : ''}`, tr`${r.pecas} componentes · ${r.redes} redes`];
  $('#dados-placa').replaceChildren(...l.map((t) => el('div', '', t)));
  const A = $('#avisos'), av = r.avisos; A.hidden = !av.length; A.replaceChildren(el('summary', '', av.length === 1 ? tr('1 observação sobre o arquivo') : tr`${av.length} observações sobre o arquivo`), ...av.slice(0, 40).map((t) => el('p', '', t)));
  $('#c-ambiente').value = n(r.ambiente);
  const s = $('#c-cobre'), ops = [[17.5, `${n(.5)} oz (${n(17.5)} µm)`], [35, '1 oz (35 µm)'], [70, '2 oz (70 µm)'], [105, '3 oz (105 µm)']];
  if (!ops.some((o) => Math.abs(o[0] - r.cobre_um) < 0.5)) ops.push([r.cobre_um, `${n(r.cobre_um)} µm`]);
  s.replaceChildren(...ops.map(([v, t]) => { const o = el('option', '', t); o.value = v; o.selected = Math.abs(v - r.cobre_um) < 0.5; return o; }));
  const K = $('#correntes'); K.replaceChildren();
  for (const c of r.correntes) { const b = el('button', 'ficha larga', null, [el('b', '', c.total), el('span', '', c.rede)]); b.title = tr('Ver o cálculo'); b.onclick = () => abrirRede(c.rede); K.append(b); }
  if (!r.correntes.length) K.append(el('small', 'suave', tr('Nenhuma rede de alimentação identificada.')));
  palco?.marcar(r.itens); listar();
}
async function salvar(mud) { const d = await pedir('salvar', { mudancas: mud }); receber(d.resumo); if (mapaAtual) abrirMapa(mapaAtual); if (d.aviso) recado(d.aviso); if (R.claude.pronta && R.claude.avaliando) reavaliar(vez); }

// ---------- esquema ao lado da placa: o que é clicado em um aparece no outro ----------
let esq = null, doEsquema = false, vezEsq = 0, temEsquema = false;
function destacar(o) { palco?.realcar(o); esq?.realcar(o, !doEsquema); }
function clicarNoEsquema(a) {
  doEsquema = true;
  try { if (mapaAtual && (a.peca || a.rede)) { noMapa(a); esq.realcar({ pecas: a.peca ? [a.peca] : [], redes: a.rede ? [a.rede] : [] }, false); } else if (a.peca) abrirPeca(a.peca, true); else if (a.rede) abrirRede(a.rede, true); else fecharCartao(); } finally { doEsquema = false; }
}
function verEsquema(liga, grava = true) {
  if (grava) { opcoes.esquema = liga; pedir('ver_esquema', { aberto: liga }).catch(() => {}); }
  $('#trabalho').classList.toggle('com-esquema', liga); $('#esquema').hidden = $('#divisoria').hidden = !liga; $('#b-sch').setAttribute('aria-pressed', liga); $('#trabalho').classList.remove('lateral'); barra(opcoes.lateral !== false, false); dividir(opcoes.divisoria, false); palco?.medir(); esq?.medir();
}
// com o esquema aberto, a barra da esquerda continua ao lado dele; em janela estreita ela abre por cima
const LARGA = matchMedia('(min-width:1251px)');
function barra(v, grava = true) { opcoes.lateral = v; $('#trabalho').classList.toggle('sem-barra', !v); if (grava) pedir('ver_esquema', { lateral: v }).catch(() => {}); }
function dividir(v, grava = true) { v = opcoes.divisoria = Math.min(.75, Math.max(.2, v || .5)); $('#meio').style.setProperty('--div', `${v * 100}fr`); $('#meio').style.setProperty('--resto', `${(1 - v) * 100}fr`); if (grava) pedir('ver_esquema', { divisoria: v }).catch(() => {}); }
async function carregarEsquema(manter, escolher = false) {
  const eu = ++vezEsq, minha = vez, A = $('#esq-aviso'); if (!manter && !escolher) { esq.usar(null); temEsquema = false; $('#esq-dif').hidden = $('#esq-folha').hidden = true; $('#esq-nome').textContent = ''; verEsquema(false, false); }
  let d = null, erro = ''; try { const r = await pedir('esquema', { escolher }); if (r.cancelado) return; if (r.url) d = JSON.parse(new TextDecoder().decode(await lerArquivo(r.url))); } catch (e) { erro = e.message; }
  if (eu !== vezEsq || minha !== vez) return; if (erro && (manter || escolher) && esq.d) { recado(erro); return; }
  temEsquema = !!d; esq.usar(d, manter); A.hidden = !!d;
  if (!d) {
    const b = el('button', 'botao principal', tr('Abrir esquema')); b.onclick = () => carregarEsquema(false, true); $('#esq-nome').textContent = tr('Esquema');
    A.replaceChildren(el('b', '', erro ? tr('O esquema não foi aberto') : tr('Nenhum esquema encontrado ao lado da placa')), el('p', '', erro || tr('Escolha o arquivo do esquema deste projeto: .kicad_sch, .SchDoc, .PrjPcb ou .sch do Eagle. Ele também é aberto somente para leitura.')), b);
  } else {
    $('#esq-nome').textContent = d.arquivo; $('#esq-nome').title = d.arquivo; desenharDiferencas(d.diferencas); pintarFolhas();
    if (R && !$('#cartao').hidden && palco?.ultimo) esq.realcar(palco.ultimo, false);
  }
  if ((d && opcoes.esquema) || escolher) verEsquema(true, escolher); else if (manter && !d) verEsquema(false, false);
}
function pintarFolhas() {
  const S = $('#esq-folha'); if (!esq?.d) return; const l = esq.d.folhas, com = new Set(esq.sel.pecas.size || esq.sel.redes.size ? esq.folhasDe() : []); S.hidden = l.length < 2; if (S.hidden) return;
  S.replaceChildren(...l.map((f, i) => { const o = el('option', '', (com.has(i) ? '● ' : '') + f.nome); o.value = i; o.selected = i === esq.n; return o; })); S.title = com.size ? tr('O ponto marca as folhas que contêm a seleção.') : '';
}
function desenharDiferencas(d) {
  const D = $('#esq-dif'), n = d.so_esquema.length + d.so_placa.length + d.pinos.length; D.hidden = !n; D.open = false; if (!n) return; const [S, C] = D.children, l = [];
  S.textContent = n === 1 ? tr('1 diferença entre o esquema e a placa') : tr`${n} diferenças entre o esquema e a placa`;
  if (d.so_esquema.length) l.push(el('p', '', tr`Somente no esquema: ${d.so_esquema.slice(0, 40).join(', ')}`)); if (d.so_placa.length) l.push(el('p', '', tr`Somente na placa: ${d.so_placa.slice(0, 40).join(', ')}`));
  for (const p of d.pinos.slice(0, 30)) l.push(el('p', '', tr`${p.ref} pino ${p.pino}: rede ${p.placa} na placa e ${p.esquema} no esquema`)); l.push(el('p', 'suave', tr('Atualize a placa a partir do esquema no programa de projeto.'))); C.replaceChildren(...l);
}
function ligarEsquema() {
  esq = new Esquema($('#esq-tela'), clicarNoEsquema, pintarFolhas); $('#esq-folha').onchange = (e) => esq.trocar(+e.target.value); $('#esq-caber').onclick = () => esq.ajustar(); $('#esq-abrir').onclick = () => carregarEsquema(false, true).then(() => {}); $('#esq-fechar').onclick = () => verEsquema(false);
  $('#b-sch').onclick = () => verEsquema($('#esquema').hidden);
  const D = $('#divisoria'), M = $('#meio'); let arrasta = false; D.onpointerdown = (e) => { arrasta = true; D.setPointerCapture(e.pointerId); e.preventDefault(); }; D.onpointerup = D.onpointercancel = () => { if (arrasta) { arrasta = false; dividir(opcoes.divisoria); } };
  D.onpointermove = (e) => { if (!arrasta) return; const b = M.getBoundingClientRect(); dividir(M.classList.contains('empilha') ? (e.clientY - b.top) / b.height : (e.clientX - b.left) / b.width, false); }; D.ondblclick = () => dividir(.5);
  D.onkeydown = (e) => { const s = { ArrowLeft: -.05, ArrowUp: -.05, ArrowRight: .05, ArrowDown: .05 }[e.key]; if (s) { e.preventDefault(); dividir(opcoes.divisoria + s); } };
  new ResizeObserver(() => M.classList.toggle('empilha', M.clientWidth < 720)).observe(M);
}

// ---------- lista ----------
function listar() {
  const F = $('#filtros'); F.replaceChildren();
  for (const v of ORDEM) if (R.contagem[v]) {
    const b = el('button', `f-${CLASSE[v]}${filtro === v ? ' ativa' : ''}`, `${tr(v)}: ${R.contagem[v]}`); b.setAttribute('aria-pressed', filtro === v);
    b.onclick = () => { filtro = filtro === v ? null : v; listar(); }; F.append(b);
  }
  const L = $('#itens'); L.replaceChildren(); const vis = R.itens.filter((i) => !filtro || i.veredito === filtro);
  for (const [g, nome] of Object.entries(R.grupos)) {
    const it = vis.filter((i) => i.regra === g); if (!it.length) continue;
    L.append(el('div', 'grupo', nome));
    const ruins = filtro ? it : it.filter((i) => !['Conforme', 'Aceito', 'Não se aplica'].includes(i.veredito)), bons = filtro ? [] : it.filter((i) => !ruins.includes(i));
    for (const i of ruins.slice(0, 200)) L.append(botaoItem(i));
    if (ruins.length > 200) L.append(el('p', 'suave', tr`Mais ${ruins.length - 200} itens. Todos constam no relatório.`));
    if (bons.length > 6) { const b = el('button', 'botao largo recolhe', tr`Ver ${bons.length} itens conformes ou aceitos`); b.onclick = () => b.replaceWith(...bons.map(botaoItem)); L.append(b); } else L.append(...bons.map(botaoItem));
  }
  if (!vis.length) L.append(el('p', 'suave', tr('Nenhum item nesta situação.')));
}
function botaoItem(i) {
  const b = el('button', 'item', null, [el('span', `num b-${CLASSE[i.veredito]}`, i.id.slice(1)), el('span', '', null, [el('b', '', i.titulo), el('span', '', i.valor)])]);
  b.title = tr(i.veredito); b.setAttribute('aria-label', `${tr(i.veredito)}: ${i.titulo}. ${i.valor}`); b.onclick = () => abrirItem(i.id); return b;
}

// ---------- cartões ----------
function fecharCartao() { $('#cartao').hidden = true; $('#lista').hidden = false; destacar(); }
function novoCartao() {
  if (mapaAtual) abrirMapa('');
  mostrarAba('res'); const c = $('#cartao'); c.replaceChildren(); c.hidden = false; $('#lista').hidden = true; c.scrollTop = 0;
  const v = el('button', 'botao', tr('‹ Voltar para a lista')); v.onclick = fecharCartao; c.append(v); return c;
}
const linhas = (ls) => { const d = el('dl', 'linhas'); for (const [a, b] of ls) if (b) d.append(el('dt', '', a), el('dd', '', b)); return d; };
function fichas(titulo, todas, abre) { const lista = todas.slice(0, 60); if (!lista.length) return []; if (todas.length > 60) titulo += ' ' + tr`(60 de ${todas.length})`; return [el('h3', '', titulo), el('div', 'fichas', null, lista.map((x) => { const b = el('button', 'ficha', x); b.onclick = () => abre(x); return b; }))]; }
function abrirItem(id) {
  const i = R.itens.find((x) => x.id === id); if (!i) return; const c = novoCartao();
  c.append(el('h2', '', i.titulo), el('p', 'suave', R.grupos[i.regra]), el('div', 'selo-item', null, [el('span', `veredito b-${CLASSE[i.veredito]}`, tr(i.veredito))]));
  c.append(linhas([[i.regra === 'claude' ? tr('Pontos') : tr('Resultado'), i.valor], [tr('Critério'), i.limite], [tr('Origem'), i.etiqueta], [tr('Referência'), i.fonte]]), el('h3', '', tr('Fundamentação técnica')), el('p', '', i.motivo));
  if (i.justificativa) c.append(el('div', 'justo', null, [el('h3', '', tr('Justificativa do aceite')), el('p', '', i.justificativa)]));
  if (i.veredito === 'Corrigir' && i.conserto) c.append(el('div', 'conserto', null, [el('h3', '', tr('Correção recomendada')), el('p', '', i.conserto)]));
  if (i.veredito === 'Recomendação' && i.conserto) c.append(el('div', 'justo', null, [el('h3', '', tr('Melhoria proposta')), el('p', '', i.conserto), el('p', 'suave', tr('Não impede a fabricação.'))]));
  if (i.veredito === 'Ensaio') c.append(el('div', 'justo', null, [el('h3', '', tr('Ensaio no protótipo')), el('p', '', i.ensaio)]));
  c.append(...fichas(tr('Componentes'), i.pecas, abrirPeca), ...fichas(tr('Redes'), i.redes, abrirRede));
  const p = el('button', 'botao', tr('Perguntar ao Claude')); p.onclick = () => { mostrarAba('ia'); $('#ia-texto').value = tr`Sobre "${i.titulo}" (${i.valor}): `; $('#ia-texto').focus(); }; const ac = [p];
  if (['Corrigir', 'Recomendação', 'Ensaio'].includes(i.veredito)) { const a = el('button', 'botao', tr('Aceitar com justificativa')); a.onclick = () => aceitar(i); ac.push(a); }
  if (i.aceite) { const a = el('button', 'botao', tr('Remover aceite')); a.onclick = () => salvar([{ grupo: 'aceite', alvo: i.id, texto: '' }]).then(fecharCartao).catch((e) => recado(e.message)); ac.push(a); }
  c.append(el('div', 'acoes', null, ac));
  destacar({ redes: i.redes, pecas: i.pecas, linha: i.linha, id: i.id, vidro: ['retorno', 'largura'].includes(i.regra) }); palco?.enquadrar(i);
}
function aceitar(i) {
  const j = janela(tr('Aceitar com justificativa'), tr`${i.titulo}. O item passa para a situação Aceito, e a justificativa consta no relatório como registrada pelo responsável.`);
  const t = el('textarea'); t.setAttribute('aria-label', tr('Justificativa técnica')); t.placeholder = tr('Justificativa técnica'); const er = el('p', 'erro-campo'), x = el('button', 'botao', tr('Cancelar')), ok = el('button', 'botao principal', tr('Registrar')); x.onclick = fechar;
  ok.onclick = async () => { if (!t.value.trim()) { er.textContent = tr('Informe a justificativa técnica.'); return; } try { await salvar([{ grupo: 'aceite', alvo: i.id, texto: t.value }]); fechar(); fecharCartao(); } catch (e) { er.textContent = e.message; } };
  j.append(t, er, el('div', 'acoes', null, [x, ok])); t.focus();
}
function campos(c, d, volta) {
  if (!d.campos.length) return; c.append(el('h3', '', tr('Parâmetros de cálculo')));
  const ent = [];
  for (const f of d.campos) {
    const inp = el('input'); inp.value = f.texto; inp.placeholder = f.padrao || tr('Não informado'); inp.inputMode = 'decimal'; ent.push([f, inp]);
    const l = el('label', 'campo valor-ed', null, [el('span', '', f.rotulo), el('div', 'duo', null, [inp, el('span', '', f.unidade)])]);
    if (f.etiqueta) l.append(el('small', '', `${f.etiqueta}: ${f.fonte}`)); c.append(l);
  }
  const b = el('button', 'botao principal', tr('Salvar e recalcular'));
  b.onclick = async () => {
    const m = ent.filter(([f, i]) => i.value.trim() !== f.texto).map(([f, i]) => ({ grupo: f.grupo, alvo: f.alvo, campo: f.campo, texto: i.value })); if (!m.length) return recado(tr('Nenhum valor foi alterado.'));
    try { await salvar(m); volta(); recado(tr('Valores gravados e recalculados.')); } catch (e) { recado(e.message); }
  };
  const ac = el('div', 'acoes', null, [b]);
  if (d.pode_ia) { const a = el('button', 'botao', tr('Consultar datasheet')); a.onclick = () => datasheet(d, volta); ac.append(a); }
  c.append(ac);
}
async function abrirPeca(ref, esquema = doEsquema) {
  const d = await pedir('peca', { ref }).catch((e) => recado(e.message)); if (!d) return; const c = novoCartao();
  c.append(el('h2', '', d.titulo), el('p', 'suave', [d.funcao, d.tipo, d.encapsulamento, d.lado === 'topo' ? tr('Face superior') : tr('Face inferior')].filter(Boolean).join(' · ')));
  if (d.datasheet) { const a = el('button', 'botao', tr('Abrir datasheet')); a.onclick = () => pedir('link', { url: d.datasheet }); c.append(el('div', 'acoes', null, [a])); }
  itensDe(c, d.itens); campos(c, d, () => abrirPeca(ref));
  const pinos = d.pinos.filter((p) => p[1]); if (pinos.length) { c.append(el('h3', '', tr('Pinos conectados')), el('div', 'fichas', null, pinos.slice(0, 120).map(([a, r]) => { const b = el('button', 'ficha', `${a}: ${r}`); b.onclick = () => abrirRede(r); return b; }))); }
  const q = palco?.pecas.get(ref)?.p; palco?.realcar({ pecas: [ref] }); esq?.realcar({ pecas: [ref] }, !esquema); if (q) palco.focar(q.x, q.y, q.lado, Math.max(6, q.w, q.d));
}
async function abrirRede(rede, esquema = doEsquema, mover = true) {
  const d = await pedir('rede', { rede }).catch((e) => recado(e.message)); if (!d) return; const c = novoCartao();
  c.append(el('h2', '', d.titulo), el('p', 'suave', d.tipo), linhas(d.linhas)); if (d.corrente) {
    const k = d.corrente; c.append(el('h3', '', k.digitado ? tr`Corrente informada: ${k.total}` : tr`Corrente máxima: ${k.total}`), el('p', 'suave', k.digitado ? tr('Soma do consumo máximo dos componentes:') : tr('Soma do consumo máximo dos componentes em operação simultânea:')));
    c.append(...k.linhas.map((x) => { const b = el('button', 'item', null, [el('span', 'mA', x.valor), el('span', '', null, [el('b', '', `${x.ref}: ${x.texto}`), el('span', '', x.fonte)])]); b.onclick = () => abrirPeca(x.ref); return b; }));
    if (k.externas.length) c.append(el('p', 'suave', tr`As cargas externas ligadas em ${k.externas.join(', ')} não estão incluídas.`));
  }
  itensDe(c, d.itens); campos(c, d, () => abrirRede(rede)); c.append(...fichas(tr('Componentes ligados'), d.ligadas, abrirPeca));
  palco?.realcar({ redes: [rede] }); if (mover) palco?.mostrarRede(rede); esq?.realcar({ redes: [rede] }, !esquema);
}
function itensDe(c, ids) { const l = R.itens.filter((i) => ids.includes(i.id)); if (!l.length) return; c.append(el('h3', '', tr('Verificações relacionadas')), ...l.map(botaoItem)); }

// ---------- janelas ----------
let focoAntes;
function janela(titulo, texto) { focoAntes = document.activeElement; const j = $('#janela'); j.replaceChildren(Object.assign(el('h2', '', titulo), { id: 'jan-t' })); if (texto) j.append(el('p', '', texto)); $('#fundo').hidden = false; return j; }
let aoFechar = null;
function fechar() { $('#fundo').hidden = true; focoAntes?.focus?.(); const f = aoFechar; aoFechar = null; f?.(); }
function dispensar() { if (!$('#fundo').hidden) fechar(); }
function conferir(ref, sugestoes, volta, fim) {
  const k = janela(tr('Valores encontrados no datasheet'), tr`${ref}: confirme os valores antes de aplicá-los.`), ent = []; aoFechar = fim;
  for (const c of sugestoes) {
    const m = el('input'); m.type = 'checkbox'; m.checked = c.conferido; const i = el('input'); i.value = n(c.valor, 3);
    k.append(el('div', 'pend', null, [el('label', 'marca', null, [m, el('span', '', null, [el('div', '', c.rotulo), el('small', '', c.fonte), el('small', '', c.trecho ? `“${c.trecho}”` : ''), el('small', c.conferido ? 'f-ok' : 'sem', c.conferido ? tr('Trecho localizado na página indicada') : tr('Trecho não localizado. Confirme no datasheet antes de aplicar'))])]), el('div', 'duo', null, [i, el('span', '', c.unidade)])])); ent.push([c, m, i]);
  }
  const er = el('p', 'erro-campo'), ok = el('button', 'botao principal', tr('Aplicar selecionados')), x = el('button', 'botao', tr('Descartar')); x.onclick = fechar;
  ok.onclick = async () => { try { const m = ent.filter((e) => e[1].checked).map(([c, , i]) => ({ grupo: 'peca', alvo: ref, campo: c.campo, texto: i.value, origem: 'lido pelo Claude', fonte: c.fonte })); if (m.length) await salvar(m); fechar(); volta(); } catch (e) { er.textContent = e.message; } };
  k.append(er, el('div', 'acoes', null, [x, ok]));
}
async function datasheet(d, volta) {
  const st = await pedir('ia_situacao'); if (st.estado !== 'pronto') { mostrarAba('ia'); return; }
  const j = janela(tr`Consultar datasheet do ${d.ref}`, tr('Os valores são apresentados com a página de origem e só entram no cálculo após a confirmação.'));
  const pdf = el('button', 'botao principal', tr('Selecionar PDF')), web = el('button', 'botao', tr('Buscar na internet')), nao = el('button', 'botao', tr('Cancelar')); nao.onclick = fechar;
  const ir = async (modo) => {
    fechar(); const s = await tentar(tr('Consultando o datasheet. A operação pode levar alguns minutos…'), () => pedir('ia_datasheet', { ref: d.ref, modo })); if (!s || s.cancelado) return;
    conferir(d.ref, s.sugestoes, volta);
  };
  pdf.onclick = () => ir('pdf'); web.onclick = () => ir('web'); j.append(el('div', 'acoes', null, [nao, web, pdf]));
}

// ---------- Claude ----------
function mostrarAba(a) {
  $('#p-res').hidden = a !== 'res'; $('#p-ia').hidden = a !== 'ia'; $('#aba-res').classList.toggle('ativa', a === 'res'); $('#aba-ia').classList.toggle('ativa', a === 'ia');
  if (a === 'ia') situacaoIa();
}
// ---------- entrada: primeiro o login, depois a placa ----------
let naEntrada = false, guardada = null;
function mostrarEntrada() { naEntrada = true; if (R) { vez++; R = null; espera_ia(false); $('#trabalho').hidden = true; $('#b-pdf').hidden = $('#b-sch').hidden = true; } $('#entrada').hidden = false; $('#inicio').hidden = true; $('#b-abrir').hidden = true; $('#entrada-ia').append($('#ia-estado')); }
function sairDaEntrada() {
  if (!naEntrada && !$('#inicio').hidden) return; naEntrada = false; $('#entrada').hidden = true; $('#b-abrir').hidden = false; $('#p-ia').insertBefore($('#ia-estado'), $('#ia-form'));
  if (!R) $('#inicio').hidden = false; mostrarConta(); const g = guardada; guardada = null; if (g) abrir(g);
}
let iaTestada = false, relIa = null, iaEsperando = '', conta = '', saiu = false;
function mostrarConta() { $('#conta').hidden = !iaPronta; $('#conta span').textContent = conta ? tr`Conta do Claude: ${conta}` : tr('Conta do Claude conectada'); $('#conta button').onclick = () => { mostrarEntrada(); terminalIa('trocar'); }; }
async function situacaoIa(calado) {
  const E = $('#ia-estado'); if (!iaPronta && !calado) E.textContent = tr('Verificando o Claude Code…');
  const s = await pedir('ia_situacao').catch((e) => ({ estado: 'erro', texto: e.message })); const antes = iaPronta; if (iaEsperando === 'trocar') { if (s.estado === 'deslogado') saiu = true; if (!saiu && (s.estado !== 'pronto' || (s.conta || '') === conta)) return; } iaPronta = s.estado === 'pronto'; if (iaPronta) conta = s.conta || '';
  if (iaPronta && iaEsperando) { iaEsperando = ''; clearInterval(relIa); relIa = null; await testarIa(); return; }
  if (calado && !iaPronta) { if (iaEsperando === 'instalar' && s.estado === 'deslogado') iaEsperando = 'entrar'; else return; }
  desenharIa(s);
}
function desenharIa(s, nota) {
  const E = $('#ia-estado'); E.replaceChildren(el('div', nota ? 'f-ok' : '', nota || s.texto)); const ac = el('div', 'acoes'); ac.style.marginTop = '10px';
  const bt = (t, acao, forte) => { const b = el('button', 'botao' + (forte ? ' principal' : ''), t); b.type = 'button'; b.onclick = () => terminalIa(acao); ac.append(b); };
  if (s.estado === 'ausente') bt(tr('Instalar o Claude Code e conectar'), 'instalar', true);
  if (s.estado === 'deslogado') { bt(tr('Conectar conta do Claude'), 'entrar', true); bt(tr('Conectar conta da API'), 'entrar_api'); }
  if (s.estado === 'antigo' || s.estado === 'erro') bt(tr('Atualizar o Claude Code'), 'atualizar', true);
  if (s.estado !== 'pronto') { const v = el('button', 'botao', tr('Verificar novamente')); v.type = 'button'; v.onclick = () => situacaoIa(); ac.append(v); E.append(ac); }
  else if (!iaTestada) { const v = el('button', 'botao', tr('Testar')); v.type = 'button'; v.onclick = testarIa; const t = el('button', 'botao', tr('Trocar de conta')); t.type = 'button'; t.onclick = () => terminalIa('trocar'); ac.append(v, t); E.append(ac); }
  $('#ia-texto').disabled = !iaPronta; $('#ia-form button').disabled = !iaPronta; $('#ia-form').hidden = !iaPronta;
}
async function terminalIa(acao) {
  try { await pedir('ia_terminal', { acao }); } catch (e) { recado(e.message); return; }
  iaEsperando = acao; saiu = false; if (acao === 'trocar') iaTestada = false; const E = $('#ia-estado');
  E.replaceChildren(el('div', '', acao === 'instalar' ? tr('O instalador oficial foi aberto em uma janela do terminal. Ao final, o navegador abre a página de login.') : acao === 'atualizar' ? tr('Atualização em andamento na janela do terminal.') : acao === 'trocar' ? tr('A conta atual será desconectada. Selecione a outra conta na página aberta no navegador. A troca também vale para o Claude Code no terminal e no VS Code.') : tr('Conclua o login na página aberta no navegador.')), el('div', '', tr('A conexão é detectada automaticamente.')));
  const v = el('button', 'botao', tr('Cancelar espera')); v.type = 'button'; v.style.marginTop = '10px'; v.onclick = () => { clearInterval(relIa); relIa = null; iaEsperando = ''; situacaoIa(); }; E.append(v);
  clearInterval(relIa); let ocup = false; const ini = Date.now();
  relIa = setInterval(async () => { if (ocup) return; ocup = true; try { await situacaoIa(true); } finally { ocup = false; } if (Date.now() - ini > 15 * 60e3) { clearInterval(relIa); relIa = null; iaEsperando = ''; situacaoIa(); } }, 4000);
}
async function testarIa() {
  $('#ia-estado').textContent = tr('Testando a conexão…');
  try { await pedir('ia_testar'); iaTestada = true; desenharIa({ estado: 'pronto' }, tr('Conexão verificada.')); if (naEntrada) { recado(tr('Conta do Claude conectada.')); sairDaEntrada(); return; } $('#ia-texto').focus(); }
  catch (e) { iaTestada = false; desenharIa({ estado: 'pronto', texto: e.message }); if (naEntrada) { const c = el('button', 'botao', tr('Continuar')); c.onclick = () => { sairDaEntrada(); }; $('#ia-estado .acoes')?.append(c); } }
}
function desenharConversa() {
  const C = $('#conversa'); C.replaceChildren(el('div', 'fala ele', tr('Pergunte sobre qualquer resultado desta placa. O arquivo da placa não é alterado.')));
  for (const [q, t] of conversa) C.append(el('div', `fala ${q}`, t)); C.scrollTop = C.scrollHeight;
}
async function enviar(e) {
  e.preventDefault(); const i = $('#ia-texto'), t = i.value.trim(); if (!t || !iaPronta || !R) return;
  const h = conversa.filter((x) => x[0] !== 'erro'); conversa.push(['eu', t], ['ele', tr('Elaborando a resposta…')]); i.value = ''; desenharConversa(); $('#ia-form button').disabled = true; const minha = conversa;
  let r; try { r = ['ele', (await pedir('ia_perguntar', { pergunta: t, historico: h })).texto]; } catch (x) { r = ['erro', x.message]; }
  minha[minha.length - 1] = r; desenharConversa(); $('#ia-form button').disabled = false;
}

// ---------- mapas ----------
let mapaAtual = '', vezMapa = 0;
const COR_MAPA = 'linear-gradient(90deg,#285fd7,#23a5cd,#3cb478,#f0d246,#f0822d,#d72d23)';
async function abrirMapa(nome) {
  if (nome && !mapaAtual) palco?.vista('3d');
  const eu = ++vezMapa; mapaAtual = nome; for (const b of document.querySelectorAll('#mapas button')) { b.classList.toggle('ativa', b.dataset.m === nome); b.setAttribute('aria-selected', b.dataset.m === nome); }
  $('#legenda').hidden = true; $('#mapa').hidden = !nome; $('#cartao').hidden = true; $('#lista').hidden = !!nome; if (!nome) { palco?.limparMapa(); return; }
  mostrarAba('res'); const M = $('#mapa'); M.replaceChildren(el('p', 'suave', tr('Calculando…'))); const t0 = Date.now(), rel = setInterval(() => { if (eu === vezMapa) M.replaceChildren(el('p', 'suave', tr`Calculando… ${Math.round((Date.now() - t0) / 1000)} s`)); }, 1000);
  let m; try { m = await pedir('mapa', { nome }); } catch (e) { m = null; if (eu === vezMapa) recado(e.message); } finally { clearInterval(rel); } if (eu !== vezMapa) return; if (!m) return abrirMapa('');
  await palco?.usarMapa(m); if (eu !== vezMapa) return;
  M.replaceChildren(el('h2', '', m.titulo), el('p', 'resumo', m.resumo));
  const abrir = (c, b) => { const ja = b.nextElementSibling?.classList.contains('detalhe'); M.querySelector('.detalhe')?.remove(); M.querySelector('.item.aberto')?.classList.remove('aberto'); if (ja) { destacar(); palco?.vista('3d'); return; }
    b.classList.add('aberto'); b.after(el('div', 'detalhe', null, [el('p', '', c.texto), ...(c.conserto ? [el('div', 'conserto', null, [el('h3', '', tr('Correção recomendada')), el('p', '', c.conserto)])] : [])])); palco?.mostrarCartao(c); esq?.realcar(c, !doEsquema); };
  for (const c of m.cartoes) { const b = el('button', 'item', null, [el('i', `bola b-${CLASSE[c.veredito]}`), el('span', '', null, [el('b', '', c.titulo), el('span', '', c.valor)])]); b.onclick = () => abrir(c, b); M.append(b); c.botao = b; }
  M.append(el('p', 'nota', m.nota)); M.scrollTop = 0; mapaDados = m;
  const L = $('#legenda'), [t, barra, pontas, cz] = L.children; t.textContent = m.legenda.titulo; barra.style.background = COR_MAPA; pontas.children[0].textContent = m.legenda.min; pontas.children[1].textContent = m.legenda.max; cz.textContent = m.legenda.cinza ? tr`Cinza: ${m.legenda.cinza}` : ''; L.hidden = false;
}
let mapaDados = null;
function noMapa(a) { const c = mapaDados?.cartoes.find((c) => a.peca && c.pecas[0] === a.peca || a.rede && c.redes.includes(a.rede)) || mapaDados?.cartoes.find((c) => a.peca && c.pecas.includes(a.peca)); if (c && !c.botao.classList.contains('aberto')) { c.botao.click(); c.botao.scrollIntoView({ block: 'nearest' }); } }

// ---------- PDF e modelo 3D ----------
async function pdf() {
  if (R.claude.velha) return analisar(vez);
  if (R.claude.traduzir && !await traduzir()) return;
  const op = (await pedir('opcoes_lidas')), n = R.claude.corrigir, d = R.relatorio;
  const j = janela(tr('Emitir relatório técnico'), n ? tr`Correções pendentes: ${n}. O parecer será “Requer correção antes da fabricação”. Corrija o projeto antes de emitir a versão final.` : tr('Todos os pontos estão concluídos. O parecer será “Conforme para fabricação do protótipo”.'));
  const cs = {}, F = el('div', 'form'); for (const [k, t, v] of [['responsavel', tr('Responsável técnico'), op.responsavel], ['empresa', tr('Empresa'), op.empresa], ['projeto', tr('Projeto'), d.projeto || R.nome], ['revisao', tr('Revisão'), d.revisao || 'A']]) { cs[k] = el('input'); cs[k].value = v || ''; F.append(el('label', 'campo', null, [el('span', '', t), cs[k]])); }
  const x = el('button', 'botao', n ? tr('Ver correções') : tr('Cancelar')), ok = el('button', 'botao' + (n ? '' : ' principal'), tr('Emitir PDF')); x.onclick = () => { fechar(); if (n) { mostrarAba('res'); fecharCartao(); filtro = 'Corrigir'; listar(); } }; ok.onclick = () => { fechar(); emitir(Object.fromEntries(Object.entries(cs).map(([k, i]) => [k, i.value.trim()]))); };
  j.append(F, el('div', 'acoes', null, [x, ok])); (n ? x : ok).focus();
}
async function emitir(campos) {
  const q = await tentar(tr('Preparando o relatório…'), () => pedir('relatorio', campos)); if (!q) return;
  if (q.pontos && !await tentar(tr('Concluindo os pontos alterados…'), () => reavaliar(vez))) return;
  const alvo = await pedir('escolher_pdf').catch((e) => { recado(e.message); return null; }); if (!alvo || alvo.cancelado) return;
  const ok = await tentar(tr('Gerando o relatório…'), async () => {
    const mapas = []; for (const nome of ['calor', 'loop', 'impedancia', 'queda']) { const m = await pedir('mapa', { nome }).catch(() => null); if (m) mapas.push(m); } await quadro();
    let fotos = {}; try { if (palco) fotos = await palco.fotos(R.itens.filter((i) => i.veredito === 'Corrigir').slice(0, 40), mapas); } catch (e) { console.warn('fotos', e); fotos = {}; }
    return pedir('pdf', { destino: alvo.destino, fotos });
  }); if (ok) recado(tr`Relatório salvo em ${ok.destino}`);
}
function lerArquivo(url) { return new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('GET', url); x.responseType = 'arraybuffer'; x.onload = () => x.response?.byteLength ? ok(x.response) : no(new Error(tr('Não foi possível ler o modelo.'))); x.onerror = () => no(new Error(tr('Não foi possível ler o modelo.'))); x.send(); }); }
async function glb() {
  const a = await pedir('escolher_glb').catch((e) => { recado(e.message); return null; }); if (!a || a.cancelado) return;
  await tentar(tr('Carregando o modelo 3D…'), async () => { let b = await lerArquivo(a.url); try { await palco.usarGlb(b); } catch (e) { throw new Error(/tamanho/.test(e.message) ? tr(e.message) : tr('Não foi possível abrir o arquivo .glb.')); } recado(tr('Modelo 3D carregado.')); });
}

// ---------- ligar tudo ----------
function ligar() {
  try { palco = new Palco($('#tela'), (a) => mapaAtual ? noMapa(a) : a.item ? abrirItem(a.item) : a.peca ? abrirPeca(a.peca) : a.rede ? abrirRede(a.rede, false, false) : fecharCartao(), (redes) => pedir('interno', { redes })); }
  catch { palco = null; $('#sem3d').hidden = false; $('#tela').hidden = true; $('#vistas').hidden = true; $('#dica').hidden = true; $('#b-glb').disabled = true; }
  ligarEsquema(); $('#b-abrir').onclick = $('#b-abrir2').onclick = () => abrir(); $('#b-pdf').onclick = pdf; for (const b of document.querySelectorAll('#mapas button')) b.onclick = () => abrirMapa(b.dataset.m); $('#b-glb').onclick = glb;
  for (const b of $('#vistas').children) b.onclick = () => palco.vista(b.dataset.v);
  for (const k of ['pecas', 'marcas', 'nomes']) $(`#v-${k}`).onchange = (e) => { if (palco) { palco.ver[k] = e.target.checked; palco.aplicarVer(); } };
  $('#c-cor').onchange = (e) => palco?.pintar(e.target.value);
  const placa = (campo, texto) => salvar([{ grupo: 'placa', campo, texto: String(texto) }]).then(fecharCartao).catch((e) => { recado(e.message); receber(R); });
  $('#c-ambiente').onchange = (e) => placa('ambiente', e.target.value); $('#c-cobre').onchange = (e) => placa('cobre_um', e.target.value);
  $('#aba-res').onclick = () => mostrarAba('res'); $('#aba-ia').onclick = () => mostrarAba('ia'); $('#ia-form').onsubmit = enviar;
  $('#ia-texto').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey) enviar(e); };
  $('#s-modelo').replaceChildren(...MODELOS.map(([v, nome]) => { const o = el('option', '', nome); o.value = v; return o; })); $('#s-modelo').onchange = (e) => escolherModelo(e.target.value, true);
  $('#s-idioma').replaceChildren(...IDIOMAS.map(([v, nome]) => { const o = el('option', '', nome); o.value = v; return o; })); $('#s-idioma').onchange = (e) => mudarIdioma(e.target.value);
  $('#b-config').onclick = configurar; $('#b-esq').onclick = () => { if (LARGA.matches && !$('#esquema').hidden) barra(true); else $('#trabalho').classList.toggle('lateral'); }; $('#b-recolhe').onclick = () => barra(false);
  addEventListener('keydown', (e) => { if (!e.ctrlKey || e.altKey) return; const d = { '+': .1, '=': .1, '-': -.1, '0': 0 }[e.key]; if (d === undefined) return; e.preventDefault(); escala(d ? opcoes.escala + d : 1); });
  addEventListener('wheel', (e) => { if (e.ctrlKey) { e.preventDefault(); escala(opcoes.escala + (e.deltaY < 0 ? .1 : -.1)); } }, { passive: false, capture: true });
  addEventListener('keydown', (e) => { if (e.key !== 'Escape') return; if (!$('#fundo').hidden) fechar(); else if (!$('#cartao').hidden) fecharCartao(); });
  $('#an-cancela').onclick = () => { $('#an-cancela').hidden = true; $('#an-tempo').textContent = tr('Cancelando…'); clearInterval(relAn); pedir('ia_cancelar'); };
  desenharConversa();
}
function desenharRecentes(l) { $('#recentes').hidden = !l.length; $('#lista-recentes').replaceChildren(...l.map((r) => { const b = el('button', 'botao', r.nome); b.title = r.caminho; b.onclick = () => abrir(r.caminho); return b; })); }
const listarRecentes = () => pedir('recentes').then((r) => desenharRecentes(r.recentes)).catch(() => {});
new QWebChannel(qt.webChannelTransport, async (c) => {
  ponte = c.objects.ponte;
  ponte.resposta.connect((id, ok, txt) => { const p = espera.get(id); if (!p) return; espera.delete(id); ok ? p[0](JSON.parse(txt)) : p[1](new Error(txt)); });
  ponte.soltaram.connect((caminho) => abrir(caminho));
  ponte.andamento.connect((t) => { if (!$('#espera').hidden) $('#espera-t').textContent = t; });
  ponte.progresso.connect((t) => { if (relAn) progresso(JSON.parse(t)); });
  ponte.mudou.connect((caminho) => { if ($('#espera').hidden && $('#analise').hidden && R) abrir(caminho, true); });
  ponte.esquema_mudou.connect(() => { if (R && temEsquema) carregarEsquema(true).then(() => recado(tr('Esquema atualizado.'))); });
  await Promise.all(['600 20px Inter', '800 44px Inter'].map((f) => document.fonts.load(f))).catch(() => {}); ligar();
  const i = await pedir('inicio'); opcoes = i.opcoes; modelo = opcoes.modelo; ligarIdioma(opcoes.idioma, i.catalogo); pedir('registrar', { texto: `GPU ${palco ? palco.gpu() : 'sem 3D'}; escala ${devicePixelRatio}` }).catch(() => {});
  desenharRecentes(i.recentes);
  window.analisador = { mudarIdioma, configurar, escala, escolherModelo, pedir, abrir, abrirItem, abrirPeca, abrirRede, fecharCartao, fechar, mostrarAba, abrirMapa, pdf, verEsquema, get esq() { return esq; }, get palco() { return palco; }, get R() { return R; } };
  guardada = i.abrir || null;
  // com o Claude ligado antes, a placa já abre com a análise rodando
  mostrarEntrada(); $('#entrada').hidden = true; ocupado(tr('Verificando a conta do Claude…')); await situacaoIa(); ocupado(''); if (iaPronta) sairDaEntrada(); else $('#entrada').hidden = false;
});
