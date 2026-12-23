# SESSION-MEMORY — Base MiniAlpine Nativa V1 (Arena)

_Cópia de segurança do contexto. Atualizada manualmente ao longo da sessão.
Fonte de verdade: o workspace em si._

## Instrução ativa
**"Não deixe pela metade termine ele"**. Terminar a base Alpine x86 nativa.
Publicação pública no GitHub somente para base/workflow necessários.
**Sem mudanças em VPS.** Upload Drive da Base V1 somente após funcionar de verdade
(funcionalidade confirmada: homologação `aprovada: True`; usuário autorizou: **"Pronto a ISO para salvar"**).
Repo `eduardoikaros-stack/projetos`, branch `arena/af9be5fc-projetos` (`pr_open`).

## Estado do branch
- Branch: `arena/af9be5fc-projetos` (base `b5be33ef`).
- **PR #15 MERGED ✅** (2026-12-23T12:05:22Z) — "MiniAlpine Nativa V1 (Alpine x86): base homologada".
  Merge commit em `main`: `be766c3`. `base-minialpine-nativa-v1/` já está no `main`.
- Commits locais empurrados após o merge: renome `864af8c` (MiniXP→MiniAlpine),
  resolução de conflito `7e5e946` (aviso do Jair renomeado), diagnósticos de homologação
  (`54f2451`, `2d1f9f3`, `fbb6bfe`). HEAD remoto: `fbb6bfe`.

## RESULTADO — BASE HOMOLOGADA + ISO ENTREGADA AO DRIVE ✅✅
- Run **51349947279** → **`aprovada: True`** (run `success`). Todos os estágios:
  `live`, `instalado`, `rede_antes` (HTTPS+FTPS OK), reinício sem ISO,
  `persistencia_arquivos_e_programa_tree`, `rede_depois` (HTTPS+FTPS OK após reboot).
- **ISO entregue ao Google Drive** (check-run "Entrega Drive segura 51349947279" = `success`):
  - Pasta: **MiniAlpine - ISOs** (`1QgbMR_EXXVfDKH55KyifAOaRL372S106`).
  - Arquivo: `MiniAlpine-x86-nativa-51349947279.iso` (`1pLZsF4VUNGyRRDgac1vGGWR1Qul4fbOU`).
  - **162 529 280 bytes** (~155 MB), sha256 `d816a55b7d5fbc0cd9ff9bf4ab974cab453763f62c54b13cba48efae458ddc18`.
  - `envio_finalizado: true`; recibo no check-run (`RECIBO-ENVIO-DRIVE.json` no artefato do runner).

## Fix da homologação de rede (consolidado)
- `network()` em `ci/homologar.py`: `acesso` (idempotente) → **trunca `executar.out/err`**
  → `rc-service minialpine-rede restart` → espera o estado **ESCUTANDO** no `executar.out`
  (sinalé confiável de bind; o `ss` do guest/busybox é instável) → HTTPS `127.0.0.1:28443`
  + FTPS `127.0.0.1:22121`, com diagnóstico (status/ps/logs) na falha.
- **Pitfall resolvido:** `ss -tlnp` no guest retorna vazio (não confiável); e o `executar.out`
  persiste entre reboots — esperar por ESCUTANDO sem truncar lia uma linha antiga.
- Service template (`preparar.py`): `output_log=/var/lib/minialpine/executar.out`,
  `error_log=/var/lib/minialpine/executar.err`; `instalar-disco.sh` copia esse template.

## Fluxo de entrega Drive (funcional, CI-coordenado)
1. Workflow dispara → homologação aprovada → step **Entregar** cria check-run
   "Entrega Drive segura <run>" com certificado efêmero `CN=MiniAlpine-entrega-<run>`
   e summary com `{bytes, sha256, envelope: base-minialpine-nativa-v1/ci/entregas/drive-<run>.cms}`.
