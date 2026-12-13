/* Testes do mouse de dois dedos + area de video: contas puras do index.html.
   Roda com: node testes/tela-video.mjs  */
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const src = html.match(/<script type="module">([\s\S]*)<\/script>/)[1];

function extrair(inicio, fim) {
  const a = src.indexOf(inicio);
  const b = src.indexOf(fim, a);
  if (a < 0 || b < 0) throw new Error(`nao achei bloco ${inicio}`);
  return src.slice(a, b);
}

const preludio = `
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const hypot = (x, y) => Math.sqrt(x * x + y * y);
  const rad = (d) => (d * Math.PI) / 180;
  const TELA = { aspecto: 9/16 };
  let temVideo = true;
  const telaVideo = { paused: false, currentTime: 30, duration: 120 };
`;

const codigo = preludio +
  extrair('const TELA_DESENHO', 'function fonteDaTela(') +
  extrair('const BANCO = {', '/* ============================ tela virtual');

const ctx = {};
const api = new Function(codigo + `
  return { pontoNoQuad, pontoDoQuad, regiaoDaTela, tempoDaBarra, ALTURA_CONTROLES,
           BARRA_TELA, BOTOES_TELA, areaDoVideoDoTeste: null, normalizarVideo,
           linkDeVideoAceitavel, formatarTempo, formatarTamanho,
           setVideo: (v) => { temVideo = v; } };
`)();

let falhas = 0;
function ok(nome, cond, extra = '') {
  console.log(`${cond ? '✔' : '✘'} ${nome}${cond ? '' : '  ' + extra}`);
  if (!cond) falhas++;
}
const perto = (a, b, t = 1e-6) => Math.abs(a - b) <= t;

// --- quadrilatero de referencia: tela virada para a gente, 300x500 px ---
const q = [{ x: 100, y: 50 }, { x: 400, y: 50 }, { x: 400, y: 550 }, { x: 100, y: 550 }];

// pontoNoQuad
ok('centro do quadrilatero -> u,v = 0.5', (() => {
  const uv = api.pontoNoQuad({ x: 250, y: 300 }, q);
  return perto(uv.u, 0.5) && perto(uv.v, 0.5) && uv.dentro;
})());
ok('canto superior esquerdo -> 0,0', (() => {
  const uv = api.pontoNoQuad({ x: 100, y: 50 }, q);
  return perto(uv.u, 0) && perto(uv.v, 0) && uv.dentro;
})());
ok('fora do quadrilatero marca dentro = false', (() => {
  const uv = api.pontoNoQuad({ x: 50, y: 300 }, q);
  return uv.dentro === false;
})());

// ida e volta
ok('pontoDoQuad desfaz pontoNoQuad', (() => {
  for (const [u, v] of [[0.1, 0.2], [0.5, 0.5], [0.9, 0.8]]) {
    const p = api.pontoDoQuad(u, v, q);
    const volta = api.pontoNoQuad(p, q);
    if (!perto(volta.u, u, 1e-9) || !perto(volta.v, v, 1e-9)) return false;
  }
  return true;
})());

// quadrilatero inclinado (tela ancorada no mundo, girando)
const inclinado = [{ x: 120, y: 60 }, { x: 380, y: 40 }, { x: 400, y: 540 }, { x: 100, y: 520 }];
ok('ida e volta funciona com tela inclinada', (() => {
  for (const [u, v] of [[0.2, 0.3], [0.5, 0.9], [0.8, 0.1]]) {
    const volta = api.pontoNoQuad(api.pontoDoQuad(u, v, inclinado), inclinado);
    if (!perto(volta.u, u, 1e-6) || !perto(volta.v, v, 1e-6)) return false;
  }
  return true;
})());

// regioes
ok('centro da tela = corpo', api.regiaoDaTela({ u: 0.5, v: 0.45 }) === 'corpo');
ok('barra de tempo = barra', api.regiaoDaTela({ u: 0.5, v: api.BARRA_TELA.y }) === 'barra');
ok('botao play = botao:play', api.regiaoDaTela({ u: 0.5, v: 0.90 }) === 'botao:play');
ok('botao parar = botao:parar', api.regiaoDaTela({ u: 0.88, v: 0.90 }) === 'botao:parar');
ok('rodape = area', api.regiaoDaTela({ u: 0.15, v: 0.97 }) === 'area');
ok('sem ponto = fora', api.regiaoDaTela(null) === 'fora');

// barra de tempo
ok('inicio da barra -> 0', perto(api.tempoDaBarra({ u: api.BARRA_TELA.x0, v: 0.775 }), 0));
ok('fim da barra -> 1', perto(api.tempoDaBarra({ u: api.BARRA_TELA.x1, v: 0.775 }), 1));
ok('meio da barra -> 0.5', perto(api.tempoDaBarra({ u: 0.5, v: 0.775 }), 0.5, 1e-3));
ok('fora da barra nao estoura (clamp)', (() => {
  const antes = api.tempoDaBarra({ u: 0.0, v: 0.775 });
  const depois = api.tempoDaBarra({ u: 1.0, v: 0.775 });
  return antes === 0 && depois === 1;
})());

// repositorio
ok('link .mp4 direto passa', api.linkDeVideoAceitavel('https://x.com/a.mp4').ok);
ok('youtube e recusado com motivo', (() => {
  const r = api.linkDeVideoAceitavel('https://youtube.com/watch?v=1');
  return r.ok === false && /YouTube/.test(r.motivo);
})());
ok('link vazio e recusado', api.linkDeVideoAceitavel('').ok === false);
ok('normalizarVideo preenche padroes', (() => {
  const v = api.normalizarVideo({ blob: 'x' });
  return v.nome === 'vídeo' && v.tamanho === 0;
})());
ok('formatarTempo 125s -> 2:05', api.formatarTempo(125) === '2:05');
ok('formatarTamanho 2.5MB', /2,5 MB/.test(api.formatarTamanho(2.5 * 1024 * 1024)));

// --- a tela tem que caber na vista (senao esconde a camera) ---
const geo = new Function('const clamp=(v,a,b)=>(v<a?a:v>b?b:v);const rad=(d)=>d*Math.PI/180;const hypot=Math.hypot;' +
  html.slice(html.lastIndexOf('/*', html.indexOf('MATEMÁTICA')), html.lastIndexOf('/*', html.indexOf('fim da matemática'))) +
  '\nreturn {larguraQueCabe, quadDaTela, focalPx};')();
for (const aspecto of [0.5, 9 / 16, 1, 1.4, 1.78]) {
  const dist = 1.15, fov = 55, h = 1600, w = 900;
  const larg = geo.larguraQueCabe(aspecto, dist, fov);
  const q2 = geo.quadDaTela({ wM: larg, dist, escala: 1, aspecto, panX: 0, panY: 0 },
    { w: 1, x: 0, y: 0, z: 0 }, geo.focalPx(h, fov), w / 2, h / 2);
  const altura = Math.abs(q2[2].y - q2[1].y), largura = Math.abs(q2[1].x - q2[0].x);
  ok(`aspecto ${aspecto.toFixed(2)}: cabe na tela (${altura.toFixed(0)} de ${h} px)`,
    altura < h * 0.95 && altura > h * 0.3, `${largura.toFixed(0)}x${altura.toFixed(0)}`);
}

console.log(falhas ? `\n${falhas} FALHOU` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
