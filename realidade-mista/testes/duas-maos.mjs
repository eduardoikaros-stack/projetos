/* Duas mãos no quadro: a dona do cursor NÃO pode trocar sozinha.
   O modelo não devolve as mãos em ordem fixa; se o app pegar sempre a
   "primeira", o cursor salta de uma mão para a outra e a aba pula.
   Roda com: node testes/duas-maos.mjs */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../index5.html', import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const ini = src.indexOf('const PONTAS');
const bloco = src.slice(ini, src.indexOf('function criarMao'));
const escolha = src.slice(src.indexOf('const DONA = {'), src.indexOf('/* ============================== INÍCIO'));

const S = { dona: { indice: 0, ultimaVez: 0 } };
const M = new Function('dist', 'clamp', 'S', 'performance',
  bloco + '\n' + escolha + '\n return { escolherMao, metricasDaMao };')(
  (a, b) => Math.hypot(a.x - b.x, a.y - b.y),
  (v, a, b) => Math.max(a, Math.min(b, v)),
  S, { now: () => Date.now() });

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };

/* mão sintética posicionada em (cx,cy), com tamanho `esc` */
function mao(cx, cy, esc = 1, esticados = [1, 2, 3, 4]) {
  const base = [[0, 0, 60], [1, -18, 20], [2, -24, 10], [3, -28, 0], [4, -30, -10],
    [5, -12, 0], [6, -14, -25], [7, -15, -45], [8, -16, -60],
    [9, 0, -5], [10, 0, -30], [11, 0, -50], [12, 0, -65],
    [13, 12, 0], [14, 14, -24], [15, 15, -44], [16, 16, -58],
    [17, 24, 6], [18, 28, -14], [19, 30, -32], [20, 32, -48]];
  const lm = base.map(([i, dx, dy]) => ({ x: cx + (dx * esc) / 400, y: cy + (dy * esc) / 400, z: 0 }));
  /* dedo que não está esticado: ponta volta para o nó base */
  const dobra = { 8: [5], 12: [9], 16: [13], 20: [17] };
  [[8, 5], [12, 9], [16, 13], [20, 17]].forEach(([t, b]) => {
    if (!esticados.includes(t / 4) && !esticados.includes(Math.round(t / 4))) {
      lm[t] = { x: lm[b].x + 0.004 * esc, y: lm[b].y + 0.03 * esc, z: 0 };
      lm[t - 1] = { x: lm[b].x + 0.002 * esc, y: lm[b].y + 0.015 * esc, z: 0 };
    }
  });
  return lm;
}

/* ---------- 1. uma mão só ---------- */
{
  const a = mao(0.3, 0.5);
  const r = M.escolherMao([a], {});
  ok('uma mão no quadro: é ela a dona', r === a);
}

/* ---------- 2. o modelo TROCA A ORDEM entre quadros ---------- */
{
  const maoA = mao(0.28, 0.5);   // mão do Jair (esquerda da tela)
  const maoB = mao(0.72, 0.5);   // a segunda mão que entrou
  // quadro 1: modelo devolve [A, B]
  const r1 = M.escolherMao([maoA, maoB], {});
  // quadro 2: modelo devolve [B, A] — a ordem inverteu
  const r2 = M.escolherMao([maoB, maoA], {});
  ok('ordem [A,B]: dona é A', r1 === maoA);
  ok('ordem [B,A] (modelo inverteu): a dona CONTINUA a mesma mão', r2 === maoA,
     'a dona trocou — é isso que fazia a aba pular');
}

/* ---------- 3. a segunda mão NÃO rouba a dona ---------- */
{
  const maoA = mao(0.28, 0.5, 1);
  for (let i = 0; i < 30; i++) M.escolherMao([maoA, mao(0.72, 0.5, 1.1 + i * 0.01)], {});
  const r = M.escolherMao([maoA, mao(0.72, 0.5, 1.4)], {});
  ok('segunda mão maior mas ABAIXO do limite não rouba a dona', r === maoA);
}

/* ---------- 4. a aba não pode pular entre as mãos ---------- */
{
  /* simula 20 quadros com a ordem do modelo trocando a cada quadro */
  const maoA = mao(0.28, 0.5), maoB = mao(0.72, 0.5);
  const donas = [];
  for (let i = 0; i < 20; i++) {
    const par = i % 2 ? [maoB, maoA] : [maoA, maoB];
    donas.push(M.escolherMao(par, {}));
  }
  const trocas = donas.slice(1).filter((d, i) => d !== donas[i]).length;
  ok('20 quadros com a ordem invertendo: ZERO troca de dona', trocas === 0,
     `${trocas} trocas — cada troca é um pulo da aba`);
}

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
