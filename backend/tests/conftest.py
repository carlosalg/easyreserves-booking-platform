import os

# La suite se ejecuta contra el proveedor local. No se fuerza si el proceso
# ya definió un ambiente real: en ese caso la configuración debe ser válida.
os.environ.setdefault("APP_ENV", "local")
os.environ.setdefault("AUTH_PROVIDER", "local")
os.environ.setdefault("PERSISTENCE_PROVIDER", "sqlite")
os.environ.setdefault("SQLITE_PATH", ":memory:")
