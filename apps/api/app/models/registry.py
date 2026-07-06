"""Import all ORM models so they register on `Base.metadata`.

Imported by Alembic's env and by tests/create_all. Never imported by a model
module (that would recreate the circular dependency this file exists to avoid).
"""
from app.models.user import User, UserHotelAccess  # noqa: F401
from app.models.password_reset import PasswordResetCode  # noqa: F401
from app.modules.platform.models import (  # noqa: F401
    Owner,
    OwnerContact,
    OwnerDocument,
    TenantAccount,
)
from app.modules.hotels.models import (  # noqa: F401
    Hotel,
    HotelImage,
    HotelLocation,
)
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.billing.models import Invoice, Payment  # noqa: F401
from app.modules.housekeeping.models import CleaningTask  # noqa: F401
from app.modules.guests.models import (  # noqa: F401
    Guest,
    GuestRegistration,
    GuestStay,
)
from app.modules.police_match.models import PoliceMatchEvent  # noqa: F401
from app.modules.police.models import (  # noqa: F401
    PoliceAlert,
    PoliceWatchlistEntry,
)
from app.modules.shifts.models import (  # noqa: F401
    ReceptionShift,
    ShiftHandoverNote,
    ShiftTransaction,
)
from app.modules.minibar.models import (  # noqa: F401
    MinibarCheckLog,
    MinibarConsumption,
    MinibarItem,
    MinibarMissingReport,
    MinibarStock,
    RoomMinibarItem,
)
from app.modules.rooms.models import (  # noqa: F401
    Room,
    RoomImage,
    RoomType,
)
from app.modules.subscriptions.models import (  # noqa: F401
    QPayInvoice,
    Subscription,
    SubscriptionInvoice,
    SubscriptionPayment,
    SubscriptionPlan,
)

__all__ = [
    "User",
    "UserHotelAccess",
    "Owner",
    "TenantAccount",
    "OwnerContact",
    "OwnerDocument",
]
