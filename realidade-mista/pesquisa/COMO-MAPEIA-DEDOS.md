# Mapear os dedos: 1, 2, 3, 4, 5 — cada um uma ação

Pesquisa de 13/12/2026, com dado do vídeo `HTM2.mp4` (o Eduardo usando o app de verdade).
Objetivo: sair do "pega/solta" e ter **cada dedo com um comando**, sem disparar sozinho.

---

## 1. O que o MediaPipe entrega (e o que ele NÃO entrega)

21 pontos por mão, cada um com `x`, `y`, `z` normalizados (0..1):

| Dedo | MCP (base) | PIP | DIP | TIP (ponta) |
|---|---|---|---|---|
| polegar | 2 | — | 3 (IP) | **4** |
| indicador | 5 | 6 | 7 | **8** |
| médio | 9 | 10 | 11 | **12** |
| anelar | 13 | 14 | 15 | **16** |
| mínimo | 17 | 18 | 19 | **20** |

Ponto **0** = pulso. `z` é profundidade relativa ao pulso (menor = mais perto da câmera).

**O modelo NÃO diz "quantos dedos estão levantados".** Ele entrega coordenadas; contar dedos é
conta nossa. É aí que os projetos erram — e onde está a graça.

> `x` vem relativo ao quadro. Como o app espelha a imagem para parecer espelho, o rótulo
> `Left`/`Right` do MediaPipe fica trocado em relação à sua mão real. Não atrapalha a contagem
> por ângulo (que não usa lado), mas atrapalha o polegar na regra "tip.x < mcp.x".

---

## 2. Três jeitos de decidir "o dedo está esticado"

### A) Comparar o y da ponta com o y do PIP — o que quase todo tutorial usa
```js
esticado = lm[ponta].y < lm[pip].y      // ponta mais "alta" na imagem
```
- simples, 1 linha
- **quebra quando a mão inclina.** Mão deitada (celular deitado, braço esticado) dá leitura
  invertida. É um dos motivos do "fechei a mão e não aconteceu nada".

### B) Ângulo na junta — **o certo para nós**
```js
const a = angulo(lm[mcp], lm[pip], lm[tip]);
const esticado = a > 160;   // dedo reto
const dobrado  = a < 100;   // dobrado na palma
// entre 100 e 160 = zona morta: não decide, mantém o estado anterior
```
- **não depende de rotação** — funciona com a mão em qualquer sentido
- a zona morta evita piscar quando o dedo está no meio do movimento
- é o método recomendado para o `index5`

### C) Distância normalizada (checagem cruzada)
```js
const esticado = dist(lm[tip], lm[0]) / dist(lm[mcp], lm[0]) > 1.6;
```
- barato e robusto
- precisa calibrar por pessoa → usar o **tamanho da palma** como régua:
  `S = dist(lm[5], lm[17])` (nós do indicador ao mínimo). Assim tudo vira fração de mão,
  não de pixel, e a distância da câmera deixa de importar.

**Decisão:** **B como principal** e **C como desempate** quando B cair na zona morta.
Isso elimina de uma vez o problema de rotação e o de distância.

### O polegar é caso separado
Ele não tem PIP e se move para o lado. Bons indicadores:
```js
const abertura = dist(lm[4], lm[17]) / S;                  // ponta do polegar x base do mínimo
const polegarEsticado = angulo(lm[2], lm[3], lm[4]) > 150 && abertura > 1.1;
```

---

## 3. Contar 1..5 e transformar em comando

Estado = vetor de 5 booleanos: `[polegar, indicador, médio, anelar, mínimo]`.

| Dedos | Vetor | Comando sugerido | Por quê |
|---|---|---|---|
| 0 (punho) | `00000` | **pegar e arrastar** a aba | é o mais fácil de acertar |
| 1 (indicador) | `01000` | **play / pausa** | gesto de "apertar botão", natural |
| 2 (paz) | `01100` | **pegar e arrastar** (alternativa) | já usado no 2..4 |
| 3 | `01110` | **mostrar / esconder controles** | gesto raro, bom para alternar |
| 4 | `01111` | **abrir a lista de vídeos** | idem |
| 5 (mão aberta) | `11111` | **soltar tudo / voltar** | é o repouso: não deve disparar ação destrutiva |
| só polegar | `10000` | **parar o vídeo** | universal |
| pinça | dist(4,8) pequena | **clique** (é o cursor) | precisão |

### Movimentos (trajetória, não pose)
Guardando os últimos ~400 ms do cursor dá para medir direção e velocidade:

| Movimento | Comando |
|---|---|
| deslizar ↔ | avançar / voltar 10 s |
| deslizar ↕ | zoom da aba |
| pinça parada + fecha | clique |
| círculo pequeno | deixar de fora: confunde muito |

