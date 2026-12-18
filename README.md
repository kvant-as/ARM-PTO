# ARM-PTO

ARM-PTO is a local web application for tracking boiler houses, equipment, and heating networks across enterprises. Each boiler house record lists the installed equipment, boiler flushing dates, performance test results, and heating network segments.

## Features

The interface is in Russian. This guide uses English labels and includes page paths to help you find each section.

| Page | What you can do |
| --- | --- |
| Home (`/`) | Search for tables by name, mark favorites, and reopen recently viewed tables. |
| Facilities (`/facilities/`) | Find an enterprise or boiler house, edit its details, and add boilers, pumps, or meters. |
| Administration (`/admin/`) | Manage reference data, upload documents, and explore table relationships in the database diagram. |

Before you save changes to a boiler house, ARM-PTO shows the old and new values side by side. If linked records prevent deletion, the app lists those records.

## Local setup

ARM-PTO uses Flask, SQLAlchemy, and PostgreSQL. The examples below use Python 3.12. Run the commands in PowerShell from the repository root.

### 1. Install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure PostgreSQL and Flask

Create a PostgreSQL user named `pto_user` with a password. Create an empty database named `pto_local` and set `pto_user` as its owner. The app uses this account to run migrations.

Generate a Flask secret key.

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Create a `.env` file next to [config.py](config.py). Replace the placeholders with the generated key and your PostgreSQL password. Adjust the other settings to match your database.

```dotenv
SECRET_KEY=your_generated_secret_key
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=pto_local
DB_USER=pto_user
DB_PASSWORD=your_database_password
```

The repository's [.gitignore](.gitignore) already excludes `.env`. Keep your credentials out of version control.

### 3. Apply migrations and start the server

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py run
```

Open [http://127.0.0.1:5000/](http://127.0.0.1:5000/) on the same computer. The table catalog, Facilities, and Administration are available only to local requests. The app has no user login.

## Add your first boiler house

1. In **Administration**, add a territory (`/admin/territories/`) and an agency (`/admin/agencies/`).
2. Open **Enterprises** (`/admin/enterprises/`) and click **Add record**. Enter the enterprise code and name, select the territory and agency, and save the record.
3. Open **Facilities** and enable **All enterprises**. By default, the list only shows enterprises that already have a boiler house.
4. Select the enterprise, click **Add**, and fill in the boiler house details. Click **Save**, review the changes, and confirm.

## Import data from SQL Server exports

[import_legacy.py](import_legacy.py) reads headerless CSV files encoded in Windows-1251. The `SOURCES` dictionary specifies the file name and column order for each table. The target tables must be empty before import.

To test an import of territories and agencies from the `.\exports` folder, run the following command.

```powershell
.\.venv\Scripts\python.exe import_legacy.py .\exports --tables territories agencies
```

By default, the script loads the records, compares them with the source files, and rolls back the transaction. To keep the imported data, repeat the command with `--execute`. To compare existing records with the files without importing anything, use `--verify`.

## Run tests

The tests use an in-memory SQLite database. Set `SECRET_KEY` in `.env` or in your environment before running the suite.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```
