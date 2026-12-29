# NEXUS AI Studio — Clean Restore Procedure

This procedure restores the full NEXUS AI Studio codebase and verified remote asset bundles from scratch into a clean directory and validates SHA-256 integrity.

## 1. Restore Source Code from Private GitHub

```powershell
git clone https://github.com/NaveenRoman/NEXUS-AI-STUDIO.git NEXUS-AI-STUDIO-RESTORED
Set-Location NEXUS-AI-STUDIO-RESTORED
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

## 2. Re-attach Local Credentials (Never Stored Remotely)

Copy your preserved local secrets into the restored checkout:
- `.env`
- `storage/oauth_tokens/`
- `C:\Users\<USER>\.kaggle\kaggle.json`

## 3. Restore Asset Bundles from Private Kaggle Datasets (with SHA-256 Verification)

```powershell
.\.venv\Scripts\python.exe -c "
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi
from workflows.restore_from_remote import restore_kaggle_bundle

api = KaggleApi(); api.authenticate()
dest = Path('storage_restored')
for ds, tar_name in [
    ('naveen321nrom/nexus-backup-wildheart-v1', 'wildheart_backup.tar'),
    ('naveen321nrom/nexus-backup-human-cinema-v1', 'human_cinema_backup.tar'),
    ('naveen321nrom/nexus-backup-multichannel-db-v1', 'multichannel_db_backup.tar'),
]:
    res = restore_kaggle_bundle(api, ds, tar_name, dest)
    print(ds, 'OK:', res['ok'], 'verified:', res['verified_files'], '/', res['expected_files'])
    assert res['ok'], res
"
```

## 4. Verify Restored Environment

```powershell
.\.venv\Scripts\python.exe NEXUS_ANIMAL_CHANNEL\regression_tests.py
.\.venv\Scripts\python.exe -m unittest tests.test_animal_automation_pipeline tests.test_remote_backup_and_restore -v
```
