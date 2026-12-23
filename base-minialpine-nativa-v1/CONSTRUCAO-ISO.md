# Continuação — entradas para a ISO nativa x86

## Meta de tamanho, não promessa

A meta inicial é **230.000.000 bytes (230 MB decimais, aproximadamente 219,3 MiB)** para a ISO básica. Não existe ainda uma ISO nova medida. Um instalador/ISO compactado não equivale ao espaço instalado nem à RAM necessária. Firmware e dependências podem ultrapassar a meta; não remover suporte essencial só para anunciar um número menor.

Para a construção, a guarda reserva pelo menos **6 GiB de espaço de trabalho**. Isso é margem para pacotes, módulos, temporários e saída, não previsão do tamanho final. Após a limpeza havia aproximadamente 556 MiB livres na bancada.

## O que foi acrescentado

- `imagem.py`: gera um arquivo de configurações `.apkovl.tar.gz`, um perfil de construção e um adaptador de overlay para o **mkimage oficial do Alpine**.
- O perfil chama `profile_standard`, mas substitui a lista de programas para não herdar navegador, servidor SSH ou outros serviços desnecessários à primeira candidata.
- Alvo inicial **Alpine x86 / kernel lts / BIOS legado**, sem anunciar UEFI, Secure Boot ou homologação de hardware.
- Assinatura do modloop permanece habilitada; nenhuma opção `--allow-untrusted` é usada. O ambiente de construção precisa de sua própria chave local de empacotamento, que não deve ser publicada.
- Overlay inicia descoberta de dispositivos, cria o usuário local não-root antes do desktop, prepara as pastas locais e abre o Terminal com aviso de **sessão live em RAM**.
- Na live RAM-only não habilita Samba, FTPS, MCP, tokens ou controle remoto. A configuração de rede da preparação instalada é separada; veja `REDE-E-VALIDACAO.md`.
- Medidor de ISO registra bytes, MB, MiB, SHA-256 e comparação com a meta. Reconhecer um descritor ISO9660 **não prova boot**.

## Fontes oficiais consultadas

Repositório `alpinelinux/aports`, referência `3.23-stable`, commit fixado em `FERRAMENTAS-OFICIAIS.json`. Os quatro scripts consultados são `mkimage.sh`, `mkimage-yaml.sh`, `mkimg.base.sh` e `mkimg.standard.sh`.

As URLs e hashes estão no manifesto. Cópias oficiais verificadas estão em `ferramentas-oficiais/`, incluídas nesta preparação; não foram modificadas. Há também o cache original em `.cache/minialpine-mkimage-oficial/`. O construtor verifica os hashes antes de usá-las e copia para um diretório novo, sem alterar o repositório original.

A série v3.23 é uma **referência técnica desta receita**, não uma declaração de que seja a versão mais recente ou adequada para distribuição em produção. Antes da primeira entrega final, verificar manutenção dos repositórios main/community, pacotes x86 e suporte à CPU alvo. Atualizar série e referências conjuntamente, sem misturar pacotes de séries diferentes.

## Fluxo implementado

```sh
# Gerar em diretório novo; não instala nem constrói o sistema.
python3 base-minialpine-nativa-v1/imagem.py preparar CAMINHO-NOVO

# Somente num ambiente construtor Alpine previamente preparado:
# precisa das ferramentas oficiais, utilitários, chave de empacotamento e espaço.
python3 base-minialpine-nativa-v1/imagem.py construir \
  CAMINHO-DA-PREPARACAO CAMINHO-DOS-SCRIPTS-OFICIAIS CAMINHO-NOVO-DE-SAIDA

# Medir uma ISO realmente produzida:
python3 base-minialpine-nativa-v1/imagem.py medir CAMINHO-DA-IMAGEM.iso
```

Dependências do construtor incluem abuild/apk-tools, alpine-conf/update-kernel, fakeroot, syslinux, xorriso, squashfs-tools e o ambiente Python que executa o wrapper. O wrapper não instala ferramentas automaticamente nem formata discos.

A receita prepara a distribuição a partir de pacotes oficiais e ferramentas existentes, não reescreve o Linux. Os repositórios de pacotes Alpine não estão entre os destinos de internet permitidos nesta bancada; não foi contornada essa restrição.

## Verificações executadas

- 18 testes anteriores de geração, sintaxe e guardas: passaram novamente.
- 14 novos testes de empacotamento, reprodução do overlay, caminhos, runlevels, scripts, recusa de sobrescrita e medição: passaram.
- Perfil próprio carregado junto às funções oficiais: confirmou x86, kernel lts, assinatura de módulos habilitada e UEFI desativado.
- Quatro scripts oficiais: hashes conferidos contra o manifesto.
- Tentativa de iniciar a construção pelo wrapper: **recusada pela guarda de ambiente**, porque o host não é um construtor Alpine preparado. Nenhuma ISO foi produzida e não houve instalação de ferramentas no host.

Esses resultados não homologam a resolução de pacotes nem a sessão gráfica. Os arquivos de preparação não contêm kernel, drivers ou aplicativos e não devem ser renomeados para `.iso`.

## Salvamento ainda precisa ser concluído

A candidata live serve para testar boot e entrada; funciona em RAM e avisa isso. Não é a base persistente final solicitada. O instalador de configuração anterior destina-se a um Alpine já instalado em disco persistente; ele não instala o próprio Alpine a partir desta ISO.

Para aprovar a base final será necessário validar o caminho de instalação/armazenamento persistente e reiniciar comprovando arquivos **e programas**. Na live RAM-only as pastas LAN/FTP continuam locais. A preparação instalada agora inclui HTTPS/FTPS autenticados e testes reais por sockets no host; consulte `REDE-E-VALIDACAO.md`. A integração no boot Alpine e a persistência após reboot continuam pendentes.


## Correção adicional da integração com mkimage

O wrapper agora coloca `genapkovl-minialpine.sh` no diretório de trabalho e passa seu **nome relativo** ao perfil. O mkimage oficial lê esse caminho para calcular o checksum e só depois procura/executa o gerador. Passar o caminho absoluto como antes era incompatível com essa busca.

O novo teste executa `section_apkovl`/`build_apkovl` das cópias oficiais verificadas e compara o overlay resultante byte a byte. Só essa seção é ensaiada: não se afirma ter construído kernel, pacotes ou ISO. Também há recusa antecipada se faltar a chave pública do empacotador.

A preparação mais recente é `preparacao-iso-v1-rede/`. As pastas anteriores continuam preservadas. O relatório atual é `CONTINUACAO-V1.json`; os relatórios de 32 testes são históricos, anteriores a esta continuação.
