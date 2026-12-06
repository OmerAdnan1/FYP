import os

# Tests never make paid model calls, whatever the developer's .env says.
os.environ["USE_FAKES"] = "true"