2. Agente (conector google_drive): `initiate_resumable_upload` (file_name, file_size,
   mime `application/x-iso9660-image`, parent_id da pasta) → obtém `session_uri` (`www.googleapis.com`).
3. Envelope CMS: `openssl cms -encrypt -in <uri> -recip <cert-do-check-run> -out <envelope> -outform DER`
   **(NÃO usar `-inform DER` na encrypt — isso destrói o envelope; `-outform DER` é o correto).**
4. Publicar envelope: `gh api -X PUT repos/.../contents/<envelope-path> -f message=... -f content=<base64> -f branch=arena/af9be5fc-projetos`.
5. CI polla o envelope (15 min), CMS-decrypta (`openssl cms -decrypt -binary -inform DER`),
   PUTs chunks 256 KiB com `X-Goog-Upload-*` (host allowlist `googleapis.com`/`.googleusercontent.com`),
   escreve `RECIBO-ENVIO-DRIVE.json`, marca check `success`.

## Estrutura relevante
- `projetos/base-minialpine-nativa-v1/servicos.py` — `main()` com `preparar`/`executar`/`acesso`;
  HTTPS 8443 readonly + FTPS 2121/passive 30000-30009; usuário `minialpine`, dir `/var/lib/minialpine`.
- `projetos/base-minialpine-nativa-v1/preparar.py` — ISO builder; `PACKAGES` inclui
  `py3-pyftpdlib py3-openssl openssl syslinux util-linux` (sem iproute2).
- `projetos/base-minialpine-nativa-v1/ci/homologar.py` — homologação (VM 512 MiB, Atom N270).
- `projetos/base-minialpine-nativa-v1/ci/entregar_drive.py` — entrega Drive (gateada por `aprovada`).
- `projetos/.github/workflows/minialpine-v1.yml` — **workflow id 465430298** (o antigo
  464558521 é o `minixp-nativo-v1.yml`, não use). Trigger `push` na branch + `workflow_dispatch`.
- `projetos/base-minialpine-nativa-v1/ci/entregas/drive-<run>.cms` — envelopes de entrega no repo.

## Como rodar / monitorar
- Testes host: `cd base-minialpine-nativa-v1 && PYTHONPATH=. python3 -m unittest discover -s . -p 'testar*.py'` → **61 tests OK**.
- Disparar CI: `gh api -X POST repos/eduardoikaros-stack/projetos/actions/workflows/465430298/dispatches -f ref=arena/af9be5fc-projetos`
  (o push do branch também dispara).
- Monitorar: `gh run view <id> --json status,conclusion`; step em andamento via `--json jobs`.
- Ler resultado: `git fetch origin ci-diag-<RUN_ID> && git show FETCH_HEAD:HOMOLOGACAO.json`.
- Check-run Drive: `gh api repos/.../commits/<headSha>/check-runs --jq '.check_runs[] | select(.name|test("Entrega Drive"))'`
  (a lista `repos/.../check-runs` dá 404; use o endpoint por commit).

## Erros / dead ends (não reparar)
- **NÃO** readicione `pkill -f "servicos.py executar"` (mata o próprio shell).
- **NÃO** reintroduza `-B` no instalador.
- **NÃO** faça push de diagnostico na mesma branch; use `HEAD:ci-diag-${GITHUB_RUN_ID}`.
- **NÃO** confie em `gh run log`/download (EOF); use branch `ci-diag-<runid>` + check-runs por commit.
- **NÃO** use `-inform DER` no `openssl cms -encrypt` (destrói o envelope); use `-outform DER`.
- `rc-service <svc> log`: não existe no openrc Alpine.
- `gh run workflow run <file>` não funciona; use dispatches por workflow id.

## Próximo passo
- **Base homologada, ISO entregue ao Drive, PR #15 no main. Tarefa principal concluída.**
- Se houver nova ISO/rebuild: repetir o fluxo de entrega Drive (check-run → envelope CMS).
- Não reintroduzir `pkill -f "servicos.py executar"`, `-B` no instalador, ou push de diagnostico na mesma branch.