**Regra de ouro tirada do seu vídeo:** não use a mesma pose para "estado contínuo" e para
"ação". Punho e paz = contínuo (segurar). Indicador, 3 e 4 dedos = **ação única**
(dispara uma vez e trava até voltar à mão aberta).

---

## 4. O que derrubou as versões 1 a 4: barulho

No `HTM2.mp4` o app estava a **6 fps** — uma leitura a cada 166 ms. Com tão poucas leituras,
qualquer regra simples pisca. O que é necessário:

1. **Histerese:** mudar de gesto só com o mesmo resultado em **N leituras seguidas**.
   `N = max(2, 250 ms / intervalo)` → a 6 fps: 2; a 30 fps: 7.
2. **Zona morta:** ângulo entre 100° e 160° não decide nada.
3. **Trava:** depois de ação única, ignorar gestos até a mão voltar a "aberta".
4. **Cooldown:** ~300 ms entre duas ações iguais.
5. **Suavizar a posição, não o gesto.** O cursor pode ter média exponencial; o gesto **não** —
   suavizar booleano atrasa o reconhecimento e faz o usuário "apertar de novo".

Números medidos no seu vídeo (lidos no painel do próprio app):

| Momento | O que o app leu | pinça |
|---|---|---|
| 1,7 s | PINÇA segurando | 0,35 |
| 13,6 s | mão aberta | 0,81 |
| 22,2 s | MÃO FECHADA segurando | 0,12 |
| 29,0 s | mão aberta | 0,70 |

**A sua mão separa bem** (0,12 no punho contra 0,70/0,81 aberta). O problema nunca foi
reconhecer gesto — foi fps e a aba fugindo.

---

## 5. Como medir *a sua* mão (não a média da internet)

`pesquisa/bancada.html` (abre no celular, precisa https/localhost):

- desenha os 21 pontos e, **por dedo**, o ângulo e a distância normalizada;
- mostra o vetor de 5 dedos e a contagem;
- botões "esta pose é: punho / 1 / 2 / 3 / 4 / 5 / pinça" gravam os valores;
- exporta um JSON → você me manda e eu cravo os limites com **o seu** dado.

---

## 6. Plano do `index5` (só depois de testar o 4)

1. Contagem por **ângulo** (independente de rotação) com zona morta.
2. Mapa de ações da tabela, com trava e cooldown.
3. Entrada de "modo": punho/paz = arrastar; indicador = play; 3/4 dedos = ação única.
4. Treinador na tela mostrando o vetor `11111` e a contagem.
5. Manter o que já funciona: aba 3/5, espelho único, motor leve.

## 7. Limites honestos
- Sem profundidade real: o `z` serve para "perto/longe", não para centímetros.
- Mão na borda do quadro perde pontos → a contagem oscila.
- Duas mãos ao mesmo tempo (uma arrastando, outra clicando) ainda é frágil: deixar para depois.
- 3 vs 4 dedos é o mais difícil; por isso fica para depois do 1, 2 e 5, que separam com folga.

## 6. Prova numérica (o que já está medido e testado)

Rodei a contagem contra mãos sintéticas em `testes/dedos.mjs` — 30 verificações, todas verdes:

| situação | ângulo (método da bancada) | `tip.y < pip.y` (tutorial) |
|---|---|---|
| mão aberta, de pé | **5 dedos** | 4 (polegar escapa já aqui) |
| mão aberta girada ±17° / ±34° | **5 dedos** | 4 |
| mão aberta **deitada 90°** (celular deitado) | **5 dedos** | 1–2 → desaba |
| punho, de pé e girado até 34° | **0 dedos** | 0 |
| 1 / 2 / 3 / 4 / 5 esticados, um por um | **acerta todos** | — |
| polegar sozinho | **1** | 0 (não vê polegar) |
| mão a 0,6× / 1× / 1,6× de distância | **mesma contagem** | — |

Conclusão prática: o app conta por **ângulo na dobra**, com polegar por regra própria.
O `y` não entra em lugar nenhum — é justamente o que faz os demos da internet
"perderem" dedos quando o celular está deitado ou o braço entra de lado.

Zona morta: ângulo entre 100° e 160° **não muda** a decisão anterior.
Sem histórico nenhum, o corte é 135°.

## 7. Como ler o resultado da bancada

A bancada grava, para cada pose que você fizer, a média de ~900 ms e exporta um JSON assim:

```json
{ "punho": { "ang": [..], "contagem": 0 }, "1": { ... }, "5": { ... }, "pinca": { ... } }
```

Com esses números eu ajusto os cortes para a **sua** mão (algumas pessoas têm o
indicador que não dobra além de 120°, outras têm o polegar que sai muito aberto).
Hoje o app usa 100°/160°; se a sua mão pedir, vira 105°/150° — e eu provo com um
teste antes de publicar.
