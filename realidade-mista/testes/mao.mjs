/* Testes da mão: métricas (pinça/escala), suavização e silhueta.
   Roda sem navegador:  node realidade-mista/testes/mao.mjs                 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
const aqui = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(aqui, '..', 'index.html'), 'utf8');
const cortar = (de, ate) => {
  const a = html.indexOf(de);
  const b = html.indexOf(ate, a);
  if (a < 0 || b < 0) throw new Error('marcador não achado: ' + de);
  return html.slice(a, b);
};
const codigo = cortar('const LIGACOES = [', '/* 3 canvas pequenos por mão') +
  cortar('function suavizar(', 'function atualizarMaos(') +
  cortar('function metricasDosPontos', 'const gesto = {');
const M = new Function('const clamp=(v,a,b)=>(v<a?a:v>b?b:v);const hypot=Math.hypot;' + codigo +
  '\nreturn {LIGACOES,DEDOS,ESTILOS,pintarSilhueta,palmaPath,metricasDosPontos,suavizar};')();

/* canvas falso: só anota os subcaminhos desenhados */
function ctxFalso() {
  const subs = [];
  let atual = [], pincel = '';
  const fecha = () => { if (atual.length > 2) subs.push({ pts: atual.slice(), modo: 'fill', lw: 0 }); atual = []; };
  const c = {
    subs,
    beginPath() { fecha(); },
    moveTo(x, y) { atual.push({ x, y }); },
    lineTo(x, y) { atual.push({ x, y }); },
    arcTo(x1, y1) { atual.push({ x: x1, y: y1 }); },
    quadraticCurveTo(cx, cy, x, y) {
      const p0 = atual[atual.length - 1];
      for (let i = 1; i <= 12; i++) {
        const t = i / 12, m = 1 - t;
        atual.push({ x: m * m * p0.x + 2 * m * t * cx + t * t * x, y: m * m * p0.y + 2 * m * t * cy + t * t * y });
      }
    },
    arc(x, y, r, a0, a1) {
      const p = [];
      for (let i = 0; i <= 18; i++) {
        const a = a0 + (a1 - a0) * (i / 18);
        p.push({ x: x + Math.cos(a) * r, y: y + Math.sin(a) * r });
      }
      subs.push({ pts: p, modo: 'fill', lw: 0 });
    },
    closePath() { fecha(); },
    fill() { if (atual.length > 2) { subs.push({ pts: atual.slice(), modo: 'fill', lw: 0 }); atual = []; } },
    stroke() { if (atual.length > 1) { subs.push({ pts: atual.slice(), modo: 'stroke', lw: this.lineWidth || 10 }); atual = []; } },
    lineWidth: 10,
    fillStyle: '', strokeStyle: '', lineCap: '', lineJoin: '', globalAlpha: 1,
    fim() { fecha(); return subs; },
  };
  return c;
}

/* ---------- mão sintética, 21 pontos (em px) ---------- */
function maoAberta(px = 400, py = 400) {
  const p = Array.from({ length: 21 }, () => ({ x: 0, y: 0, z: 0 }));
  p[0] = { x: px, y: py + 90 };
  p[1] = { x: px - 14, y: py + 62 }; p[2] = { x: px - 18, y: py + 42 };
  p[3] = { x: px - 26, y: py + 30 }; p[4] = { x: px - 40, y: py + 14 };
  p[5] = { x: px - 34, y: py + 18 }; p[6] = { x: px - 46, y: py - 8 };
  p[7] = { x: px - 52, y: py - 34 }; p[8] = { x: px - 56, y: py - 58 };
  p[9] = { x: px - 8, y: py + 4 }; p[10] = { x: px - 9, y: py - 26 };
  p[11] = { x: px - 10, y: py - 52 }; p[12] = { x: px - 11, y: py - 76 };
  p[13] = { x: px + 16, y: py + 8 }; p[14] = { x: px + 22, y: py - 20 };
  p[15] = { x: px + 26, y: py - 46 }; p[16] = { x: px + 28, y: py - 68 };
  p[17] = { x: px + 38, y: py + 20 }; p[18] = { x: px + 48, y: py - 4 };
  p[19] = { x: px + 54, y: py - 28 }; p[20] = { x: px + 58, y: py - 50 };
  return p;
}
function maoPinchada(px = 400, py = 400) {
  const p = maoAberta(px, py);
  p[4] = { x: px - 58, y: py - 57 };
  p[3] = { x: px - 47, y: py - 44 };
  return p;
}
function maoFechada(px = 400, py = 400) {
  // punho fechado: pontas dobradas para dentro da palma
  const p = maoAberta(px, py);
  const alvos = { 8: 6, 12: 10, 16: 14, 20: 18 };
  for (const [ponta, meio] of Object.entries(alvos)) {
    p[ponta] = { x: (p[meio].x + p[0].x) / 2, y: (p[meio].y + p[0].y) / 2 };
    p[+ponta - 1] = { x: p[meio].x * 0.8 + p[0].x * 0.2, y: p[meio].y * 0.8 + p[0].y * 0.2 };
  }
  return p;
}

