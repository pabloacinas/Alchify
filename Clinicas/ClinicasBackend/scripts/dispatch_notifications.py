import json
from alchify_clinics.notifications.service import NotificationService

if __name__ == "__main__":
    print(json.dumps(NotificationService().dispatch_pending(limit=100)))
