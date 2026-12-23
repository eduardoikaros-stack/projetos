# MiniAlpine Nativo — base V1 em homologação

**Ainda não aprovada para entrega como “Base V1”.** Existe uma ISO Alpine x86 realmente construída no GitHub Actions. Construção e testes de código não equivalem a homologação completa do sistema.

## Estado comprovado

Na execução [51187925457](https://github.com/eduardoikaros-stack/projetos/actions/runs/51187925457), código `b5d6302`:

- ISO: **158.334.976 bytes / 158,33 MB decimais / 151,0 MiB**, dentro da meta de 230.000.000 bytes.
- SHA-256: `04be0b9f811a643a3a753ccbf1b9b5e83a87869b223fa6696e1a28af73278227`.
- Boot real em QEMU, CPU Atom N270 emulada, **512 MiB**, BIOS legado, Alpine **x86/32 bits**.
- Xorg/IceWM como usuário `minialpine`, não-root; XTerm nativo; layout brasileiro ABNT2; digitação de **ç** por scancode PS/2 até um arquivo pelo Terminal.
- LLVM deixou de ser necessário no sistema live. A instalação de ferramentas de ensaio via APK passou sem aquele erro de espaço em RAM.
- **Falha no teste de arraste por mouse USB/QMP.** Instalação em disco, serviços no guest e persistência após reiniciar ainda não foram aprovados nessa execução.

A execução seguinte testa USB legado e acrescenta diagnóstico do ponteiro, dispositivos e capturas. Seu resultado deve ser consultado antes de extrapolar estas evidências. Nenhum teste aqui comprova um Atom físico, todos os periféricos ou todas as placas de vídeo.

**Não houve envio desta base ao Drive nem mudança de VPS.** As imagens e relatórios de versões antigas são preservados. O MCP original está separado e ainda não foi integrado/homologado neste sistema.

## O que é a base

Alpine Linux x86 (32 bits), IceWM sobre Xorg **2D recompilado**, Terminal com XTerm e `/bin/ash`, APK para programas, OpenRC e Python. Não é desktop HTML, Chromium em quiosque, Wine nem reaproveitamento integral da pilha antiga.

O Xorg é derivado de fonte oficial verificada, sem EGL, GLX, Glamor ou DRI. Isso reduz a dependência de Mesa/LLVM no alvo de 512 MiB. **Não oferece aceleração OpenGL.** O APK recompilado tem assinatura local do construtor; não se apresenta como binário oficial Alpine inalterado. Fontes/checksums e alterações estão registrados em `FERRAMENTAS-OFICIAIS.json`, `ci/preparar_xorg_2d.py` e no artefato `XORG-2D.json`.

A mídia live é **RAM-only**: arquivos e programas nela podem desaparecer ao desligar. A instalação em disco é a modalidade destinada à persistência.

## Usar a candidata — somente em máquina de ensaio

1. Fazer backup e conferir SHA-256 da ISO.
2. Iniciar por BIOS legado. UEFI/Secure Boot não estão homologados.
3. A sessão local entra como `minialpine`, sem privilégios administrativos. Há entrada **Terminal** no menu e na barra.
4. No Terminal: `id`, `uname -m`, `cat /etc/alpine-release`, `free -m` executam comandos reais.
5. Na candidata live, a conta administrativa `root` ainda não tem senha; não há SSH habilitado. Essa mídia é para ensaio local confiável, não ambiente multiusuário protegido. A instalação exige definir senha de root antes de prosseguir.

### Instalação destrutiva, apenas no disco escolhido

**Este procedimento APAGA TODO o disco, incluindo sistemas e documentos.** Não executar no computador de trabalho sem backup. Na live, entrar como administrador com `su -` e identificar o disco inteiro correto. Exemplo para um disco de ensaio `/dev/sda`:

```sh
minialpine-instalar --apagar-e-instalar /dev/sda
```

Exige a confirmação literal `APAGAR /dev/sda`, disco inteiro gravável de pelo menos 4 GiB, BIOS/x86, raiz live em RAM e alvo sem partições montadas ou swap em uso. Usa `setup-disk` oficial, ext4, syslinux e swap de 256 MiB. A confirmação não é autorização para usar esse exemplo no disco real do usuário.

A mensagem de conclusão do instalador não prova boot: desligar, remover a ISO, iniciar pelo disco e testar arquivos **e programas** após outro desligamento. O roteiro automatizado usa apenas um arquivo qcow2 descartável de 8 GiB, nunca discos do host.

### LAN e FTP na instalação persistente

- `/var/lib/minialpine/LAN`: HTTPS autenticado, somente leitura, porta **8443**.
- `/var/lib/minialpine/FTP`: FTPS explícito com autenticação/TLS obrigatórios, porta **2121**, passivas **30000–30009**.
- Atalhos locais no perfil; dados no disco instalado. Não é SMB/Samba nem FTP sem criptografia.
- `minialpine-rede`, executado no perfil local, mostra o acesso. Não publicar sua saída: contém a senha local.
- Serviço sem root, supervisionado por OpenRC. A identidade é criada localmente no armazenamento persistente; não vem com senha fixa na ISO.
- Certificado próprio: confiar explicitamente no certificado e usar nome compatível com seu SAN. Não desabilitar a verificação TLS.
- Na live, LAN/FTP são somente pastas locais; esses serviços não são ativados para criar identidade descartável.

Veja `REDE-E-VALIDACAO.md` para limites. Disponibilidade depende da máquina ligada, rede acessível e firewall/roteamento adequados; não promete acesso à internet nem altera VPS/roteador.

## Construção e testes

O usuário autorizou publicar **somente os arquivos necessários desta base/workflow** nesta branch pública e construir/testar no GitHub Actions. Chaves privadas efêmeras, senhas de ensaio, disco qcow2 e token original do MCP não são artefatos públicos.

- `ci/construir.sh`: ambiente Alpine 32 bits descartável, Xorg 2D recompilado, ferramentas mkimage verificadas e ISO assinada.
- `ci/homologar.py`: VM de 512 MiB, desktop/entrada, instalação destrutiva só no disco virtual, programa/arquivos/HTTPS/FTPS e reinício sem ISO.
- `ci/entregar_drive.py`: recusa envio sem `HOMOLOGACAO.json` aprovada e correspondência de tamanho/SHA-256. Só recebe uma sessão temporária de upload em envelope criptografado; não publica credenciais do Drive.
- **61 testes de host** passaram em 10,949 s nesta continuação. Incluem preparação, guardas, sockets de serviços e mocks de upload; não substituem o guest.

Para testar o código localmente, instalar as dependências de teste em ambiente isolado e executar:

```sh
python3 -m unittest discover -s base-minialpine-nativa-v1 -p 'testar*.py' -v
```

`preparar.py --gerar DIRETORIO_NOVO` e `imagem.py preparar DIRETORIO_NOVO` geram **configurações**, não uma ISO. As pastas `saida-v1*` e `preparacao-iso-v1*` antigas são preservadas e não devem ser confundidas com a imagem construída no CI. Consulte `CONSTRUCAO-ISO.md`.
