from scripts import db_password_dialog as dialog


def test_reset_does_not_retry_old_password(monkeypatch):
    calls = []
    def fake(options, label):
        calls.append(options['password'])
        return {'status': 'PASS', 'tls': True}
    monkeypatch.setattr(dialog, 'probe', fake)
    result = dialog.compare({'password': 'old'}, 'new-synthetic', after_reset=True)
    assert calls == ['new-synthetic']
    assert result['saved_uri']['status'] == 'SKIPPED'
    assert 'new-synthetic' not in str(result)


def test_raw_password_is_separate_and_not_in_report(monkeypatch):
    calls = []
    def fake(options, label):
        calls.append((dict(options), label))
        return {'status': 'PASS', 'tls': True}
    monkeypatch.setattr(dialog, 'probe', fake)
    options = {'host': 'synthetic.example', 'password': 'encoded-old', 'sslmode': 'require'}
    result = dialog.compare(options, 'raw@%[]secret')
    assert calls[0][0]['password'] == 'raw@%[]secret'
    assert calls[1][0]['password'] == 'encoded-old'
    assert options['password'] == 'encoded-old'
    assert result['raw_matches_saved_password'] is False
    assert 'raw@%[]secret' not in str(result)
    assert 'encoded-old' not in str(result)
