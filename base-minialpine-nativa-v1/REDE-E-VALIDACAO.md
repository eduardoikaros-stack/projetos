# Continuação V1 — serviços reais e estado de homologação

**Ainda não é uma Base V1 aprovada. Não existe ISO nova construída.**

## O que foi executado nesta continuação

1. Foi obtido o minirootfs **oficial Alpine x86 de 32 bits**, do repositório `alpinelinux/docker-alpine`, fixado no commit registrado em `ALPINE-X86-EXECUCAO.json`. Seu SHA-512 foi comparado com o manifesto oficial do mesmo commit.
2. Também foram conferidas a sintaxe dos scripts no ash x86 e as guardas de armazenamento: aceitaram ext4 gravável e recusaram `/var` em tmpfs. Isso não inicia o serviço no guest. `/bin/sh` e `apk --print-arch` foram executados nesse ambiente isolado por bubblewrap. APK confirmou `x86`. Isso **não iniciou um kernel Alpine**, não é boot e não testa o Atom N270.
3. `apk update` tentou os repositórios oficiais, mas ambos falharam com erro TLS nesta bancada. Os índices, kernel, Xorg, IceWM e demais pacotes necessários à imagem não foram obtidos. Não se desativou validação de certificados ou assinatura de pacotes.
4. Foram implementados e executados serviços de arquivos por **sockets reais no host**, com clientes HTTPS e FTPS. Os resultados estão em `TESTES-SERVICOS.txt`. Não são testes de rede de um guest Alpine.

## LAN/FTP implementados

- **LAN:** HTTPS na porta 8443, leitura autenticada de `/var/lib/minialpine/LAN`. Não é Samba/SMB, não aparece automaticamente como unidade de rede Windows e não permite upload HTTP.
- **FTP:** FTPS explícito na porta 2121, com TLS obrigatório no login e nos dados; permite upload/download em `/var/lib/minialpine/FTP`. Portas passivas 30000–30009. FTP sem TLS e acesso anônimo são recusados.
- Aceitam somente conexões IPv4 de loopback, RFC1918 ou link-local. A máquina pode ficar sem rede no boot: o serviço escuta em todas as interfaces IPv4, sem gravar um IP DHCP fixo. A recuperação após queda real de rede ainda não foi ensaiada.
- Usuário de rede `minialpine`, senha aleatória e certificado próprio gerados na primeira execução. Não há senha fixa, publicada ou incluída no overlay. Os serviços rodam sem root.
- A identidade fica em `/var/lib/minialpine/.servicos`, diretório 0700 e arquivos 0600. Reiniciar o processo não troca senha, chave nem certificado. Uma identidade parcial provoca erro e exige restauração: não ocorre rotação automática.
- O comando local **`minialpine-rede`**, também no menu “Acesso LAN/FTP”, mostra senha e impressão SHA-256 do certificado. Só deve ser consultado no perfil local autorizado. A senha não é escrita no log de inicialização.
- O certificado é autoassinado. Confira a impressão digital por canal confiável e configure a confiança no cliente; o certificado inclui `minialpine-nativo`, `localhost` e `127.0.0.1`, não futuros IPs DHCP. Acesso pelo IP pode exigir configuração de nome/confiança no cliente. Não desative indiscriminadamente a validação de TLS e não exponha estas portas à Internet.
- Os diretórios de LAN e FTP são separados do diretório privado. HTTPS recusa arquivos ocultos, travessia e symlinks. FTPS usa o confinamento de diretório do pyftpdlib, também ensaiado contra escape por symlink.
- Isso **não altera, recria nem integra o MCP existente**. O token do MCP não é usado como senha de compartilhamento.

## Inicialização na instalação persistente

O gerador `preparar.py` agora inclui o serviço OpenRC `minialpine-rede`, dependente das pastas, e os pacotes Alpine `py3-pyftpdlib` e `openssl`. A conta dona das pastas é `minialpine`, sem tornar os diretórios graváveis por todos. O serviço é adicionado ao runlevel `default` pelo instalador. Seu supervisor foi configurado para reiniciar o processo em caso de falha.

O serviço verifica o tipo de armazenamento e se está gravável; **recusa uma live em RAM**, inclusive se o diretório dos documentos estiver em montagem temporária separada. Assim não apresenta uma identidade descartável como persistente.

A live gerada por `imagem.py` continua explicitamente RAM-only, sem habilitar o serviço de rede e com menus que dizem “pasta local”. Ela **ainda não satisfaz o requisito de persistência de arquivos e programas**. Não há instalador/particionador de disco pronto na ISO.

## Evidência dos testes de serviços

Os testes abrem processos e sockets reais, com certificado verificado pelo cliente de teste. Verificam autenticação, bytes de upload/download, bloqueio de escrita HTTP, confinamento, recusa de FTP simples/dados sem TLS, permissões e preservação de identidade/documentos após parar e iniciar os serviços.

**Reiniciar o serviço não é reiniciar o sistema operacional.** Ainda faltam boot gráfico da nova imagem x86, mouse/teclado/Terminal, 512 MiB, instalação de programa e reinício completo mantendo arquivos e programas, LAN/FTPS de outra máquina e integração do MCP.

Para reproduzir no host de testes, sem instalar dependências globalmente:

```sh
python3 -m pip install --target .cache/minialpine-testes-servicos \
  'pyftpdlib==1.5.10' 'pyOpenSSL==25.3.0'
PYTHONPATH="$PWD/.cache/minialpine-testes-servicos" \
  python3 base-minialpine-nativa-v1/testar_servicos.py
```

Os testes usam uma pasta temporária e encerram os processos. Não deixam um compartilhamento ativo nem incluem credenciais nos relatórios. A versão `1.5.10` do pyftpdlib corresponde ao APKBUILD oficial consultado no commit Alpine registrado em `FERRAMENTAS-OFICIAIS.json`; instalação e compatibilidade dos pacotes no guest continuam pendentes.

## Arquivos novos, sem substituir versões anteriores

- `saida-v1-rede/`: preparação atualizada para instalação **já existente** de Alpine x86 persistente. Não é rootfs completo nem ISO.
- `preparacao-iso-v1-rede/`: novas entradas live RAM-only. Ainda precisam de construtor e pacotes.
- `saida-v1/` e `preparacao-iso-v1/`: preparações anteriores preservadas; não contêm estas alterações.

**Drive:** a autorização continua condicionada à base funcionar bem. Não enviar estas preparações com o nome “Base V1 funcionando”. Nenhuma publicação GitHub, commit/push ou alteração na VPS foi feita.
