/* Testes da matemática do app (projeção, giroscópio, textura na tela).
   Roda sem navegador:  node realidade-mista/testes/geometria.mjs
   Copia as funções direto do index.html para testar o que é publicado. */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
const aqui = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(aqui, '..', 'index.html'), 'utf8');
const ini = html.indexOf('MATEMÁTICA'), fim = html.indexOf('fim da matemática');
const codigo = html.slice(html.lastIndexOf('/*',ini), html.lastIndexOf('/*',fim));
const helpers='const clamp=(v,a,b)=>(v<a?a:v>b?b:v);const rad=(d)=>d*Math.PI/180;const hypot=Math.hypot;';
const M=new Function(helpers+codigo+`
return {quadDaTela,cantosDaTela,focalPx,quatDaBussola,qMul,qInv,qNorm,qRot,afimTriangulo};`)();
const T=(o={})=>({wM:.62,dist:1.25,escala:1,aspecto:9/16,panX:0,panY:0,...o});
const focal=M.focalPx(800,55), cx=400, cy=500, id={w:1,x:0,y:0,z:0};
const rel=(atual,ancora)=>M.qNorm(M.qMul(M.qInv(atual),ancora)); // igual ao app
const fmt=q=>q?q.map(p=>`(${p.x.toFixed(0)},${p.y.toFixed(0)})`).join(' '):'null';
const centro=q=>q?{x:(q[0].x+q[1].x+q[2].x+q[3].x)/4,y:(q[0].y+q[1].y+q[2].y+q[3].y)/4}:null;
let falhas=0;
const ok=(n,c,x='')=>{if(!c){falhas++;console.log('FALHOU',n,x)}else console.log('ok  ',n,x)};

const base=M.quadDaTela(T(),id,focal,cx,cy);
ok('parado: desenha',!!base&&base.every(p=>isFinite(p.x)&&isFinite(p.y)),fmt(base));
ok('parado: retângulo centrado e simétrico',
   Math.abs(centro(base).x-cx)<1e-6 && Math.abs(centro(base).y-cy)<1e-6);
ok('tela na vertical ocupa a vista', (base[0].y-base[2].y)>800*.6, `${(base[0].y-base[2].y).toFixed(0)} de 800 px`);

// aproximação de pequeno ângulo: yaw 2° desloca o centro em -focal*tan(2°)
const yaw2=M.quadDaTela(T(),rel(M.quatDaBussola(-2,90,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
const esperado=-focal*Math.tan(2*Math.PI/180);
ok('yaw 2 graus desloca o esperado', Math.abs(centro(yaw2).x-cx-esperado)<8,
   `deslocou ${(centro(yaw2).x-cx).toFixed(1)} px, esperado ${esperado.toFixed(1)}`);

// yaw direita 25 -> tela p/ esquerda; yaw esquerda -> p/ direita
const yawR=M.quadDaTela(T(),rel(M.quatDaBussola(-25,90,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
const yawL=M.quadDaTela(T(),rel(M.quatDaBussola(25,90,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
ok('girar p/ direita joga tela p/ esquerda', centro(yawR).x < cx-100, fmt(yawR));
ok('girar p/ esquerda joga tela p/ direita', centro(yawL).x > cx+100, fmt(yawL));
ok('lados são espelhados', Math.abs((centro(yawR).x-cx)+(centro(yawL).x-cx))<1);

// pitch: apontar a câmera p/ baixo (beta menor) -> tela sobe
const pitD=M.quadDaTela(T(),rel(M.quatDaBussola(0,60,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
const pitU=M.quadDaTela(T(),rel(M.quatDaBussola(0,120,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
ok('apontar p/ baixo: tela sobe', centro(pitD).y < cy-100, fmt(pitD));
ok('apontar p/ cima: tela desce', centro(pitU).y > cy+100, fmt(pitU));

// retorno exato
const volta=M.quadDaTela(T(),rel(M.quatDaBussola(0,90,0,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
ok('voltou ao lugar: imagem idêntica', volta.every((p,i)=>Math.abs(p.x-base[i].x)<1e-9&&Math.abs(p.y-base[i].y)<1e-9));

// paisagem ancorada
const pais=M.quadDaTela(T(),rel(M.quatDaBussola(30,0,0,Math.PI/2),M.quatDaBussola(30,0,0,Math.PI/2)),focal,cx,cy);
ok('ancorado em paisagem fica reto', pais.every((p,i)=>Math.abs(p.x-base[i].x)<1e-9&&Math.abs(p.y-base[i].y)<1e-9));

// roll: girar o celular no próprio eixo gira a tela ao contrário
const roll=M.quadDaTela(T(),rel(M.quatDaBussola(0,90,20,0),M.quatDaBussola(0,90,0,0)),focal,cx,cy);
const angulo=q=>Math.atan2(q[1].y-q[0].y,q[1].x-q[0].x)*180/Math.PI;
const tilt=(q)=>{const a=angulo(q); return ((a%180)+180)%180;};
ok('roll de 20 graus inclina a tela', !!(roll&&Math.abs(tilt(roll)-tilt(base))>5),
   `inclinação ${roll?tilt(roll).toFixed(1):'-'}° (parado ${tilt(base).toFixed(1)}°)`);

// zoom e distância
const z2=M.quadDaTela(T({escala:2}),id,focal,cx,cy);
ok('escala 2 dobra a largura', Math.abs((z2[1].x-z2[0].x)/(base[1].x-base[0].x)-2)<1e-9);
const d2=M.quadDaTela(T({dist:2.5}),id,focal,cx,cy);
ok('2x de distância = metade', Math.abs((d2[1].x-d2[0].x)/(base[1].x-base[0].x)-0.5)<1e-9);
ok('pan empurra pixels', (()=>{const p=M.quadDaTela(T({panX:30,panY:-20}),id,focal,cx,cy);
  return Math.abs(p[0].x-base[0].x-30)<1e-9&&Math.abs(p[0].y-base[0].y+20)<1e-9;})());

// textura -> quadrilátero (afim)
const qd=[{x:100,y:200},{x:700,y:150},{x:660,y:900},{x:120,y:950}];
const tri=(t0,t1,t2,p0,p1,p2)=>{const m=M.afimTriangulo(t0,t1,t2,p0,p1,p2);
  const f=p=>({x:m[0]*p.x+m[2]*p.y+m[4],y:m[1]*p.x+m[3]*p.y+m[5]});return f;};
const t1=tri({x:0,y:0},{x:540,y:0},{x:540,y:960},qd[0],qd[1],qd[2]);
const t2=tri({x:0,y:0},{x:540,y:960},{x:0,y:960},qd[0],qd[2],qd[3]);
ok('afim tri 1 bate nos 3 cantos', [[{x:0,y:0},qd[0]],[{x:540,y:0},qd[1]],[{x:540,y:960},qd[2]]]
  .every(([u,p])=>{const r=t1(u);return Math.abs(r.x-p.x)<1e-6&&Math.abs(r.y-p.y)<1e-6;}));
ok('afim tri 2 fecha o quarto canto', (()=>{const r=t2({x:0,y:960});return Math.abs(r.x-qd[3].x)<1e-6&&Math.abs(r.y-qd[3].y)<1e-6;})());

console.log(falhas?`\n${falhas} FALHA(S)`:'\nTUDO OK');
