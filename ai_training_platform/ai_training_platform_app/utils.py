import uuid
import hashlib
import pytz
from datetime import timedelta
from django.utils import timezone
from .socket_data import on_message_query

def csrf_to_uuid(csrf_token):
    hashed_token = hashlib.sha256(csrf_token.encode('utf-8')).hexdigest()
    
    csrf_uuid = uuid.UUID(hashed_token[:32])
    
    return str(csrf_uuid)

def time_since(chats):
    dubai_timezone = pytz.timezone('Asia/Dubai')
    
    now_dubai = timezone.localtime(timezone.now(), dubai_timezone)
    recent_messages = []
    yesterday_messages = []
    last_week_messages = []
    for session_chat in chats:
        chat_timestamp = session_chat['created_at']
        if chat_timestamp.tzinfo is None:
            chat_timestamp = dubai_timezone.localize(chat_timestamp)
        chat_time = timezone.localtime(chat_timestamp, dubai_timezone)
        diff = now_dubai - chat_time

        if diff < timedelta(hours=24):
            recent_messages.append(session_chat)
        elif diff < timedelta(hours=48):
            yesterday_messages.append(session_chat)
        else:
            last_week_messages.append(session_chat)
        
    return recent_messages, yesterday_messages, last_week_messages

def process_data(data):
    print("Processing data:", data)  # Debugging step to see what data looks like
    on_message_query(data)