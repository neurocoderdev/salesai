"""Model registry.

Import every model here so SQLAlchemy metadata is fully populated (required by
Alembic autogenerate and by dev create_all). The CLI appends new models
between the markers.
"""

from app.models.account import Account

# MODEL-IMPORTS-START
from app.models.product import Product
# MODEL-IMPORTS-END

__all__ = [
    "Account",
    # MODEL-EXPORTS-START
    "Product",
    # MODEL-EXPORTS-END
]
