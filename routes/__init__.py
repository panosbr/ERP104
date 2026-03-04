"""Route blueprints for BIROS ERP.

v1.0.4: Refactor monolithic app.py into modules + blueprints.
URLs remain unchanged.
"""

from .auth import bp_auth
from .security import bp_security
from .settings import bp_settings
from .customers import bp_customers
from .system import bp_system


def register_blueprints(app):
    app.register_blueprint(bp_system)
    app.register_blueprint(bp_auth)
    app.register_blueprint(bp_customers)
    app.register_blueprint(bp_settings)
    app.register_blueprint(bp_security)
