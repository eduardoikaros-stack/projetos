# SESSION-MEMORY — Base MiniXP Nativa V1 (Arena)

_Cópia de segurança do contexto. Atualizada manualmente ao longo da sessão.
Fonte de verdade: o workspace em si._

## Instrução ativa
**"Não deixe pela metade termine ele"**. Terminar a base Alpine x86 nativa.
Publicação pública no GitHub somente para base/workflow necessários.
**Sem mudanças em VPS e sem upload para o Drive V1** até funcionar de verdade.
Repo `eduardoikaros-stack/projetos`, branch `arena/af9be5fc-projetos` (`pr_open`).

## Estado do branch
- Branch: `arena/af9be5fc-projetos` (base `b5be33ef`). Status `pr_open`.
- **HEAD local: 26ca1a4** (em push a seguir). Siga com o HEAD atual no workspace.

## Cadeia de fixes recentes (network stage)
- `741d6b3` — adicionou `py3-openssl` ao `PACKAGES` de `preparar.py` (o `from OpenSSL import SSL` em `create_servers()` precisava).
- `889766e` — `prepare()` em `servicos.py` remove `nova-identidade` residual antes de recriar (evitava `FileExistsError: [Errno 17] File exists`).
- `a5faab2` — removeu diagnostico nocivo `pkill -f "servicos.py executar"`.
- `f2c7e45` — diagnostico: para o serviço e roda `executar` em foreground (captura erro).
- `dfec3b0` — diagnostico: imita invocação do supervise-daemon (`env -i`, cwd, python absoluto).
- `26ca1a4` — diagnostico: captura `rc-service minixp-rede start` + log openrc.
- **Em análise (em push):** redirecionar `output_log`/`error_log` do serviço `minixp-rede` de `/var/log/...` (não criados) para `/var/lib/minixp/executar.{out,err}` (compráveis por minixp); homologar.py lê esses logs.

## Descobertas cruciais desta rodada
- **`executar` rodado direto FUNCIONA**: imprime `{"estado": "ESCUTANDO_NAO_PROVA_CONECTIVIDADE_EXTERNA", "https_porta": 8443, "ftps_porta": 2121}`.
- **Localmente (host) `env -i executar` também FUNCIONA** (ESCUTANDO, rc=124 = timeout). Então o embaraço é **específico do guest**, não do `env -i` em si.
- O serviço `minixp-rede` via `supervise-daemon`: `rc-service minixp-rede start` → `[ ok ]` rc=0, **mas o executar filho não serve** (portas 8443/2121 não abrem, `pgrep -af servicos.py` mostra só o supervise-daemon, sem python3).
- **`/var/log/minixp-rede.log` e `/var/log/minixp-rede-erros.log` NÃO EXISTEM** no guest → o erro do executar sob o serviço era invisível. Por isso redirecionamos os logs.
- `rc-service minixp-rede log` falha: `log: not found` (openrc Alpine não tem subcomando `log`).
- O diagnostico `env -i` no guest embara (Terminated rc=143, sem ESCUTANDO) — a causa exata ainda não capturada; os logs redirecionados devem revelar.

## Estrutura relevante
- `projetos/base-minixp-nativa-v1/servicos.py` — `main()` com subcomandos `preparar`/`executar`/`acesso`; `prepare()` (flock em `.servicos/trava`, identidade); `create_servers()` (HTTPS 8443 readonly + FTPS 2121/passive 30000-30009).
  - `executar`: prepare → create_servers → thread HTTPS `serve_forever` → loop `ftp.serve_forever(timeout=0.2, blocking=False)` até `stop` (SIGINT/SIGTERM) → cleanup.
- `projetos/base-minixp-nativa-v1/preparar.py` — ISO builder; `PACKAGES` inclui `py3-pyftpdlib py3-openssl openssl ...`; define `FILES['etc/init.d/minixp-rede']` (openrc-run, `supervisor=supervise-daemon`, `command_user="minixp:minixp"`, `directory=/var/lib/minixp`, `start_pre` checa root ext4 persistente).
- `projetos/base-minixp-nativa-v1/instalar-disco.sh` — disk-installer; enumera `/sys/class/block/sda*`, maior ext4 = root (sda3). Repos dl-cdn v3.23. **Nunca reintroduzir `-B`.**
- `projetos/base-minixp-nativa-v1/ci/homologar.py` — homologação; `network()` garante identidade via `acesso`, para serviço, roda executar foreground, imita supervise, inicia serviço, aguarda portas, lê logs.
- `projetos/.github/workflows/minixp-nativo-v1.yml` — workflow id **464558521**; diagnostico push `HEAD:ci-diag-${GITHUB_RUN_ID}`.

## Como rodar / monitorar
- Testes host: `cd base-minixp-nativa-v1 && PYTHONPATH=. python3 -m unittest discover -s . -p 'testar*.py'` → **61 tests OK**.
- Disparar CI: `gh api -X POST repos/eduardoikaros-stack/projetos/actions/workflows/464558521/dispatches -f ref=arena/af9be5fc-projetos`.
- Monitorar: `gh run view <id> --json status,conclusion`.
- Ler resultado: `git fetch origin ci-diag-<RUN_ID> && git show FETCH_HEAD:HOMOLOGACAO.json` e `git show FETCH_HEAD:CONSOLE-SANITIZADO.txt`.
- Cancelar slot: `gh run cancel <id> --repo eduardoikaros-stack/projetos`.

## Runs recentes
- 51277323825 @ 47f928a — logs /var/log não existem (motivo do redirecionamento).
- 51283211386 @ 056519e — status started, logs ausentes, mimico env -i embara.
- 51286179421 @ 093eba8 — foreground ESCUTANDO rc=0; mimico env -i Terminated rc=143 (embara); start [ ok ]; logs /var/log ausentes.

## Erros / dead ends (não reparar)
- **NÃO** readicione `pkill -f "servicos.py executar"` (mata o próprio shell, rc=143).
- **NÃO** reintroduza `-B` no instalador.
- **NÃO** faça push de diagnostico na mesma branch; use `HEAD:ci-diag-${GITHUB_RUN_ID}`.
- **NÃO** confie em `gh run log`/download (EOF); use branch `ci-diag-<runid>`.
- Fetch bulk guest network: não confiável; não refazer instalações somente-rede antes do setup-disk.
- `rc-service <svc> log`: não existe no openrc Alpine (`log: not found`).

## Acesso Drive / MCP (gated, nunca rodado)
- `projetos/ci/entregar_drive.py`; pasta Drive `1qhQSfWKj1re0A9k1uLeYp1Gmdqj7Ro-S`; token via `PONTE_TOKEN`/`ponte-token.txt`.
- Sessão/upload Drive **nunca iniciado**. Não fazer upload até a base funcionar.

## Próximo passo (imediato)
Validar + testar + push os dois commits em análise (log paths em `preparar.py` + leitura dos logs em `ci/homologar.py`), disparar o workflow, e ler `/var/lib/minixp/executar.out` e `executar.err` no guest para descobrir **por que o executar embara sob o supervise-daemon**.
