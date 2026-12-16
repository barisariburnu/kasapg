"""Start and remove only a uniquely named, synthetic integration environment."""
import os
from pathlib import Path
import secrets
import subprocess

if __name__ == "__main__":
    env = dict(os.environ, TEST_PASSWORD=secrets.token_hex(32))
    cmd = ["docker", "compose", "-p", "kasapg-test-" + secrets.token_hex(6),
           "-f", str(Path(__file__).with_name("compose.yaml"))]
    try:
        result = subprocess.run(cmd + ["up", "--build", "--abort-on-container-exit",
                                       "--exit-code-from", "verify", "--attach", "verify"], env=env)
        raise SystemExit(result.returncode)
    finally:
        subprocess.run(cmd + ["down", "--volumes", "--rmi", "local"], env=env, check=True)
