/* Testes da nova versão (index2.html): geometria da aba, gestos da mão,
   e uma trava contra os bugs antigos (ponta-cabeça / espelho duplo).
   Roda com: node testes/mao2.mjs */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../' + (process.env.ARQ || 'index2.html'), import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const cortar = (de, ate) => {
  const a = src.indexOf(de), b = src.indexOf(ate, a);
  if (a < 0 || b < 0) throw new Error('não achei: ' + de);
  return src.slice(a, b);
};

const codigo =
  cortar('const clamp =', '/* ============================== A MÃO =====') +
  cortar('const PONTAS =', '/* ================================ O APP =');

const preludioTeste = `
  const S = { W: 400, H: 800, video: { aspecto: 16/9 } };
`;
const M = new Function(preludioTeste + codigo + `
  return { mapearQuadro, paraTela, tamanhoDaAba, montarAba, dentro, dentroCirculo,
           regiaoDaAba, fracaoDaBarra, tamanhoDaMao, dedoEsticado, metricasDaMao,
           suavizar, criarMao, pegaAgora, atualizarMao, janela, arrasto,
           comecarArrasto, moverArrasto, terminarArrasto, linkAceitavel,
           formatarTempo, formatarTamanho, clamp };
`)();
// constantes usadas pelas funções acima mas declaradas na parte "A MÃO"
M.tamanhoDaMao = M.tamanhoDaMao;

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };
const perto = (a, b, t = 1e-6) => Math.abs(a - b) <= t;

