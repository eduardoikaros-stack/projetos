# MiniXP Nativo — preparação da base V1

**Estado: código inicial de preparação. Ainda não é uma ISO e não é um sistema homologado.**

Base escolhida: Alpine Linux **x86 (32 bits)** para a linha de computadores antigos. Desktop **IceWM/Xorg**, Terminal **XTerm + /bin/ash**. Python fica disponível para ferramentas futuras; não é necessário reescrever o desktop em Python. Nada da implementação anterior foi copiado.

## O que esta etapa implementa

- Gerador de arquivos de configuração novos, sem instalar nada no computador onde se executa o gerador.
- Sessão gráfica nativa, sem Chromium, quiosque HTML ou servidor HTTP de desktop.
- Entrada automática local como usuário não-root `minixp`.
- Menu e atalho **Terminal**, executando o Shell real do Alpine.
- Configuração de teclado brasileiro, modelo ABNT2, e entrada do mouse via libinput/eudev.
- Pastas reais `/var/lib/minixp/LAN` e `/var/lib/minixp/FTP`, preparadas no boot pelo OpenRC, sem apagar seu conteúdo. Atalhos no perfil do usuário.
- Instalador com confirmação explícita e verificações: Alpine x86, raiz/armazenamento reconhecido como gravável em disco, espaço mínimo, nenhum usuário minixp anterior nem configurações de mesmo nome.

**LAN e FTP são SOMENTE PASTAS LOCAIS nesta etapa.** Ainda não existem Samba/servidor FTP, portas abertas, acesso remoto, MCP ou tokens. O menu informa essa limitação. Não se afirma que estejam online.

## Gerar e testar sem privilégios

A partir da raiz do projeto:

```sh
python3 base-minixp-nativa-v1/preparar.py
python3 base-minixp-nativa-v1/testar.py
python3 base-minixp-nativa-v1/preparar.py --gerar base-minixp-nativa-v1/saida-v1
```

O destino precisa ser novo. A geração não formata, não instala pacotes, não altera o sistema hospedeiro e não acessa rede. `saida-v1` contém rootfs (configurações, não um sistema completo), plano, este texto e o instalador. Não é uma imagem bootável.

## Aplicar, futuramente, apenas no Alpine alvo

Pré-requisito: instalação NOVA de Alpine x86 em disco persistente, com boot, rede para repositórios oficiais e espaço disponível. O instalador **não cria essa instalação, não particiona e não configura BIOS/UEFI**. O uso de repositórios e suporte à CPU da versão escolhida ainda precisa ser validado. Não é um conversor da V6 x86_64.

Dentro dessa máquina de ensaio, como administrador, entrar na pasta gerada e executar:

```sh
sh instalar-no-alpine.sh --confirmar-instalar
```

Esse comando instala pacotes reais via APK e configura a sessão. Não foi executado no host desta sessão nem em um guest Alpine de 32 bits. Disponibilidade de pacotes, dependências, consumo e integração com LightDM/eudev estão pendentes de ensaio. A instalação não é transacional: uma falha pode deixar preparação parcial; usar apenas máquina de testes descartável nesta etapa.

Entrada automática não é login remoto: quem tiver acesso físico terá acesso ao perfil local. O usuário não recebe sudo/doas nem senha de rede nesta preparação. Não liberar contas de rede antes de implementar autenticação adequada. Os arquivos compartilháveis devem ficar no volume persistente.

## Homologação obrigatória — ainda pendente

1. Boot BIOS da própria imagem/instalação x86; não usar evidência antiga x86_64.
2. Chegar ao IceWM sem navegador e verificar sessão com UID não-root.
3. Mouse: mover, clicar com os dois botões, arrastar janela, roda; testar PS/2 e USB nos alvos pertinentes.
4. Teclado: letras, ç, acentos, Enter, setas, Ctrl+C; testar o teclado físico e seu layout.
5. Abrir Terminal por menu e atalho; executar `id`, `uname -m`, `cat /etc/alpine-release`, `pwd`, `free -m` e confirmar resultados reais.
6. Criar arquivos nas pastas LAN/FTP; desligar e iniciar novamente; conferir conteúdo e permissões. Existência das pastas em um boot não prova persistência.
7. Instalar um pequeno programa pelo APK com autorização administrativa e validar sua execução após reinício. Sem adicionar gerenciador privilegiado na web.
8. Medir consumo com 512 MiB; distinguir limitações da VM do hardware Atom N270 real.
9. Em etapa separada, configurar serviços mantidos para LAN/FTP, acesso autorizado, inicialização e recuperação de rede; provar upload/download a partir de outra máquina.
10. Integrar o MCP existente somente após verificar persistência da identidade/token e reconexão após queda/mudança de IP.

## Limites da bancada atual

Na verificação inicial havia aproximadamente 35 MiB livres em disco; não há espaço para construir e validar uma distribuição gráfica nova. A imagem anterior de 64 bits não serve como comprovação da nova base de 32 bits. Os testes deste diretório verificam geração, sintaxe e guardas; não provam drivers, pacotes, rede ou boot.

Nenhuma versão antiga deve ser apagada ou substituída. Não é necessário commit/push, publicação GitHub ou alteração de VPS para gerar esses arquivos localmente.
