import json
from channels.generic.websocket import AsyncWebsocketConsumer

class QueryConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_group_name = 'query_room'
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        user_id = data.get("user_id")
        print('user_id from websocket', user_id,data)
        query_text = data.get("query_text")

        # Process the query and get response (this would require your model logic)
        response = "The trade agreement with Cambodia includes..."  # Example response

        await self.send(text_data=json.dumps({
            "user_id": user_id,
            "query": query_text,
            "response": response
        }))
