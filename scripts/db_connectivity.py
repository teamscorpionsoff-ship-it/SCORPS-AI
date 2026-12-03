"""Masked local setup and read-only database diagnostics. Never print connection data."""
import argparse
import json
from pathlib import Path
import re
import socket
import subprocess

from dotenv import dotenv_values
import psycopg
from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).resolve().parents[1]
SECRET_FILE = ROOT / '.env.db-diagnostic'


def ignored_untracked(path):
    tracked = subprocess.run(['git', 'ls-files', '--', path.name], cwd=ROOT,
                             capture_output=True, check=True).stdout
    ignored = subprocess.run(['git', 'check-ignore', '-q', '--', path.name], cwd=ROOT)
    return not tracked.strip() and ignored.returncode == 0


def parse_uri(uri):
    if not uri.startswith(('postgres://', 'postgresql://')) or any(c in uri for c in '\r\n'):
        raise ValueError('Invalid URI')
    options = conninfo_to_dict(uri)
    host = options.get('host', '')
    # This utility deliberately accepts only Supabase DNS endpoints and does
    # not permit URI options to override the resolved address or TLS policy.
    if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:pooler\.supabase\.com|supabase\.co)', host):
        raise ValueError('Unsupported host')
    if not options.get('password') or not options.get('user'):
        raise ValueError('Missing authentication fields')
    if options.get('port', '5432') != '5432':
        raise ValueError('Expected session port')
    if set(options) - {'host', 'port', 'user', 'password', 'dbname', 'sslmode', 'sslrootcert', 'connect_timeout'}:
        raise ValueError('Unsupported URI options')
    options['sslmode'] = options.get('sslmode') if options.get('sslmode') in {'verify-ca', 'verify-full'} else 'require'
    options['connect_timeout'] = '8'
    return options


def configure():
    import tkinter as tk
    from tkinter import messagebox
    window = tk.Tk()
    window.title('Scorpions AI — secure local database setup')
    window.geometry('620x245')
    tk.Label(window, text='Enter DATABASE_URL below. Input stays masked.\nSaved only to the ignored .env.db-diagnostic file.\nThe existing .env is preserved. No connection test runs yet.', pady=15).pack()
    entry = tk.Entry(window, show='*', width=72)
    entry.pack(padx=20, pady=8)
    entry.focus_set()

    def save():
        value = entry.get().strip()
        try:
            parse_uri(value)
            if not ignored_untracked(SECRET_FILE):
                raise ValueError('Git protection missing')
            # Exclusive creation prevents accidental replacement of a secret.
            with SECRET_FILE.open('x', encoding='utf-8') as stream:
                stream.write("DATABASE_URL='" + value.replace('\\', '\\\\').replace("'", "\\'") + "'\n")
        except FileExistsError:
            messagebox.showerror('Not saved', 'A diagnostic file already exists. It was not overwritten.')
            return
        except Exception:
            messagebox.showerror('Not saved', 'Check the Supabase Session pooler URI, port 5432, and required username/password. No details were logged.')
            return
        entry.delete(0, tk.END)
        messagebox.showinfo('Saved securely', 'Saved locally. No database test has run. Return to Codex and say: configured locally.')
        window.destroy()

    tk.Button(window, text='Save locally and close', command=save, pady=5).pack(pady=10)
    window.mainloop()


def probe(options, label):
    result = {'target': label, 'stage': 'dns'}
    try:
        socket.getaddrinfo(options['host'], 5432, type=socket.SOCK_STREAM)
        result['dns'] = 'PASS'
        result['stage'] = 'connect'
        with psycopg.connect(**options, autocommit=True,
                             options='-c default_transaction_read_only=on -c statement_timeout=5000') as connection:
            result['authentication'] = 'PASS'
            result['tls'] = bool(connection.pgconn.ssl_in_use)
            result['stage'] = 'read_only_query'
            result['query'] = 'PASS' if connection.execute('SELECT 1').fetchone() == (1,) else 'FAIL'
            result['status'] = 'PASS' if result['tls'] and result['query'] == 'PASS' else 'FAIL'
    except socket.gaierror:
        result.update(status='FAIL', category='dns_resolution')
    except psycopg.Error as error:
        state = error.sqlstate or ''
        state = state if re.fullmatch('[A-Z0-9]{5}', state) else 'unavailable'
        message = str(error).lower()
        category = 'driver_error'
        for patterns, name in [
            (('tenant or user not found',), 'pooler_role_mapping'),
            (('no password supplied',), 'missing_password'),
            (('password authentication failed',), 'authentication_rejected'),
            (('circuit breaker',), 'pooler_circuit_breaker'),
            (('certificate', 'ssl', 'tls'), 'tls'),
            (('timeout', 'timed out', 'unreachable', 'refused'), 'network'),
        ]:
            if any(pattern in message for pattern in patterns):
                category = name
                break
        result.update(status='FAIL', category=category, sqlstate=state)
    except Exception:
        result.update(status='FAIL', category='local_diagnostic_error')
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--configure', action='store_true')
    parser.add_argument('--direct', action='store_true')
    args = parser.parse_args()
    if args.configure:
        configure()
        return
    try:
        if not ignored_untracked(SECRET_FILE):
            raise ValueError('Git protection missing')
        uri = dotenv_values(SECRET_FILE, interpolate=False).get('DATABASE_URL', '')
        options = parse_uri(uri)
    except Exception:
        print(json.dumps({'stage': 'configuration', 'status': 'FAIL', 'category': 'missing_or_invalid_local_configuration'}))
        return
    print(json.dumps({'stage': 'parsing', 'status': 'PASS'}))
    print(json.dumps(probe(options, 'configured_endpoint')))
    if args.direct:
        # Shared-pooler usernames encode the project reference after the role.
        match = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\.([a-z0-9]{20})', options['user'])
        if options['host'].endswith('.pooler.supabase.com') and match:
            direct = dict(options, host='db.' + match[2] + '.supabase.co', user=match[1])
            print(json.dumps(probe(direct, 'direct_comparison')))
        else:
            print(json.dumps({'target': 'direct_comparison', 'status': 'SKIPPED', 'category': 'cannot_safely_infer_direct_endpoint'}))


if __name__ == '__main__':
    main()
