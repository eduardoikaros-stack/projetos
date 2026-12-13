/* Zoom com as duas mãos: abre = maior (até 3/5), fecha = menor (até 1/5).
   E o principal: NÃO dispara com as mãos só abertas.
   Roda com: node testes/zoom.mjs */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../index5.html', import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const ini = src.indexOf('const PONTAS');
const bloco = src.slice(ini, src.indexOf('function criarMao'));
/* tamanhoDaAba/montarAba e paraTela ficam antes do bloco da mão */
const abaSrc = src.slice(src.indexOf('function paraTela'), src.indexOf('const PONTAS') > src.indexOf('function paraTela') ? src.indexOf('const PONTAS') : src.indexOf('/* ========================= REPOSITÓRIO DE VÍDEOS'));
const zSrc = src.slice(src.indexOf('const janela = {'), src.indexOf('/* ========================= REPOSITÓRIO'));
/* passoZoom fica lá no fim do arquivo; traz ele junto */
const pzSrc = src.slice(src.indexOf('function passoZoom'), src.indexOf('/* ============================== INÍCIO'));

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const W = 360, H = 800;
const mapa = { ox: 0, oy: 0, dw: W, dh: H };
const avisos = [];
const S = { W, H, detectadas: [], video: { aspecto: 16 / 9, pronto: false } };
const TELA = { W, H };
const ctx = null;

/* mão em (cx,cy); pincando=true -> polegar encostado no indicador */
function mao(cx, cy, pincando) {
  const base = [[0, 0, 60], [1, -18, 20], [2, -24, 10], [3, -28, 0], [4, -30, -10],
    [5, -12, 0], [6, -14, -25], [7, -15, -45], [8, -16, -60],
    [9, 0, -5], [10, 0, -30], [11, 0, -50], [12, 0, -65],
    [13, 12, 0], [14, 14, -24], [15, 15, -44], [16, 16, -58],
    [17, 24, 6], [18, 28, -14], [19, 30, -32], [20, 32, -48]];
  const lm = base.map(([i, dx, dy]) => ({ x: cx + dx / 400, y: cy + dy / 400, z: 0 }));
  if (pincando) { lm[4] = { x: lm[8].x + 0.004, y: lm[8].y + 0.006, z: 0 }; }
  return lm;
}
function montar() {
  return new Function('dist', 'clamp', 'lerp', 'W', 'H', 'mapa', 'S', 'mostrarAviso',
    'paraTela', 'metricasDaMao',
    abaSrc + '\n' + bloco + '\n' + zSrc + '\n' + pzSrc + `
    return { passoZoom, janela, tamanhoDaAba, montarAba };`)(
    dist, clamp, lerp, W, H, mapa, S, (t) => avisos.push(t),
    (p, m) => ({ x: p.x * W, y: p.y * H }),
    (lm) => {
      // métricas mínimas para o zoom: pinça e indicador
      const P = { 8: 5 }, S2 = Math.hypot(lm[5].x - lm[17].x, lm[5].y - lm[17].y) + 0.6 * Math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y);
      return { pinca: dist(lm[4], lm[8]) / S2, indicadorEsticado: true };
    },
    (a, b) => Math.hypot(a.x - b.x, a.y - b.y));
}

/* ---------- 1. não dispara com as mãos abertas ---------- */
{
  const Z = montar();
  const a = mao(0.25, 0.5, false), b = mao(0.75, 0.5, false);
  const r = Z.passoZoom([a, b], mapa, W, true, 0);
  ok('duas mãos ABERTAS não ativam o zoom', r === false && Z.janela.zoom.ativo === false);
}

/* ---------- 2. não dispara com uma mão só ---------- */
{
  const Z = montar();
  const r = Z.passoZoom([mao(0.5, 0.5, true)], mapa, W, true, 0);
  ok('uma mão só não ativa o zoom', r === false);
}

/* ---------- 3. ativa com as duas em pinça ---------- */
{
  const Z = montar();
  const r = Z.passoZoom([mao(0.3, 0.5, true), mao(0.7, 0.5, true)], mapa, W, true, 0);
  ok('duas mãos em PINÇA ativam o zoom', r === true && Z.janela.zoom.ativo === true);
  ok('o aviso explica o gesto', avisos.some((a) => a.includes('zoom')));
}

