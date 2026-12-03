"""One-shot masked password comparison; persist sanitized results only."""
import json
import argparse
import tkinter as tk
from datetime import datetime, timezone
from dotenv import dotenv_values
from scripts.db_connectivity import ROOT, SECRET_FILE, ignored_untracked, parse_uri, probe

REPORT = ROOT / 'storage' / 'db-password-diagnostic.json'


def compare(options, password, *, after_reset=False):
    # Never construct a URI from the raw password or write it to any file.
    return {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'raw_matches_saved_password': password == options['password'],
        'raw_password': probe(dict(options, password=password), 'raw_password_parameters'),
        'saved_uri': ({'status': 'SKIPPED', 'category': 'old_password_after_reset'}
                      if after_reset else probe(options, 'saved_uri_parameters')),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--after-reset', action='store_true')
    args = parser.parse_args()
    window = tk.Tk()
    window.title('Scorpions AI — raw password diagnostic')
    window.geometry('650x270')
    status = tk.StringVar(value='Enter the RAW current database password, without URI encoding.\nIt will be used in memory only. No password will be saved.\nTwo TLS read-only connection tests will run when you click Test.')
    if args.after_reset:
        status.set('Enter the NEW database password, without URI encoding.\nIt will be used in memory only. No password will be saved.\nOne TLS read-only test will run; the old password will not be retried.')
    tk.Label(window, textvariable=status, wraplength=610, pady=16).pack()
    entry = tk.Entry(window, show='*', width=70)
    entry.pack(padx=20, pady=10)
    entry.focus_set()

    def run():
        password = entry.get()  # Do not strip: whitespace may be intentional.
        entry.delete(0, tk.END)
        if not password:
            status.set('Enter a password first. Nothing has been tested.')
            return
        button.config(state='disabled')
        status.set('Running read-only TLS tests. Please wait…')
        window.update_idletasks()
        options = {}
        try:
            if not ignored_untracked(SECRET_FILE):
                raise ValueError()
            options = parse_uri(dotenv_values(SECRET_FILE, interpolate=False)['DATABASE_URL'])
            result = compare(options, password, after_reset=args.after_reset)
        except Exception:
            result = {'status': 'FAIL', 'category': 'local_configuration_or_diagnostic_error'}
        finally:
            password = None
            options.clear()
        try:
            REPORT.parent.mkdir(exist_ok=True)
            REPORT.write_text(json.dumps(result, indent=2), encoding='utf-8')
            status.set('Tests complete. Only sanitized results were saved.\nReturn to Codex and say: test finished.\nYou may close this window.')
        except Exception:
            status.set('Could not save sanitized results. Return to Codex. No password was saved.')

    button = tk.Button(window, text='Test securely', command=run)
    button.pack(pady=12)
    window.mainloop()


if __name__ == '__main__':
    main()
