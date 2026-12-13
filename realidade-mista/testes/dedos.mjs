/* Testes da medição de dedos (pesquisa/bancada.html).
   Prova que o ângulo funciona onde o método "y" dos tutoriais falha.
   Roda com: node testes/dedos.mjs */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../pesquisa/bancada.html', import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const a = src.indexOf('const DEDOS = [');
const b = src.indexOf('/* ------------------------------- o app');
const M = new Function(src.slice(a, b) + `
  return { DEDOS, TIPS, PIPS, angulo, tamanhoDaMao, medirDedo, decidir, medirMao, d2 };
`)();

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };

/* mão sintética: 'esticados' = índices de 0..4 que estão para cima.
   rot = rotação da mão inteira (para provar independência de rotação) */
function mao(esticados = [], rot = 0, escala = 1) {
  const base = [
    [0, 100], [-14, 72], [-20, 62], [-24, 50], [-26, 38],      // polegar 0..4
    [-10, 55], [-12, 30], [-13, 10], [-14, -10],               // indicador 5..8
    [2, 52], [2, 26], [2, 5], [2, -15],                        // médio 9..12
    [13, 54], [15, 30], [16, 10], [17, -8],                    // anelar 13..16
    [24, 60], [28, 40], [30, 22], [32, 6],                     // mínimo 17..20
  ];
  // dedos que NÃO estão esticados: ponta volta para perto da palma (dobrado)
  const dobra = { 0: [[3, -18, 56], [4, -8, 64]], 1: [[7, -12, 48], [8, -11, 62]],
    2: [[11, 2, 44], [12, 3, 60]], 3: [[15, 16, 47], [16, 17, 62]], 4: [[19, 30, 53], [20, 31, 66]] };
  esticados.forEach((i) => {}); // nada: base já é "esticado"
  [0, 1, 2, 3, 4].forEach((i) => {
    if (!esticados.includes(i)) {
      const [dip, tip] = dobra[i];
      base[dip[0]] = [dip[1], dip[2]];
      base[tip[0]] = [tip[1], tip[2]];
    }
  });
  const c = Math.cos(rot), s = Math.sin(rot);
  return base.map(([x, y]) => {
    const X = x * escala, Y = y * escala;
    return { x: 0.5 + (X * c - Y * s) / 400, y: 0.5 + (X * s + Y * c) / 400, z: 0 };
  });
}

/* ---------- ângulo base ---------- */
ok('ângulo de 180° numa reta', Math.abs(M.angulo({ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 2, y: 0 }) - 180) < 0.01);
ok('ângulo de 90° num canto', Math.abs(M.angulo({ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: 1 }) - 90) < 0.01);
ok('ângulo 0 com pontos coincidentes não explode',
   Number.isFinite(M.angulo({ x: 0, y: 0 }, { x: 0, y: 0 }, { x: 1, y: 0 })));

/* ---------- mão aberta x punho ---------- */
const aberta = M.medirMao(mao([0, 1, 2, 3, 4]));
const punho = M.medirMao(mao([]));
ok('mão toda aberta -> 5 dedos', aberta.contagem === 5, JSON.stringify(aberta.vetor));
ok('punho -> 0 dedos', punho.contagem === 0, JSON.stringify(punho.vetor));
ok('ângulos separam bem (aberta > 150, punho < 100)',
   aberta.porDedo.slice(1).every((d) => d.ang > 150) && punho.porDedo.slice(1).every((d) => d.ang < 100),
   'aberta ' + aberta.porDedo.map((d) => d.ang.toFixed(0)).join('/'));

/* ---------- contagem 1..5 ---------- */
for (let n = 1; n <= 5; n++) {
  const est = n === 1 ? [1] : n === 2 ? [1, 2] : n === 3 ? [1, 2, 3] : n === 4 ? [1, 2, 3, 4] : [0, 1, 2, 3, 4];
  const m = M.medirMao(mao(est));
  ok(`${n} dedo(s) contados`, m.contagem === n, `deu ${m.contagem} (${m.vetor.map(Number).join('')})`);
}
ok('só o polegar também conta', M.medirMao(mao([0])).contagem === 1,
   M.medirMao(mao([0])).vetor.map(Number).join(''));

/* ---------- A PROVA: rotação ---------- */
/* o método y dos tutoriais quebra quando a mão gira; o ângulo não */
for (const rot of [-0.6, -0.3, 0.3, 0.6]) {
  const m = M.medirMao(mao([0, 1, 2, 3, 4], rot));
  ok(`mão aberta girada ${(rot * 57.3).toFixed(0)}° continua com 5 dedos`, m.contagem === 5,
     'deu ' + m.vetor.map(Number).join(''));
  const p = M.medirMao(mao([], rot));
  ok(`punho girado ${(rot * 57.3).toFixed(0)}° continua com 0`, p.contagem === 0,
     'deu ' + p.vetor.map(Number).join(''));
}
{
  /* A PROVA DE FOGO. Gira a mesma mão ABERTA em 90° (celular deitado, braço para o
     lado, mão entrando de lado na câmera). O método do y, que está em todo tutorial,
     desaba: de 5 dedos ele passa a enxergar 1 ou 2. O ângulo continua em 5. */
  const reto = M.medirMao(mao([0, 1, 2, 3, 4]));
  const deitada = M.medirMao(mao([0, 1, 2, 3, 4], Math.PI / 2));
  const yReto = reto.porDedo.slice(1).filter((d) => d.yUp).length;
  const yDeitada = deitada.porDedo.slice(1).filter((d) => d.yUp).length;
  ok('mão aberta de pé: 5 dedos pelo ângulo e 4 pelo y (o polegar já escapa)',
     reto.contagem === 5 && yReto === 4, `ang ${reto.contagem} / y ${yReto}`);
  ok('mão aberta deitada: ângulo continua 5', deitada.contagem === 5, 'deu ' + deitada.contagem);
  ok('mão aberta deitada: y desaba para 1-2', yDeitada <= 2, 'y achou ' + yDeitada);
  ok('por isso o app usa ângulo, não y', deitada.contagem - yDeitada >= 3);
}

/* ---------- zona morta ---------- */
ok('ângulo 130 mantém o estado anterior (zona morta)', M.decidir({ ang: 130 }, true) === true);
ok('â 130 sem histórico fica no lado dobrado (corte em 135)',
   M.decidir({ ang: 130 }, undefined) === false);
ok('á 145 sem histórico fica no lado esticado', M.decidir({ ang: 145 }, undefined) === true);
ok('ângulo 95 é dobrado', M.decidir({ ang: 95 }, true) === false);
ok('ângulo 165 é esticado', M.decidir({ ang: 165 }, false) === true);

/* ---------- escala: distância da câmera não muda a contagem ---------- */
for (const esc of [0.6, 1, 1.6]) {
  ok(`mão a ${esc}x de distância conta igual`, M.medirMao(mao([1, 2], 0, esc)).contagem === 2);
}

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
