#!/usr/bin/env python3
"""Testes do envio com transporte HTTP simulado; nunca acessam o Drive real."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
from ci import entregar_drive


class Response:
    def __init__(self, status, headers=None, content=b''):
        self.status, self.headers, self.content = status, headers or {}, content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        return self.content


class EntregaDrive(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'arquivo-fixture.iso'
        self.path.write_bytes(b'fixture')
        self.uri = 'https://content.googleapis.com/upload/sessao-fixture-sem-credencial'

    def tearDown(self):
        self.temp.cleanup()

    def test_recusa_destino_nao_google_sem_enviar(self):
        with patch('urllib.request.urlopen') as request:
            for uri in ('http://content.googleapis.com/upload', 'https://example.com/upload',
                        'https://googleapis.com@outro.example/upload'):
                with self.assertRaises(ValueError):
                    entregar_drive.upload(uri, self.path)
            request.assert_not_called()

    def test_drive_v3_bloco_final(self):
        response = Response(200, content=json.dumps({'size': 7}).encode())
        with patch('urllib.request.urlopen', return_value=response) as request:
            result = entregar_drive.upload(self.uri, self.path)
            self.assertTrue(result['envio_finalizado'])
            self.assertEqual(result['bytes_enviados'], 7)
            sent = request.call_args.args[0]
            self.assertEqual(sent.method, 'PUT')
            self.assertEqual(sent.get_header('Content-range'), 'bytes 0-6/7')
            self.assertEqual(sent.data, b'fixture')

    def test_drive_v3_multiplos_blocos(self):
        size = 8 * 1024 * 1024 + 3
        self.path.write_bytes(b'x' * size)
        progress = urllib.error.HTTPError(self.uri, 308, 'Resume Incomplete', {}, io.BytesIO(b''))
        with patch('urllib.request.urlopen', side_effect=[progress, Response(200)]) as request:
            result = entregar_drive.upload(self.uri, self.path)
            self.assertEqual(result['bytes_enviados'], size)
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args.args[0].get_header('Content-range'),
                             f'bytes 8388608-8388610/{size}')

    def test_xgoog_decide_por_estado_final(self):
        with patch('urllib.request.urlopen', return_value=Response(200, {'X-Goog-Upload-Status': 'active'})):
            with self.assertRaisesRegex(RuntimeError, 'Estado inesperado'):
                entregar_drive.upload(self.uri, self.path)
        with patch('urllib.request.urlopen', return_value=Response(200, {
                'X-Goog-Upload-Status': 'final', 'X-Goog-Upload-Size-Received': '7'})):
            self.assertTrue(entregar_drive.upload(self.uri, self.path)['envio_finalizado'])

    def test_recusa_base_nao_homologada_antes_do_envio(self):
        base = Path(self.temp.name) / 'build'
        (base / 'construcao').mkdir(parents=True)
        (base / 'homologacao').mkdir()
        (base / 'construcao/TAMANHO-REAL.json').write_text('{}')
        (base / 'homologacao/HOMOLOGACAO.json').write_text('{"aprovada":false}')
        with patch('sys.argv', ['entregar_drive', '--base', str(base)]), patch('urllib.request.urlopen') as request:
            with self.assertRaises(SystemExit):
                entregar_drive.main()
            request.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
