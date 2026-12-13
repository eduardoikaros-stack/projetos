# 🖐️ Mãos AR — realidade mista no navegador

Mão em **malha sobreposta** na câmera + **tela virtual presa no mundo**, igual ao
vídeo de realidade mista do Meta Quest 3 — só com o celular, sem headset e sem
instalar nada. Base: o motor do `c20-camera.html` (MediaPipe Tasks Vision, mesma
GPU/CPU e mesmo jeito de baixar modelo), que já funcionou no seu aparelho.

**Ainda NÃO está publicado** (pedido do Eduardo: nada no GitHub por enquanto).
Para rodar agora: abra o arquivo `realidade-mista/index.html` no celular na mesma
rede (ou sirva a pasta com um servidor local). A câmera precisa de `https://` ou
de `localhost`; a prévia `previa.html` funciona até abrindo o arquivo direto.

---

## O que ele faz

| Recurso | Como funciona |
|---|---|
| **Mão em malha** | 21 pontos da mão viram uma silhueta de verdade: palma + 5 dedos com largura de dedo, teias entre os dedos, halo de vidro, recheio translúcido (dá para ver sua mão de verdade por baixo) e contorno só por fora. |
| **Tela virtual** | Um retângulo no espaço, desenhado com a projeção do campo de visão da câmera. Não fica colada no vidro: ela fica **presa no lugar do mundo**. |
| **Ancoragem (giroscópio)** | Botão 🎯 grava a posição do celular; girar/apontar o celular move a tela ao contrário, como se ela estivesse parada na sala. |
| **Oclusão** | A mão é desenhada **depois** da tela: ela passa na frente, exatamente o efeito do vídeo. |
| **Pinça** | Encostar polegar + indicador (🤏) **pega** a tela e arrasta. Duas mãos pinçando = **zoom** e mover. |
| **Repositório de vídeos** | Botão 📺 abre a lista de vídeos **guardados no próprio aparelho** (não vai para servidor). Dá para escolher vários arquivos do celular ou colar link direto `.mp4`. Sem vídeo, a tela mostra uma demonstração animada. |
| **Dois dedos = mouse** | Com as duas mãos no quadro, aparece um cursor no meio dos dois indicadores. Tocar num botão da tela dá play/pause ou parar; tocar no meio do vídeo também. |
| **Segurar 2 dedos no tempo** | Com o cursor em cima da barra de tempo, **arrastar** muda o play (igual a barra do YouTube). O tempo aparece escrito (`0:52 / 2:04`). |
| **Câmera** | Começa na **frontal** (você se vê, igual ao vídeo do Quest). 🔄 troca para a traseira; se a câmera estiver ocupada por outro app, ele tenta de novo e explica o que fazer. |
| **Estilos** | Botão 🖐️ alterna o traço: **Quest** (vidro neutro), **Neon** e **Osso**. *(O vídeo usa o Quest.)* |
| **Ajustes** | ⚙️ distância, tamanho, campo de visão da câmera, grossura da mão, ligar/desligar esqueleto e giroscópio. Tudo fica salvo no aparelho. |

Tudo roda no próprio celular: nada de vídeo saindo para servidor. O modelo da mão
(~7 MB) é baixado uma vez e fica no cache do navegador.

---

## Como usar (no celular)

1. Abra o link (precisa ser **https://** — o site do GitHub já é).
2. Toque em **▶ Começar** e aceite a câmera (e o giroscópio, no iPhone).
3. Levante a mão para a câmera: a malha entra sozinha.
4. Toque em 🎯 para **ancorar** a tela no lugar.
5. 🤏 polegar + indicador encostados = pegar e arrastar; duas mãos = zoom.
6. 📺 para abrir o repositório e escolher um vídeo do celular (fica guardado para a próxima).
7. 🖐️ em **dois dedos**: o cursor aparece no meio dos indicadores — toque nos botões para dar play, ou segure na barra de tempo e arraste.

### Câmera frontal ou traseira?
- **Traseira** (padrão): como no vídeo do Quest — a tela aparece na sua frente e
  a sua mão entra na frente dela.
- **Frontal** (botão 🔄): a tela aparece *atrás* de você (na direção para onde a
  câmera olha), então o efeito fica diferente; a mão aparece espelhada.

---

## Ajustando para ficar igual ao vídeo

Se a tela parecer grande/pequena demais ou o giroscópio “andar demais”:

- **Campo de visão da câmera** (padrão 55°): é o que mais muda o encaixe. Câmera
  de celular comum fica entre 50° e 65° na vertical. Se a tela “escorrega” muito
  rápido quando você gira, **aumente**; se quase não mexe, **diminua**.
- **Distância** (padrão 1,15 m): distância em que a tela fica do seu rosto.
- **Tamanho**: equivale a escolher quantas polegadas tem a tela virtual.
- **Grossura da mão**: deixa a malha mais justa ou mais folgada.

O giroscópio só mede **rotação** (não tradução): andar para frente não move a
tela, girar move. É o suficiente para parecer presa na parede, igual ao vídeo —
posição absoluta de verdade só com ARKit/ARCore (que o navegador não entrega).

---

## Limites honestos (para não prometer o que não tem)

- **Não é o Quest**: não há mapeamento de ambiente, profundidade nem oclusão por
  objetos reais (uma mesa na frente da tela não a esconde). A oclusão é da mão.
- **Giroscópio no iOS** pede permissão com um toque (por isso o botão 🎯).
- **YouTube/Instagram não rodam dentro da tela virtual**: eles não deixam o
  navegador desenhar o vídeo. Use um `.mp4` direto ou arquivo do celular.
- **Celular fraco** pode cair para 15–20 fps; o modelo já roda em 640 px e só a
  mão (é bem mais leve que o C20 completo).

---

## Testes (rodam sem navegador)

A matemática e o desenho da mão foram testados fora do navegador, copiando as
funções direto do `index.html`:

```bash
node realidade-mista/testes/geometria.mjs   # projeção, giroscópio, textura na tela
node realidade-mista/testes/mao.mjs         # pinça, suavização, silhueta da mão
node realidade-mista/testes/tela-video.mjs  # mouse de dois dedos, barra de tempo, repositório de vídeos
node realidade-mista/testes/dois-dedos.mjs  # sequência real do gesto: cursor, play/pause, arrastar o tempo
```

Os dois terminam com `TUDO OK`.
