from __future__ import annotations

import json
from app.services.messaging import MessagingService


class GooglePubSubService(MessagingService):
    def __init__(self, publisher_client: object | None, topic_path: str | None) -> None:
        self.publisher_client = publisher_client
        self.topic_path = topic_path

    async def publish_json(self, payload: dict) -> None:
        if not self.publisher_client or not self.topic_path:
            return
        data = json.dumps(payload).encode("utf-8")
        self.publisher_client.publish(self.topic_path, data)
