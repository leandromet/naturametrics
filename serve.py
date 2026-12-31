"""Start the app from the site already built in the image (the Dockerfile's CMD).

`reflex run --env prod` compiles the pages and runs the whole Vite build again at
every start, even when the image already holds the result: about a minute per new
Cloud Run instance, billed at the boosted CPU. This does the last step of that
command only: it serves the backend and the built pages on one port.

The pages are fixed when the image is built, so a setting that ends up inside them
must be an ENV line in the Dockerfile. Changing it only on Cloud Run has no effect
on the pages.

Written against Reflex 0.11.0 (`reflex.reflex._run_prod`); check it when upgrading.
"""

import os
import sys


def main() -> None:
    from reflex import constants
    from reflex.config import environment, get_config
    from reflex.istate.manager import reset_disk_state_manager
    from reflex.utils import exec as reflex_exec
    from reflex.utils import prerequisites

    index = prerequisites.get_web_dir() / constants.Dirs.STATIC / "index.html"
    if not index.exists():
        sys.exit(f"{index} is missing: run `reflex export --frontend-only --no-zip` first.")

    port = int(os.environ.get("PORT", "8080"))
    config = get_config()
    config._set_persistent(frontend_port=port, backend_port=port, backend_host="0.0.0.0")
    environment.REFLEX_ENV_MODE.set(constants.Env.PROD)
    environment.REFLEX_SKIP_COMPILE.set(True)
    reset_disk_state_manager()
    print(f"Serving the built site on port {port}", flush=True)
    reflex_exec.run_backend_prod(
        "0.0.0.0", port, config.loglevel.subprocess_level(), mount_frontend_compiled_app=True
    )


if __name__ == "__main__":
    main()
