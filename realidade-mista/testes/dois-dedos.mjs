/* Teste de ponta a ponta do gesto de dois dedos (mouse + tempo do vídeo).
   Copia as funções do index.html e simula a sequência real de quadros.
   Roda com: node testes/dois-dedos.mjs */
import fs from 'node:fs';
const aqui = new URL('.', import.meta.url).pathname;
const html = fs.readFileSync(aqui + '../index.html', 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];
const cortar = (de, ate) => { const a = src.indexOf(de), b = src.indexOf(ate, a); if (a < 0) throw new Error(de); return src.slice(a, b); };

const preludio = `
const clamp=(v,a,b)=>(v<a?a:v>b?b:v); const hypot=Math.hypot;
let temVideo=true, statusEl={textContent:''}, maos=[];
const telaVideo={paused:false,currentTime:30,duration:200,
  play(){this.paused=false;return {catch(){}};}, pause(){this.paused=true;}};
const TELA={aspecto:9/16};
function formatarTempo(s){const t=Math.max(0,+s||0),m=Math.floor(t/60),g=Math.floor(t%60);return m+':'+String(g).padStart(2,'0');}
`;
const codigo = preludio +
  cortar('const TELA_DESENHO', 'function fonteDaTela(') +
  cortar('const cursor2 = {', '/* ============================ desenho da mão ========================== */').split('const maos = [')[0] +
  'let quadAtual = null;' +
  `function pontoNoQuad(p,q){return q && q.uv ? q.uv : null;}` +   // o teste injeta o uv
  cortar('/* Meio entre as duas pontas do indicador (dedo 8) de duas mãos. */',
         '/* ============================ desenho da mão ========================== */').split('const maos = [')[0];

const api = new Function(codigo + `
 return { cursor2, processarDoisDedos, soltarDoisDedos, liberarDoisDedos,
          setQuad: (q) => { quadAtual = q; }, telaVideo, TELA };
`)();

const m = { W: 400, H: 800, dw: 400, dh: 800, ox: 0, oy: 0 };
const mao = (x, y) => { const lm = Array.from({ length: 21 }, () => ({ x: 0, y: 0, z: 0 })); lm[8] = { x, y, z: 0 }; return { h: { lm, alfa: 1 }, pincando: false, solto: true, met: {}, tela: { x, y } }; };

let falhas = 0;
const ok = (n, c, x = '') => { console.log(`${c ? '✔' : '✘'} ${n}${c ? '' : '  ' + x}`); if (!c) falhas++; };

// ---- 1) duas maos no centro da tela: cursor aparece, nada dispara
api.setQuad([{ x: 0, y: 0, u: 0, v: 0 }]);
api.cursor2.estado = 'fora';
api.processarDoisDedos(m, [mao(0.4, 0.3), mao(0.6, 0.3)]);
ok('duas mãos acendem o cursor', api.cursor2.ativo === true);
ok('cursor fica no meio dos indicadores', Math.abs(api.cursor2.x - 200) < 1 && Math.abs(api.cursor2.y - 240) < 1, `${api.cursor2.x},${api.cursor2.y}`);
ok('ainda não deu comando nenhum', api.cursor2.estado === 'parado');

// ---- 2) uma mao some: cursor apaga (nao inventa clique)
api.processarDoisDedos(m, [mao(0.4, 0.3)]);
ok('com uma mão só o cursor apaga', api.cursor2.ativo === false);

// ---- 3) as duas voltam e as maos somem -> toque solta = play/pause
api.cursor2.estado = 'fora'; api.cursor2.bloqueado = false;
api.cursor2.alvo = 'corpo';
api.processarDoisDedos(m, [mao(0.4, 0.3), mao(0.6, 0.3)]);
api.cursor2.alvo = 'corpo';
api.soltarDoisDedos();
ok('toque no vídeo solta play/pause', api.cursor2.bloqueado === true, 'bloqueado=' + api.cursor2.bloqueado);
ok('pausou o vídeo', api.telaVideo.paused === true);

// ---- 4) enquanto bloqueado, juntar as maos nao dispara de novo
api.telaVideo.paused = true;
api.processarDoisDedos(m, [mao(0.4, 0.3), mao(0.6, 0.3)]);
api.soltarDoisDedos();
ok('bloqueado não repete comando', api.telaVideo.paused === true);
ok('continua bloqueado até a mão sair', api.cursor2.bloqueado === true);

// ---- 5) mao saiu de verdade -> libera
api.maos = [];
api.liberarDoisDedos();
ok('liberou quando a mão saiu do quadro', api.cursor2.bloqueado === false);

// ---- 6) arrastar a barra muda o tempo
api.telaVideo.paused = false; api.telaVideo.currentTime = 0;
api.cursor2.estado = 'fora'; api.cursor2.bloqueado = false;
const comUv = (u, v, x = 200, y = 400) => {
  const o = mao(x / 400, y / 800); o.h.lm[8] = { x: x / 400, y: y / 800 };
  api.setQuad({ uv: { u, v, dentro: true } });
  return o;
};
// entra com o cursor em cima da barra
api.cursor2.alvo = 'barra';
api.processarDoisDedos(m, [comUv(0.5, 0.775), comUv(0.5, 0.775)]);
ok('em cima da barra vira alvo barra', api.cursor2.alvo === 'barra', api.cursor2.alvo);
// arrasta para a direita
api.processarDoisDedos(m, [comUv(0.8, 0.775, 320, 400), comUv(0.8, 0.775, 320, 400)]);
ok('arrastar na barra mexeu no play', api.telaVideo.currentTime > 100, 'tempo=' + api.telaVideo.currentTime.toFixed(0));
ok('marcou que arrastou o tempo', api.cursor2.arrastouTempo === true);

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
