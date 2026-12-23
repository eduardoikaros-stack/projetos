#!/usr/bin/env python3
"""Envia SOMENTE uma ISO homologada por uma sessão temporária do conector Drive.

A URI privada chega em envelope CMS/AES-GCM para um certificado efêmero do job.
Nenhuma credencial Google/GitHub é publicada; não usa token OAuth do Drive.
Executar apenas no runner CI autorizado, após HOMOLOGACAO.json aprovada.
"""
import argparse
import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


def annotation(title, text):
    text = text.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
    print('::notice title=' + title + '::' + text, flush=True)


def check_report(repository, payload, check_id=None):
    endpoint = 'repos/' + repository + '/check-runs' + ('/' + str(check_id) if check_id else '')
    result = subprocess.run(['gh', 'api', '--method', 'PATCH' if check_id else 'POST',
                             endpoint, '--input', '-'], input=json.dumps(payload).encode(),
                            check=True, capture_output=True)
    return json.loads(result.stdout)


def upload(uri, path):
    parsed = urllib.parse.urlsplit(uri)
    host = (parsed.hostname or '').lower()
    if parsed.scheme != 'https' or parsed.username or not (
            host == 'googleapis.com' or host.endswith('.googleapis.com') or
            host.endswith('.googleusercontent.com')):
        raise ValueError('Sessão não pertence ao endpoint HTTPS Google autorizado.')
    total = path.stat().st_size
    offset = 0
    final = False
    with path.open('rb') as file:
        while chunk := file.read(256 * 1024):
            last = offset + len(chunk) == total
            headers = {'Content-Type': 'application/x-iso9660-image',
                       'Content-Length': str(len(chunk)),
                       'Content-Range': f'bytes {offset}-{offset + len(chunk) - 1}/{total}',
                       'X-Goog-Upload-Offset': str(offset),
                       'X-Goog-Upload-Command': 'upload, finalize' if last else 'upload',
                       'X-Goog-Upload-Total-Size': str(total)}
            request = urllib.request.Request(uri, data=chunk, headers=headers, method='PUT')
            try:
                response = urllib.request.urlopen(request, timeout=120)
            except urllib.error.HTTPError as error:
                if error.code != 308:
                    raise RuntimeError('Servidor de upload recusou o bloco; HTTP ' + str(error.code)) from None
                response = error
            with response:
                status = response.status
                state = response.headers.get('X-Goog-Upload-Status', '').lower()
                body = response.read()
                # Quando presente, o protocolo X-Goog decide pelo estado, não pelo HTTP.
                if state:
                    if state not in ('active', 'final') or (state == 'final') != last:
                        raise RuntimeError('Estado inesperado da sessão de upload.')
                    final = state == 'final'
                else:
                    # Compatibilidade com a API Drive v3 (308/Content-Range).
                    if (last and status not in (200, 201)) or (not last and status != 308):
                        raise RuntimeError('Confirmação Drive v3 inesperada.')
                    final = last
                ack = response.headers.get('X-Goog-Upload-Size-Received')
                if ack is not None and int(ack) != offset + len(chunk):
                    raise RuntimeError('Offset confirmado diverge dos bytes enviados.')
                if last and body:
                    try:
                        metadata = json.loads(body)
                    except (ValueError, UnicodeError):
                        metadata = {}
                    if 'size' in metadata and int(metadata['size']) != total:
                        raise RuntimeError('Tamanho confirmado pelo Drive diverge da ISO.')
            offset += len(chunk)
    if offset != total or not final:
        raise RuntimeError('Sessão não confirmou a finalização do arquivo completo.')
    return {'envio_finalizado': True, 'bytes_enviados': offset,
            'observacao': 'Conferir também size e checksum pelo conector Drive após o envio.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--espera-segundos', type=int, default=900)
    args = parser.parse_args()
    measure = json.loads((args.base / 'construcao/TAMANHO-REAL.json').read_text())
    validation = json.loads((args.base / 'homologacao/HOMOLOGACAO.json').read_text())
    if validation.get('aprovada') is not True:
        parser.exit(1, 'Recusado: sistema não homologado. Nenhum envio iniciado.\n')
    iso = args.base / 'construcao/imagens' / measure['arquivo']
    with iso.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    if digest != measure['sha256'] or iso.stat().st_size != measure['bytes']:
        parser.exit(1, 'ISO diverge da imagem medida/homologada.\n')
    run = os.environ['GITHUB_RUN_ID']
    if not re.fullmatch(r'\d+', run):
        parser.exit(1, 'Identificador de execução inválido.\n')
    repository = os.environ['GITHUB_REPOSITORY']
    branch = os.environ['GITHUB_REF_NAME']
    relative = 'base-minialpine-nativa-v1/ci/entregas/drive-' + run + '.cms'
    endpoint = ('https://api.github.com/repos/' + repository + '/contents/' + relative +
                '?ref=' + urllib.parse.quote(branch, safe=''))
    with tempfile.TemporaryDirectory(prefix='minialpine-canal-privado-') as temporary:
        temp = Path(temporary)
        key, certificate = temp / 'chave.pem', temp / 'certificado.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:3072', '-nodes', '-days', '1',
                        '-subj', '/CN=MiniAlpine-entrega-' + run, '-keyout', str(key), '-out', str(certificate)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        key.chmod(0o600)
        channel = check_report(repository, {
            'name': 'Entrega Drive segura ' + run,
            'head_sha': os.environ['GITHUB_SHA'], 'status': 'in_progress',
            'details_url': 'https://github.com/' + repository + '/actions/runs/' + run,
            'output': {'title': 'ISO homologada aguardando sessão temporária do conector Drive',
                       'summary': certificate.read_text() + '\n' + json.dumps({
                           'bytes': measure['bytes'], 'sha256': digest, 'envelope': relative})}})
        try:
            annotation('Canal privado de entrega ' + run, certificate.read_text())
            annotation('ISO aprovada aguardando sessão Drive',
                       json.dumps({'run_id': run, 'bytes': measure['bytes'], 'sha256': digest,
                                   'arquivo_de_envelope': relative}))
            deadline = time.monotonic() + args.espera_segundos
            envelope = temp / 'sessao.cms'
            while True:
                request = urllib.request.Request(endpoint, headers={
                    'Accept': 'application/vnd.github+json',
                    'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                    'X-GitHub-Api-Version': '2022-11-28'})
                try:
                    with urllib.request.urlopen(request, timeout=30) as response:
                        data = json.load(response)
                    if data.get('encoding') != 'base64' or data.get('size', 0) > 65536:
                        raise RuntimeError('Envelope inválido.')
                    envelope.write_bytes(base64.b64decode(data['content']))
                    break
                except urllib.error.HTTPError as error:
                    if error.code != 404:
                        raise RuntimeError('Não foi possível consultar o envelope de entrega.') from None
                if time.monotonic() >= deadline:
                    raise TimeoutError('Sessão Drive não recebida no prazo. ISO segue como artefato, sem alegar envio.')
                time.sleep(10)
            plain = subprocess.run(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER',
                                    '-in', str(envelope), '-recip', str(certificate), '-inkey', str(key)],
                                   capture_output=True)
            if plain.returncode:
                raise RuntimeError('Envelope CMS inválido; nenhuma URI foi exibida ou usada.')
            # A URI nunca é escrita em arquivo, log, comando de shell ou relatório.
            try:
                uri = plain.stdout.decode().strip()
                receipt = upload(uri, iso)
            except Exception:
                raise RuntimeError('Envio não confirmado; detalhes privados da sessão foram suprimidos.') from None
            receipt['iso_sha256'] = digest
            (args.base / 'RECIBO-ENVIO-DRIVE.json').write_text(json.dumps(receipt, indent=2) + '\n')
            check_report(repository, {'status': 'completed', 'conclusion': 'success',
                                      'output': {'title': 'Upload finalizado; conferir metadados pelo conector Drive',
                                                 'summary': json.dumps(receipt)}}, channel['id'])
            annotation('Envio Drive finalizado', json.dumps(receipt))
        except Exception:
            with contextlib.suppress(Exception):
                check_report(repository, {'status': 'completed', 'conclusion': 'failure',
                                          'output': {'title': 'Upload não confirmado',
                                                     'summary': 'Verificar o job. Nenhuma URI ou credencial foi publicada.'}}, channel['id'])
            raise



if __name__ == '__main__':
    main()
