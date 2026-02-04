# Spectral Band Website

Django app for Raman spectral band analysis: import spectra, detect peaks, and query a GraphDB knowledge base for assignments and references.

## Requirements

- **Python 3.10+**
- **GraphDB** (e.g. [GraphDB](https://www.ontotext.com/products/graphdb/) at `http://localhost:7200/repositories/test`) for full functionality. Without it, statistics and analysis results will be empty or fail.

## Quick start (local development)

1. **Create and activate a virtual environment**

   ```bash
   python3 -m venv .venv
   ```

   - **macOS / Linux:** `source .venv/bin/activate`
   - **Windows (cmd):** `.venv\Scripts\activate.bat`
   - **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Optional: custom settings**  
   For production or custom hosts, copy the example and edit:

   ```bash
   cp SpectralBand/SpectralBand/secretsettings.example.py SpectralBand/SpectralBand/secretsettings.py
   ```

   You can skip this for local dev; defaults (e.g. `SECRET_KEY`, `ALLOWED_HOSTS=localhost,127.0.0.1`) are used when `secretsettings.py` is missing.

4. **Run the app**

   From the **repository root** (directory that contains the `SpectralBand/` folder):

   ```bash
   cd SpectralBand
   python manage.py migrate
   python manage.py runserver
   ```

   Open http://127.0.0.1:8000/

## Deploy on a VM (research group)

1. **Clone the repo** on the VM and install dependencies in a venv (as in Quick start).

2. **Configure**

   - Copy `SpectralBand/SpectralBand/secretsettings.example.py` to `SpectralBand/SpectralBand/secretsettings.py`.
   - Set `SECRET_KEY` (e.g. `python -c "import secrets; print(secrets.token_urlsafe(50))"`).
   - Set `ALLOWED_HOSTS` to the VM hostname or IP (comma-separated).
   - Set `DEBUG = False` in production.
   - Optional: set `GRAPHDB_ENDPOINT` in the environment (or in `secretsettings.py`) if GraphDB is on another host (e.g. `http://127.0.0.1:7200/repositories/test` on the same VM).

3. **Static files**

   From the `SpectralBand` directory:

   ```bash
   python manage.py collectstatic --noinput
   ```

   The app uses **WhiteNoise** to serve static files; no Nginx is required for static assets unless you prefer a reverse proxy.

4. **Run with Gunicorn**

   From the **project root**:

   ```bash
   cd SpectralBand
   gunicorn SpectralBand.wsgi:application --bind 0.0.0.0:8000
   ```

   For production, use a process manager (e.g. systemd). An example unit file is in `deploy/spectralband.service`.

5. **GraphDB**

   Ensure GraphDB is running and reachable at the URL set in `GRAPHDB_ENDPOINT` (or the default `http://localhost:7200/repositories/test`). On the same VM, use `http://127.0.0.1:7200/repositories/test` and set that in the environment or in `secretsettings.py` if needed.

6. **Health check**

   A readiness endpoint is available at `/health/`. It returns 200 with `{"status": "ok", "database": "ok"}` when the app and database are reachable, or 503 if the database is unavailable. Useful for load balancers or monitoring.

## Google OAuth

To enable "Login with Google", create credentials at [Google Cloud Console](https://console.cloud.google.com/apis/credentials) and set `SOCIAL_AUTH_GOOGLE_OAUTH2_KEY` and `SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET` in `secretsettings.py` (or via environment variables; see `secretsettings.example.py`).
