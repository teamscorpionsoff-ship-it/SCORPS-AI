import socket
from unittest.mock import Mock

import psycopg
import pytest
from dotenv import dotenv_values

from scripts.db_connectivity import parse_uri, probe


def test_encoding_and_tls(tmp_path):
    uri = 'postgresql://postgres.synthetic:p%40ss%2520@aws-0-region.pooler.supabase.com:5432/postgres?sslmode=disable'
    parsed = parse_uri(uri)
    assert parsed['password'] == 'p@ss%20'
    assert parsed['sslmode'] == 'require'
    file = tmp_path / 'test.env'
    file.write_text("DATABASE_URL='" + uri + "'\n")
    assert dotenv_values(file, interpolate=False)['DATABASE_URL'] == uri


@pytest.mark.parametrize('suffix', ['&hostaddr=127.0.0.1', '&options=unsafe'])
def test_rejects_override_options(suffix):
    with pytest.raises(ValueError):
        parse_uri('postgresql://u:p@aws-0-region.pooler.supabase.com:5432/postgres?sslmode=require' + suffix)


def test_authentication_error_never_returns_secrets(monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', Mock(return_value=[]))
    monkeypatch.setattr(psycopg, 'connect', Mock(side_effect=psycopg.OperationalError(
        'password authentication failed: synthetic-secret private.example')))
    result = probe({'host': 'private.example'}, 'test')
    assert result['category'] == 'authentication_rejected'
    assert result['stage'] == 'connect'
    assert 'synthetic-secret' not in str(result) and 'private.example' not in str(result)


def test_probe_is_read_only_and_checks_tls(monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', Mock(return_value=[]))
    connection = Mock()
    connection.pgconn.ssl_in_use = True
    connection.execute.return_value.fetchone.return_value = (1,)
    context = Mock()
    context.__enter__ = Mock(return_value=connection)
    context.__exit__ = Mock(return_value=False)
    connect = Mock(return_value=context)
    monkeypatch.setattr(psycopg, 'connect', connect)
    assert probe({'host': 'private.example'}, 'test')['status'] == 'PASS'
    assert 'default_transaction_read_only=on' in connect.call_args.kwargs['options']
    connection.execute.assert_called_once_with('SELECT 1')
