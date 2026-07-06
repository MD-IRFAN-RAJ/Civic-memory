import os

# Force environment variables for local test runs before any application modules are loaded
os.environ["USE_GOOGLE_SERVICES"] = "False"
os.environ["AI_PROVIDER"] = "local"
os.environ["STORAGE_PROVIDER"] = "local"
os.environ["ENABLE_CLOUD_LOGGING"] = "False"
os.environ["ENABLE_CLOUD_MONITORING"] = "False"
