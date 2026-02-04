import os

# Override with GRAPHDB_ENDPOINT env var on VM or in secretsettings (e.g. http://host:7200/repositories/test)
GRAPHDBENDPOINT = os.environ.get('GRAPHDB_ENDPOINT', 'http://localhost:7200/repositories/test')