/* ---------- 1) os bugs antigos não podem voltar ---------- */
const semComentarios = src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');
ok('nenhuma rotação no código (fim do ponta-cabeça)', !/rotate\s*\(/.test(semComentarios), 'achei rotate()');
ok('nenhum transform: rotate no CSS', !/transform[^;]*rotate/i.test(html));
ok('espelho aplicado 1x no desenho', (src.match(/ctx\.scale\(-1, 1\)/g) || []).length === 1,
   'achei ' + (src.match(/ctx\.scale\(-1, 1\)/g) || []).length);
/* A análise NÃO pode espelhar: se espelhar aqui e de novo em paraTela,
   a tela anda para o lado oposto à mão (bug relatado). */
ok('análise não espelha (espelho só no desenho e no paraTela)',
   !/\bd(?:ctx)?\.scale\(-1, 1\)/.test(src));
ok('canvas nunca se desenha nele mesmo', !/drawImage\(\s*palco/.test(src) && !/drawImage\(\s*ctx\.canvas/.test(src));

/* ---------- 2) câmera -> tela ---------- */
const mapa = M.mapearQuadro(1280, 720, 400, 800);   // câmera deitada, tela em pé
ok('câmera deitada em tela em pé cobre a tela', mapa.dh === 800 && mapa.dw >= 400, JSON.stringify(mapa));
const tela = M.paraTela({ x: 0.5, y: 0.5 }, mapa, 400, false);
ok('centro do modelo cai no centro da tela', perto(tela.x, 200, 0.001) && perto(tela.y, 400, 0.001), JSON.stringify(tela));
const esp = M.paraTela({ x: 0.2, y: 0.5 }, mapa, 400, true);
ok('com espelho, x 0.2 vai para a direita', esp.x > 200, String(esp.x));
const sem = M.paraTela({ x: 0.2, y: 0.5 }, mapa, 400, false);
ok('espelho é simétrico em relação ao centro', perto(esp.x + sem.x, 400, 0.001));

/* ---------- 3) tamanho da aba (3/5 da tela) ---------- */
const larga = M.tamanhoDaAba(400, 800, 16 / 9, 1);
ok('vídeo deitado: largura ~3/5 da tela', perto(larga.w, 240, 1), String(larga.w));
ok('vídeo deitado não passa de 78% da altura', larga.h <= 800 * 0.78 + 0.001, String(larga.h));
const alta = M.tamanhoDaAba(400, 800, 9 / 16, 1);
ok('vídeo em pé cabe na tela', alta.h <= 800 * 0.78 + 0.001 && alta.w > 0, JSON.stringify(alta));
const zoom = M.tamanhoDaAba(400, 800, 16 / 9, 1.35);
ok('tamanho NUNCA passa de 3/5 da tela (aba não foge)', zoom.w <= 400 * 0.6 + 0.001,
   `${larga.w} -> ${zoom.w}`);
const min = M.tamanhoDaAba(400, 800, 16 / 9, 0.3);
ok('nunca fica menor que 20% da tela', min.w >= 400 * 0.2 - 0.001, String(min.w));

/* ---------- 4) regiões da aba ---------- */
const aba = M.montarAba(200, 400, 400, 800, 16 / 9, 1);
ok('aba fica dentro da tela', aba.r.x >= 0 && aba.r.y >= 0 &&
   aba.r.x + aba.r.w <= 400.001 && aba.r.y + aba.r.h <= 800.001, JSON.stringify(aba.r));
ok('play no centro do botão', M.regiaoDaAba(aba, { x: aba.play.x, y: aba.play.y }) === 'play');
ok('parar no centro do botão', M.regiaoDaAba(aba, { x: aba.parar.x, y: aba.parar.y }) === 'parar');
ok('abrir no centro do botão', M.regiaoDaAba(aba, { x: aba.abrir.x, y: aba.abrir.y }) === 'abrir');
ok('meio da barra = barra', M.regiaoDaAba(aba, { x: aba.barra.x + aba.barra.w / 2, y: aba.barra.y + aba.barra.h / 2 }) === 'barra');
ok('centro do vídeo = corpo', M.regiaoDaAba(aba, { x: aba.r.x + aba.r.w / 2, y: aba.r.y + aba.r.h * 0.35 }) === 'corpo');
ok('longe da aba = fora', M.regiaoDaAba(aba, { x: 5, y: 5 }) === 'fora');
ok('barra: começo 0, fim 1', perto(M.fracaoDaBarra(aba, { x: aba.barra.x }), 0) &&
   perto(M.fracaoDaBarra(aba, { x: aba.barra.x + aba.barra.w }), 1));
ok('arrastar pra fora da barra não estoura', M.fracaoDaBarra(aba, { x: -999 }) === 0 &&
   M.fracaoDaBarra(aba, { x: 9999 }) === 1);

/* ---------- 4b) o rodapé não pode virar bola gigante ---------- */
for (const [nome, aspecto] of [['deitado', 16 / 9], ['em pé', 9 / 16], ['quadrado', 1]]) {
  const a = M.montarAba(200, 400, 400, 800, aspecto, 1);
  ok(`botão do play pequeno (${nome})`, a.play.r <= 16.001, 'raio ' + a.play.r.toFixed(1));
  ok(`botões dentro da aba (${nome})`,
     a.play.x - a.play.r > a.r.x && a.abrir.x + a.abrir.r < a.r.x + a.r.w);
  ok(`rodapé não engole o vídeo (${nome})`, a.rodape <= a.r.h * 0.3 + 0.001,
     `rodapé ${a.rodape.toFixed(0)} de ${a.r.h.toFixed(0)}`);
  ok(`barra e play na mesma linha (${nome})`, Math.abs(a.barra.y - a.play.y) < 0.001);
  ok(`barra não passa por cima do play (${nome})`, a.barra.x > a.play.x + a.play.r);
  ok(`tempo tem espaço fora da barra (${nome})`, a.barra.x + a.barra.w < a.abrir.x - a.abrir.r + 1);
}

/* ---------- 5) gestos da mão ---------- */
function maoFalsa({ pinca = false, fechada = false, doisDedos = false } = {}) {
  // mão sintética: 21 pontos, com as pontas posicionadas conforme o gesto
  const lm = Array.from({ length: 21 }, () => ({ x: 0.5, y: 0.5 }));
  lm[0] = { x: 0.5, y: 0.72 };            // pulso
  lm[5] = { x: 0.44, y: 0.58 };           // base do indicador
  lm[17] = { x: 0.58, y: 0.58 };          // base do mínimo
  lm[9] = { x: 0.5, y: 0.5 };             // base do médio
  if (pinca) { lm[4] = { x: 0.52, y: 0.46 }; lm[8] = { x: 0.53, y: 0.47 }; }
  else { lm[4] = { x: 0.34, y: 0.62 }; lm[8] = { x: 0.50, y: 0.22 }; }
  if (fechada) {
    [[4, 0.46, 0.62], [8, 0.46, 0.54], [12, 0.50, 0.53], [16, 0.55, 0.54], [20, 0.58, 0.56]]
      .forEach(([i, x, y]) => { lm[i] = { x, y }; });
  } else if (doisDedos) {
    /* v5: a decisão do dedo é por ÂNGULO na dobra, então a mão sintética
       precisa do nó base e da dobra de cada dedo — antes só a ponta era
       posicionada e os nós ficavam todos no centro (ângulo 135° = zona morta,
       o anelar voltava como esticado). Aqui o dedo dobrado é dobrado de verdade. */
    lm[13] = { x: 0.56, y: 0.56 }; lm[14] = { x: 0.55, y: 0.48 }; lm[15] = { x: 0.50, y: 0.48 };
    lm[17] = { x: 0.58, y: 0.58 }; lm[18] = { x: 0.57, y: 0.50 }; lm[19] = { x: 0.52, y: 0.50 };
    lm[8] = { x: 0.46, y: 0.22 }; lm[12] = { x: 0.52, y: 0.20 };
    /* ponta dobrada volta para DENTRO do dedo, não para o lado */
    lm[16] = { x: 0.51, y: 0.54 }; lm[20] = { x: 0.53, y: 0.56 };
    lm[7] = { x: 0.46, y: 0.40 }; lm[6] = { x: 0.46, y: 0.32 };
    lm[11] = { x: 0.52, y: 0.38 }; lm[10] = { x: 0.52, y: 0.30 };
    lm[3] = { x: 0.36, y: 0.60 }; lm[2] = { x: 0.38, y: 0.64 };
  } else if (!pinca) {
    [[8, 0.46, 0.22], [12, 0.52, 0.20], [16, 0.57, 0.22], [20, 0.60, 0.26]]
      .forEach(([i, x, y]) => { lm[i] = { x, y }; });
    for (const [p, a, b] of [[8, 7, 6], [12, 11, 10], [16, 15, 14], [20, 19, 18]]) {
      lm[a] = { x: lm[p].x, y: lm[p].y + 0.10 };
      lm[b] = { x: lm[p].x, y: lm[p].y + 0.16 };
    }
    lm[3] = { x: 0.36, y: 0.60 }; lm[2] = { x: 0.39, y: 0.64 };
  }
  return lm;
}
const mPinça = M.metricasDaMao(maoFalsa({ pinca: true }));
const mAberta = M.metricasDaMao(maoFalsa());
const mFechada = M.metricasDaMao(maoFalsa({ fechada: true }));
const mDois = M.metricasDaMao(maoFalsa({ doisDedos: true }));

ok('pinça dá valor baixo', mPinça.pinca < 0.4, mPinça.pinca.toFixed(2));
ok('mão aberta dá pinça alta', mAberta.pinca > 0.9, mAberta.pinca.toFixed(2));
ok('mão aberta não é considerada fechada', mAberta.fechada === false);
ok('mão fechada é reconhecida', mFechada.fechada === true);
ok('dois dedos é reconhecido', mDois.doisDedos === true, JSON.stringify(mDois.esticados));
ok('pega por pinça', M.pegaAgora(mPinça) === 'pinca');
ok('pega por mão fechada', M.pegaAgora(mFechada) === 'fechada');
ok('pega por dois dedos', M.pegaAgora(mDois) === 'dois');
ok('mão aberta não pega', M.pegaAgora(mAberta) === '');

/* ---------- 6) ciclo pegar / soltar com bloqueio ---------- */
const estado = M.criarMao();
const e1 = M.atualizarMao(estado, mPinça, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 1000);
ok('primeiro toque inicia a pega', e1.inicio === true && e1.modo === 'pinca');
const e2 = M.atualizarMao(estado, mPinça, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 1100);
ok('continuar pegando não repete o início', e2.inicio !== true);
const e3a = M.atualizarMao(estado, mAberta, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 1200);
ok('um quadro sem gesto ainda NÃO solta (a 6fps isso derrubava a aba)', e3a.fim !== true);
const e3 = M.atualizarMao(estado, mAberta, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 1600);
ok('depois de ~320ms sem gesto, solta', e3.fim === true && estado.segurando === false);
const e4 = M.atualizarMao(estado, mPinça, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 1650);
ok('logo depois de soltar, ignora (anti-tremor)', e4.inicio !== true, 'bloqueio até ' + estado.bloqueioAte);
const e5 = M.atualizarMao(estado, mPinça, { dw: 400, dh: 800, ox: 0, oy: 0 }, 400, false, 2000);
ok('passado o bloqueio, pega de novo', e5.inicio === true);

/* ---------- 7) cursor ---------- */
ok('cursor sem histórico nasce no ponto', perto(M.suavizar(null, { x: 10, y: 20 }).x, 10));
const suave = M.suavizar({ x: 0, y: 0 }, { x: 100, y: 0 });
ok('cursor suaviza sem travar', suave.x > 0 && suave.x <= 100, String(suave.x));
const rapido = M.suavizar({ x: 0, y: 0 }, { x: 900, y: 0 });
ok('movimento rápido segue quase direto', rapido.x > 500, String(rapido.x));

/* ---------- 8) arrastar a aba ---------- */
M.janela.cx = 200; M.janela.cy = 400;
M.comecarArrasto(aba, { x: 260, y: 430 });
ok('pega no meio: aba não pula', M.janela.cx === 200 && M.janela.cy === 400);
M.moverArrasto({ x: 300, y: 400 });
ok('arrastar desloca a aba junto', M.janela.cx === 240 && M.janela.cy === 370,
   `${M.janela.cx},${M.janela.cy}`);
M.terminarArrasto();
M.moverArrasto({ x: 0, y: 0 });
ok('soltou: aba fica onde está', M.janela.cx === 240);

/* ---------- 9) links e formatos ---------- */
ok('link .mp4 passa', M.linkAceitavel('https://x.com/v.mp4').ok);
ok('youtube é recusado', M.linkAceitavel('https://youtube.com/watch?v=1').ok === false);
ok('link vazio é recusado', M.linkAceitavel('').ok === false);
ok('tempo 125s = 2:05', M.formatarTempo(125) === '2:05');
ok('tamanho em MB usa vírgula', /2,5 MB/.test(M.formatarTamanho(2.5 * 1048576)));

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);

/* ---------- 10) A MALHA TEM QUE CAIR EM CIMA DA MÃO REAL ----------
   Câmera frontal mostra o mundo espelhado na tela. A análise usa o quadro
   CRU e paraTela espelha uma vez. Se espelhar duas vezes, a tela anda para
   o lado oposto (bug relatado pelo Eduardo). */
{
  const html = fs.readFileSync(new URL('../' + (process.env.ARQ || 'index2.html'), import.meta.url), 'utf8');
  const js = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
  const semComentarios = js.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');
  ok('análise NÃO espelha o quadro (só paraTela espelha)',
     !/d\.scale\(-1, 1\)/.test(semComentarios) && !/dctx\.scale\(-1, 1\)/.test(semComentarios));
  ok('só UMA chamada de scale(-1,1) sobrou (a do desenho da câmera)',
     (semComentarios.match(/scale\(-1, 1\)/g) || []).length === 1,
     'achei ' + (semComentarios.match(/scale\(-1, 1\)/g) || []).length);

  // mão na METADE ESQUERDA da imagem crua -> tem que aparecer à ESQUERDA da tela
  const mapa = M.mapearQuadro(1280, 720, 400, 800);
  const esquerda = M.paraTela({ x: 0.25, y: 0.5 }, mapa, 400, true);
  ok('mão bruta à esquerda aparece à esquerda (não inverte)', esquerda.x < 200, String(esquerda.x.toFixed(0)));
  // e o desenho da câmera espelha, então o que está na esquerda crua aparece na direita DA IMAGEM
  ok('o desenho da câmera espelha a imagem uma vez', /ctx\.scale\(-1, 1\)/.test(semComentarios));
}

/* ---------- 11) OS TRÊS GESTOS, COM MÃOS DE VERDADE ----------
   Bug relatado: "fechei a mão e não fez diferença". A mão fechada real tem
   o polegar ENCOSTADO na ponta do indicador (pinça mede ~0), então só dá
   para separar olhando se o indicador está esticado. */
{
  const base = () => {
    const lm = Array.from({ length: 21 }, () => ({ x: 0.5, y: 0.5 }));
    lm[0] = { x: 0.50, y: 0.80 }; lm[5] = { x: 0.42, y: 0.60 };
    lm[9] = { x: 0.50, y: 0.58 }; lm[13] = { x: 0.57, y: 0.59 }; lm[17] = { x: 0.60, y: 0.64 };
    return lm;
  };
  const dobrar = (lm) => {
    [[8, 0.45, 0.62], [12, 0.50, 0.61], [16, 0.56, 0.62], [20, 0.61, 0.65],
     [7, 0.43, 0.55], [6, 0.44, 0.59], [11, 0.50, 0.54], [10, 0.50, 0.58],
     [15, 0.57, 0.55], [14, 0.57, 0.59], [19, 0.62, 0.59], [18, 0.62, 0.62]]
      .forEach(([i, x, y]) => { lm[i] = { x, y }; });
    return lm;
  };
  const fechada = dobrar(base());
  fechada[4] = { x: 0.44, y: 0.63 }; fechada[3] = { x: 0.41, y: 0.66 };

  const pinca = dobrar(base());
  pinca[4] = { x: 0.50, y: 0.30 }; pinca[3] = { x: 0.45, y: 0.40 };
  pinca[8] = { x: 0.49, y: 0.29 }; pinca[7] = { x: 0.48, y: 0.42 }; pinca[6] = { x: 0.46, y: 0.51 };

  const aberta = base();
  [[8, 0.40, 0.28], [12, 0.50, 0.25], [16, 0.60, 0.27], [20, 0.68, 0.33],
   [7, 0.41, 0.40], [6, 0.41, 0.36], [11, 0.50, 0.38], [10, 0.50, 0.32],
   [15, 0.59, 0.40], [14, 0.59, 0.35], [19, 0.67, 0.44], [18, 0.66, 0.39]]
    .forEach(([i, x, y]) => { aberta[i] = { x, y }; });
  aberta[4] = { x: 0.30, y: 0.66 }; aberta[3] = { x: 0.33, y: 0.68 };

  const mF = M.metricasDaMao(fechada);
  const mP = M.metricasDaMao(pinca);
  const mA = M.metricasDaMao(aberta);
  ok('mão fechada real -> pega "fechada"', M.pegaAgora(mF) === 'fechada', 'deu ' + M.pegaAgora(mF));
  ok('pinça real -> pega "pinca"', M.pegaAgora(mP) === 'pinca', 'deu ' + M.pegaAgora(mP));
  ok('mão aberta -> não pega', M.pegaAgora(mA) === '');
  ok('fechada e pinça são gestos distintos', M.pegaAgora(mF) !== M.pegaAgora(mP));
}