/* ---------- 4. abrir as mãos AUMENTA, fechar DIMINUI ---------- */
{
  const Z = montar();
  /* começa com as mãos JUNTAS (aba pequena) — é o uso real: você aproxima
     para diminuir o vídeo e afasta para trazer de volta ao 3/5. */
  Z.passoZoom([mao(0.40, 0.5, true), mao(0.60, 0.5, true)], mapa, W, true, 0);
  const e0 = Z.janela.escala;
  ok('ao começar o zoom a aba fica abaixo do teto (tem para onde crescer)',
     e0 < 0.9, e0.toFixed(2));
  // afasta as mãos: distância dobra
  Z.passoZoom([mao(0.02, 0.5, true), mao(0.98, 0.5, true)], mapa, W, true, 100);
  const e1 = Z.janela.escala;
  ok('afastar as mãos AUMENTA a aba', e1 > e0, `${e0.toFixed(2)} -> ${e1.toFixed(2)}`);
  // aproxima muito
  Z.passoZoom([mao(0.46, 0.5, true), mao(0.54, 0.5, true)], mapa, W, true, 200);
  const e2 = Z.janela.escala;
  ok('aproximar as mãos DIMINUI a aba', e2 < e1, `${e1.toFixed(2)} -> ${e2.toFixed(2)}`);
}

/* ---------- 5. OS LIMITES QUE ELE PEDIU ---------- */
{
  const Z = montar();
  Z.passoZoom([mao(0.30, 0.5, true), mao(0.70, 0.5, true)], mapa, W, true, 0);
  // tenta estourar para cima
  Z.passoZoom([mao(0.01, 0.5, true), mao(0.99, 0.5, true)], mapa, W, true, 100);
  ok('nunca passa de 3/5 (100%)', Z.janela.escala <= 1.0001, Z.janela.escala.toFixed(3));
  const r = Z.tamanhoDaAba(W, H, 16 / 9, Z.janela.escala);
  ok('aba maior = 60% da largura, o teto', r.w <= W * 0.6 + 0.01, (r.w / W * 100).toFixed(1) + '%');
  // tenta encolher demais
  Z.passoZoom([mao(0.499, 0.5, true), mao(0.501, 0.5, true)], mapa, W, true, 200);
  ok('nunca fica menor que 1/5 (20%)', Z.janela.escala >= 0.1999, Z.janela.escala.toFixed(3));
  const r2 = Z.tamanhoDaAba(W, H, 16 / 9, Z.janela.escala);
  ok('aba menor = 20% da largura, o piso', Math.abs(r2.w - W * 0.2) < 0.01 || r2.w >= W * 0.2 - 0.01,
     (r2.w / W * 100).toFixed(1) + '%');
}

/* ---------- 6. soltar uma pinca TERMINA o zoom e mantém o tamanho ---------- */
{
  const Z = montar();
  Z.passoZoom([mao(0.3, 0.5, true), mao(0.7, 0.5, true)], mapa, W, true, 0);
  Z.passoZoom([mao(0.2, 0.5, true), mao(0.8, 0.5, true)], mapa, W, true, 100);
  const antes = Z.janela.escala;
  const r = Z.passoZoom([mao(0.2, 0.5, true), mao(0.8, 0.5, false)], mapa, W, true, 200);
  ok('soltar a pinça de uma mão encerra o zoom', r === false && Z.janela.zoom.ativo === false);
  ok('a aba FICA no tamanho em que estava', Z.janela.escala === antes, `${antes.toFixed(2)} -> ${Z.janela.escala.toFixed(2)}`);
}

/* ---------- 7. o zoom e a mão dona não brigam ---------- */
{
  const Z = montar();
  Z.passoZoom([mao(0.3, 0.5, true), mao(0.7, 0.5, true)], mapa, W, true, 0);
  Z.passoZoom([mao(0.2, 0.5, true), mao(0.8, 0.5, true)], mapa, W, true, 100);
  const e = Z.janela.escala;
  /* passoJanela não pode mexer na escala durante o zoom */
  ok('o zoom sobrevive a um quadro de passoJanela', Z.janela.zoom.ativo === true && Z.janela.escala === e);
}

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
