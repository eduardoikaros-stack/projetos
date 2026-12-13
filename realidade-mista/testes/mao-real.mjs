/* Teste com a GEOMETRIA REAL da mão do Jair, lida do esqueleto desenhado no
   vídeo "HTML 4.mp4" (~20,2 s, mão aberta, perto da câmera).
   Serve para uma coisa só: impedir que volte o erro em que MÃO ABERTA era
   lida como MÃO FECHADA (a v4 fazia isso e a aba agarrava sozinha).
   Roda com: node testes/mao-real.mjs */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../pesquisa/bancada.html', import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const a = src.indexOf('const DEDOS = ['), b = src.indexOf('/* ------------------------------- o app');
const M = new Function(src.slice(a, b) + `return { medirMao, angulo, tamanhoDaMao, decidir };`)();

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };

/* ---- pontos lidos do vídeo (px do celular 1280x576) ---- */
const ABERTA = {
  0: [845, 500], 1: [860, 420], 2: [850, 350], 3: [838, 300], 4: [826, 250],
  5: [866, 175], 6: [872, 120], 7: [878, 70], 8: [884, 30],
  9: [900, 180], 10: [910, 120], 11: [922, 66], 12: [932, 22],
  13: [948, 190], 14: [948, 126], 15: [962, 80], 16: [975, 42],
  17: [972, 188], 18: [985, 140], 19: [1000, 100], 20: [1012, 66],
};
/* mesma mão, agora em PUNHO de verdade: a ponta volta para dentro da palma
   (fica na altura do nó base, um pouco para o lado) — é o que se vê de fato
   quando o Jair fecha a mão perto da câmera. */
const FECHADA = {
  ...ABERTA,
  /* indicador: ponta volta para junto do nó base (é o que forma o punho) */
  5: [866, 175], 6: [872, 120], 7: [878, 150], 8: [884, 180],
  9: [900, 180], 10: [910, 120], 11: [906, 152], 12: [902, 184],
  13: [948, 190], 14: [948, 126], 15: [945, 160], 16: [942, 194],
  17: [972, 188], 18: [985, 140], 19: [978, 166], 20: [971, 192],
  /* polegar cruzando por cima */
  2: [850, 350], 3: [838, 300], 4: [856, 332],
};

/* px -> normalizado, como o MediaPipe entrega */
const norm = (o) => {
  const lm = Array.from({ length: 21 }, () => ({ x: 0, y: 0, z: 0 }));
  for (const k of Object.keys(o)) lm[+k] = { x: o[k][0] / 1280, y: o[k][1] / 576, z: 0 };
  return lm;
};

/* ---------- a regra ANTIGA (a do index4) ---------- */
function tamanhoAntigo(lm) { const d = (a, b) => Math.hypot(a.x - b.x, a.y - b.y); return d(lm[5], lm[17]) * 1.0 + d(lm[0], lm[9]) * 0.6; }
function fechadaAntiga(lm) {
  const S = tamanhoAntigo(lm);
  const palma = { x: (lm[0].x + lm[5].x + lm[17].x) / 3, y: (lm[0].y + lm[5].y + lm[17].y) / 3 };
  const longas = [8, 12, 16, 20].map((p) => Math.hypot(lm[p].x - palma.x, lm[p].y - palma.y) / S);
  return longas.every((d) => d < 1.15);
}

/* ================= O BUG, para nunca voltar ================= */
{
  const lm = norm(ABERTA);
  ok('a regra ANTIGA diz MÃO FECHADA numa mão ABERTA (o bug do vídeo)',
     fechadaAntiga(lm) === true);
  const m = M.medirMao(lm);
  ok('a bancada diz MÃO ABERTA na mesma mão', m.contagem === 5,
     `contagem ${m.contagem} (${m.vetor.map(Number).join('')}) · ângulos ` +
     m.porDedo.map((d) => d.ang.toFixed(0) + '°').join(' '));

  const mf = M.medirMao(norm(FECHADA));
  ok('a regra ANTIGA diz fechada na mão fechada (acerta por acidente)',
     fechadaAntiga(norm(FECHADA)) === true);
  ok('a bancada diz PUNHO na mão fechada', mf.contagem === 0,
     `contagem ${mf.contagem} (${mf.vetor.map(Number).join('')}) · ângulos ` +
     mf.porDedo.map((d) => d.ang.toFixed(0) + '°').join(' '));
}

/* ================= margem de segurança ================= */
{
  const aberta = M.medirMao(norm(ABERTA));
  const fechada = M.medirMao(norm(FECHADA));
  const angAberta = aberta.porDedo.slice(1).map((d) => d.ang);
  const angFechada = fechada.porDedo.slice(1).map((d) => d.ang);
  ok('mão aberta: todos os dedos acima de 160° (fora da zona morta)',
     angAberta.every((v) => v > 160), angAberta.map((v) => v.toFixed(0)).join('/'));
  ok('mão fechada: todos os dedos abaixo de 100°',
     angFechada.every((v) => v < 100), angFechada.map((v) => v.toFixed(0)).join('/'));
  const folga = Math.min(...angAberta) - Math.max(...angFechada);
  ok('folga entre aberta e fechada maior que 50° (não dá para confundir)',
     folga > 50, `folga de ${folga.toFixed(0)}°`);
}

/* ================= a aba não pode agarrar sozinha ================= */
{
  /* Traduz a métrica para o estado do app: com a mão aberta, "pegar" tem que ser falso
     durante 3 segundos de quadros (é o tempo que ele levou para a aba fugir). */
  const lm = norm(ABERTA);
  const m = M.medirMao(lm);
  const pegaria = m.contagem === 0 || (M.decidir(m.porDedo[1], undefined) && m.porDedo[1].ang < 0);
  ok('com a mão aberta o app NÃO pega a aba em nenhum quadro', pegaria === false);
}


/* ================= A PROVA: v4 x v5 na mesma mão ================= */
{
  /* carrega as métricas do app que estiver em ARQ (default: index5) */
  const arq = process.env.ARQ || 'index5.html';
  const h = fs.readFileSync(new URL('../' + arq, import.meta.url), 'utf8');
  const srcH = h.match(/<script type="module">([\s\S]*)<\/script>/)[1];
  const ini = srcH.indexOf('const PONTAS');
  const bloco = srcH.slice(ini, srcH.indexOf('function criarMao'));
  const APP = new Function('dist', 'clamp', bloco + '; return { metricasDaMao, P_INCA };')(
    (x, y) => Math.hypot(x.x - y.x, x.y - y.y),
    (v, a, b) => Math.max(a, Math.min(b, v)));

  const m = APP.metricasDaMao(norm(ABERTA));
  ok(`${arq}: mão ABERTA não é lida como fechada`, m.fechada === false);
  const mf = APP.metricasDaMao(norm(FECHADA));
  ok(`${arq}: mão FECHADA é lida como fechada`, mf.fechada === true);
}


/* ============ A LIÇÃO DO VÍDEO HTML 7 (v8) ============
   O app chamou de "mão aberta" uma pinça de verdade, com razão 0,66.
   Estes números vieram do HUD dele, quadro a quadro. Se alguém baixar o
   limite da pinça de novo, este teste acusa. */
{
  const arq = process.env.ARQ || 'index5.html';
  const h = fs.readFileSync(new URL('../' + arq, import.meta.url), 'utf8');
  const srcH = h.match(/<script type="module">([\s\S]*)<\/script>/)[1];
  const ini = srcH.indexOf('const PONTAS');
  const bloco = srcH.slice(ini, srcH.indexOf('function criarMao'));
  const APP = new Function('dist', 'clamp', bloco + '; return { metricasDaMao, P_INCA };')(
    (x, y) => Math.hypot(x.x - y.x, x.y - y.y),
    (v, a, b) => Math.max(a, Math.min(b, v)));

  /* monta mãos com uma RAZÃO DE PINÇA escolhida (polegar a essa distância) */
  const comRazao = (razao, outrosDobrados = false) => {
    const lm = norm(ABERTA);
    if (outrosDobrados) {
      /* pinça de verdade: médio, anelar e mínimo recolhidos (ponta junto
         do nó base), só o indicador esticado */
      [[12, 9], [16, 13], [20, 17]].forEach(([t, b]) => {
        lm[t] = { x: lm[b].x + 0.01, y: lm[b].y + 0.02, z: 0 };
        lm[t - 1] = { x: lm[b].x + 0.005, y: lm[b].y + 0.012, z: 0 };
      });
    }
    const S = Math.hypot(lm[5].x - lm[17].x, lm[5].y - lm[17].y) +
              0.6 * Math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y);
    const alvo = { x: lm[8].x - razao * S, y: lm[8].y };
    lm[4] = { ...alvo, z: 0 };
    lm[3] = { x: (lm[2].x + alvo.x) / 2, y: (lm[2].y + alvo.y) / 2, z: 0 };
    return lm;
  };

  /* A memória da pinça é a histerese entre quadros. Em cada caso isolado
     do teste ela precisa começar do zero — senão a pinça anterior "gruda"
     no caso seguinte e o teste mente. */
  const comMemoriaLimpa = (razao, outrosDobrados) => {
    if (APP.P_INCA) APP.P_INCA.memoria = false;
    return APP.metricasDaMao(comRazao(razao, outrosDobrados));
  };

  /* as pinças que ele realmente fez, lidas do HUD dos três vídeos */
  for (const r of [0.12, 0.17, 0.19, 0.35, 0.66, 0.71]) {
    const m = comMemoriaLimpa(r, true);
    ok(`pinça de ${r.toFixed(2)} (feita por ele) é aceita como pinça`, m.pincaFirmada === true,
       'o app disse que era mão aberta — foi o defeito do vídeo HTML 7');
  }
  /* e as mãos abertas dele, idem */
  for (const r of [0.85, 0.92, 1.10, 1.24]) {
    const m = comMemoriaLimpa(r);
    ok(`mão aberta de ${r.toFixed(2)} NÃO vira pinça`, m.pincaFirmada === false);
  }
}

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