let falhas = 0;
const ok = (n, c, x = '') => { if (!c) { falhas++; console.log('FALHOU', n, x); } else console.log('ok  ', n, x); };

/* ---------- métricas ---------- */
const aberta = maoAberta(), pinch = maoPinchada();
const mA = M.metricasDosPontos(aberta), mP = M.metricasDosPontos(pinch);
ok('escala da mão plausível', mA.S > 60 && mA.S < 160, `S=${mA.S.toFixed(1)}`);
// mão ABERTA (vista de frente, dedos separados) fica bem acima de 0,5:
// é o que se vê com a palma virada para a câmera no vídeo do Quest.
ok('mão aberta não está pinçando', mA.pinca > 0.55, `pinça=${mA.pinca.toFixed(2)}`);
ok('mão pinçando é detectada', mP.pinca < 0.5, `pinça=${mP.pinca.toFixed(2)}`);
ok('centro da pinça no meio dos dois dedos',
  Math.abs(mP.centroPinca.x - (pinch[4].x + pinch[8].x) / 2) < 1e-9);
const girada = aberta.map((q) => ({ x: q.x * 0.7 - 100, y: q.y * 0.7 + 50, z: q.z }));
ok('escala acompanha mão menor', Math.abs(M.metricasDosPontos(girada).S / mA.S - 0.7) < 0.12);
const espelhada = aberta.map((q) => ({ x: 800 - q.x, y: q.y, z: q.z }));
ok('mão espelhada dá a mesma pinça',
  Math.abs(M.metricasDosPontos(espelhada).pinca - mA.pinca) < 0.02);

/* ---------- suavização ---------- */
const s1 = M.suavizar(aberta, maoAberta(500, 500));
ok('suavizar mantém 21 pontos', s1.length === 21);
ok('suavizar fica entre os quadros',
  s1.every((q, i) => q.x >= Math.min(aberta[i].x, maoAberta(500, 500)[i].x) - 1e-9 &&
    q.x <= Math.max(aberta[i].x, maoAberta(500, 500)[i].x) + 1e-9));
const s3 = M.suavizar(M.suavizar(s1, maoAberta(500, 500)), maoAberta(500, 500));
ok('suavizar converge', Math.abs(s3[0].x - 500) < Math.abs(s1[0].x - 400));
const pulo = M.suavizar(aberta, maoAberta(900, 900));
ok('pulo grande pega rápido', Math.abs(pulo[0].x - aberta[0].x) > 300);

/* ---------- silhueta ---------- */
for (const [nome, lm] of [['aberta', aberta], ['pinçada', pinch], ['fechada', maoFechada()], ['girada', girada]]) {
  const S = M.metricasDosPontos(lm).S;
  const c = ctxFalso();
  M.pintarSilhueta(c, lm, S, 1);
  const subs = c.fim();
  const todos = subs.flatMap((s) => s.pts);
  ok(`silhueta ${nome}: desenha sem NaN`, todos.every((q) => isFinite(q.x) && isFinite(q.y)),
    `${subs.length} partes`);
  ok(`silhueta ${nome}: palma + 5 dedos + polegar + teias`, subs.length >= 9, `${subs.length}`);
  const xs = todos.map((q) => q.x), ys = todos.map((q) => q.y);
  const larg = Math.max(...xs) - Math.min(...xs), alt = Math.max(...ys) - Math.min(...ys);
  ok(`silhueta ${nome}: tamanho coerente com a mão`,
    larg > S * 0.85 && alt > S * 0.9, `${larg.toFixed(0)}x${alt.toFixed(0)} px (S=${S.toFixed(0)})`);
  const perto = (alvo, raio) => todos.some((q) => Math.hypot(q.x - alvo.x, q.y - alvo.y) < raio);
  ok(`silhueta ${nome}: cobre as 5 pontas`,
    [4, 8, 12, 16, 20].every((i) => perto(lm[i], S * 0.14)));
  ok(`silhueta ${nome}: nada a 2 escalas do pulso`,
    todos.every((q) => Math.hypot(q.x - lm[0].x, q.y - lm[0].y) < S * 2.4));
}
const grosso = ctxFalso();
M.pintarSilhueta(grosso, aberta, mA.S, 1.6);
const fino = ctxFalso();
M.pintarSilhueta(fino, aberta, mA.S, 1);
const largura = (c) => {
  const p = c.fim().flatMap((s) => s.pts).map((q) => q.x);
  return Math.max(...p) - Math.min(...p);
};
ok('slider de grossura engrossa a mão', largura(grosso) > largura(fino),
  `${largura(fino).toFixed(0)} -> ${largura(grosso).toFixed(0)}`);
ok('dedos com larguras diferentes (não é palito)',
  M.DEDOS[1].larguras[0] > M.DEDOS[4].larguras[0]);
ok('3 estilos de traço prontos', M.ESTILOS.length >= 3);

console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
