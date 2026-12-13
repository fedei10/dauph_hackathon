"""Generate the contract with synthetic settings, without contacting the DB."""

import json
import sys

from tests.conftest import app

if __name__ == "__main__":
    json.dump(app.openapi(), sys.stdout)
