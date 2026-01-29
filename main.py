#!/usr/bin/env python3
"""
Enhanced Auto Rename Bot with Admin Priority, Queue Management, and Group Restrictions
FINAL FIXED VERSION - Proper session management and command handling
"""

import os
import re
import sys
import time
import json
import math
import asyncio
import logging
import datetime
import shutil
import subprocess
import heapq
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Deque, Set
from collections import deque
from dotenv import load_dotenv
from PIL import Image
import motor.motor_asyncio
from pyrogram import Client, filters, __version__, idle
from pyrogram.types import (
    Message, InlineKeyboardButton, InlineKeyboardMarkup, 
    CallbackQuery, ChatPermissions
)
from pyrogram.errors import FloodWait, UserNotParticipant, BadRequest

# Load environment variables
load_dotenv()

# ==================== CONFIGURATION ====================
class Config:
    API_ID = int(os.getenv("API_ID", "25775944"))
    API_HASH = os.getenv("API_HASH", "217e861ebca9da0dd4c17b1abf92636c")
    BOT_TOKEN = os.getenv("BOT_TOKEN", "8595129680:AAFQJNrsgUpgz6pf3r2uuIGGPfZ4IMI5HGY")
    ADMIN = [int(admin) for admin in os.getenv("ADMIN", "1869817167").split(",")]
    DB_URL = os.getenv("DB_URL", "mongodb+srv://AMD:Guddu8972771037@cluster0.er3kfsr.mongodb.net/?appName=Cluster0")
    DB_NAME = os.getenv("DB_NAME", "AMD")
    LOG_CHANNEL = int(os.getenv("LOG_CHANNEL", "-1002795055491"))
    START_PIC = os.getenv("START_PIC", "https://graph.org/file/29a3acbbab9de5f45a5fe.jpg")
    WEBHOOK = os.getenv("WEBHOOK", "False").lower() == "true"
    PORT = int(os.getenv("PORT", "8080"))
    BOT_UPTIME = time.time()
    TIMEOUT_SECONDS = 100  # 5 minutes timeout
    RESTRICT_CHAT_PERMISSIONS = False
    ALLOWED_GROUPS = set()
    MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024  # 2GB max file size

class Txt:
    START_TXT = """<b>ʜᴇʏ! {}  

» ɪ ᴀᴍ ᴀᴅᴠᴀɴᴄᴇᴅ ʀᴇɴᴀᴍᴇ ʙᴏᴛ! ᴡʜɪᴄʜ ᴄᴀɴ ᴀᴜᴛᴏʀᴇɴᴀᴍᴇ ʏᴏᴜʀ ғɪʟᴇs ᴡɪᴛʜ ᴄᴜsᴛᴏᴍ ᴄᴀᴘᴛɪᴏɴ ᴀɴᴅ ᴛʜᴜᴍʙɴᴀɪʟ ᴀɴᴅ ᴀʟsᴏ sᴇǫᴜᴇɴᴄᴇ ᴛʜᴇᴍ ᴘᴇʀғᴇᴄᴛʟʏ</b>"""
    
    HELP_TXT = """<b>📚 Available Commands:</b>

<b>⚙️ Setup Commands (Private Chat Only):</b>
• /autorename [format] - Set auto rename format
• /set_caption [caption] - Set custom caption
• /settitle [title] - Set metadata title
• /setauthor [author] - Set metadata author
• /setartist [artist] - Set metadata artist
• /setaudio [audio] - Set audio metadata
• /setsubtitle [subtitle] - Set subtitle metadata
• /setvideo [video] - Set video metadata
• /set_thumbnail - Set thumbnail from replied photo
• /view_thumbnail - View your thumbnail
• /delete_thumbnail - Delete thumbnail
• /delete_metadata - Delete metadata settings
• /mediatype - Set media type preference

<b>📊 View Commands:</b>
• /view_caption - View your caption
• /view_thumb - View your thumbnail
• /showmetadata - Show metadata settings
• /queue_stats - Check processing queue status
• /queue - Check your position in queue

<b>⚡ Control Commands:</b>
• /metadata - Toggle metadata ON/OFF
• /admin_priority_on - Enable admin priority (Admin)
• /admin_priority_off - Disable admin priority (Admin)

<b>👑 Admin Commands:</b>
• /stats - Bot statistics
• /clear_queue - Clear processing queue
• /restart - Restart bot
• /broadcast - Broadcast message
• /add_group [group_id] - Add group to allowed list
• /remove_group [group_id] - Remove group from allowed list
• /list_groups - List all allowed groups

<b>📖 Guide:</b>
1. First use setup commands in private chat with bot
2. Send any file in group to auto rename
3. Check queue status with /queue_stats
4. Customize with metadata commands

<b>📝 Variables for Format:</b>
• {filename} - Original filename
• {season} - Season number
• {episode} - Episode number
• {quality} - Video quality
• {filesize} - File size
• {duration} - Duration

<b>Example:</b>
<code>/autorename {filename} [S{season}E{episode}] - {quality}</code>"""

# ==================== ENHANCED QUEUE SYSTEM ====================
class PriorityQueue:
    def __init__(self):
        self.queue = []
        self.task_counter = 0
        self.current_task = None
        self.current_task_id = None
        self.is_processing = False
        self.paused_tasks = []
        self.admin_priority_mode = False
        self.lock = asyncio.Lock()
        self.completed_tasks = 0
        self.failed_tasks = 0
        self.task_start_time = None
        self.admin_mode_active = False
        self.timeout_seconds = Config.TIMEOUT_SECONDS
        self.task_retry_count = {}
        self.max_retries = 2
        self.user_tasks = {}
    
    def add_to_queue(self, message: Message, user_id: int):
        task_id = f"{user_id}_{int(time.time())}_{self.task_counter}"
        priority = 0 if user_id in Config.ADMIN else 1
        queue_position = len(self.queue) + 1
        
        queue_item = {
            'task_id': task_id,
            'message_id': message.id,
            'chat_id': message.chat.id,
            'user_id': user_id,
            'file_name': '',
            'file_size': 0,
            'media_type': '',
            'added_time': time.time(),
            'status': 'waiting',
            'priority': priority,
            'is_admin': user_id in Config.ADMIN,
            'retry_count': 0,
            'queue_position': queue_position,
            'completed': False,
            'success': False,
        }
        
        if message.document:
            queue_item['file_name'] = message.document.file_name or "file"
            queue_item['file_size'] = message.document.file_size
            queue_item['media_type'] = 'document'
        elif message.video:
            queue_item['file_name'] = message.video.file_name or "video.mp4"
            queue_item['file_size'] = message.video.file_size
            queue_item['media_type'] = 'video'
        elif message.audio:
            queue_item['file_name'] = message.audio.file_name or "audio.mp3"
            queue_item['file_size'] = message.audio.file_size
            queue_item['media_type'] = 'audio'
        
        heapq.heappush(self.queue, (priority, time.time(), self.task_counter, queue_item))
        self.task_counter += 1
        
        if user_id not in self.user_tasks:
            self.user_tasks[user_id] = []
        self.user_tasks[user_id].append(task_id)
        
        return queue_position, task_id, queue_item
    
    def get_next_task(self):
        if self.queue:
            priority, timestamp, counter, task = heapq.heappop(self.queue)
            return task
        return None
    
    def get_queue_length(self):
        return len(self.queue)
    
    def clear_queue(self):
        self.user_tasks.clear()
        self.queue.clear()
    
    def get_queue_info(self):
        info = {
            'total': len(self.queue),
            'current': self.current_task,
            'is_processing': self.is_processing,
            'completed': self.completed_tasks,
            'failed': self.failed_tasks,
            'paused': len(self.paused_tasks),
            'admin_priority': self.admin_priority_mode,
            'admin_mode': self.admin_mode_active,
            'waiting_list': [],
            'admin_waiting': 0,
            'user_waiting': 0,
            'user_stats': {}
        }
        
        sorted_queue = sorted(self.queue, key=lambda x: (x[0], x[1]))
        
        for i, (priority, timestamp, counter, item) in enumerate(sorted_queue):
            info['waiting_list'].append({
                'position': i + 1,
                'task_id': item['task_id'],
                'file_name': item['file_name'][:50] if item['file_name'] else 'Unknown',
                'user_id': item['user_id'],
                'is_admin': item.get('is_admin', False),
                'priority': 'High' if priority == 0 else 'Normal',
                'waiting_time': time.time() - item['added_time']
            })
            
            if item.get('is_admin', False):
                info['admin_waiting'] += 1
            else:
                info['user_waiting'] += 1
        
        for user_id, tasks in self.user_tasks.items():
            info['user_stats'][user_id] = len(tasks)
        
        return info
    
    def check_timeout(self):
        if self.is_processing and self.task_start_time:
            elapsed = time.time() - self.task_start_time
            return elapsed > self.timeout_seconds
        return False
    
    def mark_task_completed(self, task_id, success=True):
        if self.current_task and self.current_task['task_id'] == task_id:
            self.current_task['completed'] = True
            self.current_task['success'] = success
            self.current_task['completed_time'] = time.time()

processing_queue = PriorityQueue()

# ==================== DATABASE ====================
class Database:
    def __init__(self):
        self.client = motor.motor_asyncio.AsyncIOMotorClient(Config.DB_URL)
        self.db = self.client[Config.DB_NAME]
        self.col = self.db.users
        self.groups_col = self.db.groups
    
    async def init_db(self):
        try:
            groups = await self.groups_col.find({}).to_list(length=None)
            Config.ALLOWED_GROUPS = {group['_id'] for group in groups}
            print(f"Loaded {len(Config.ALLOWED_GROUPS)} allowed groups")
        except Exception as e:
            print(f"Error loading groups: {e}")
            Config.ALLOWED_GROUPS = set()
    
    def new_user(self, user_id):
        return {
            "_id": int(user_id),
            "join_date": datetime.now().isoformat(),
            "file_id": None,
            "caption": None,
            "metadata": True,
            "title": "Encoded by @AnimeMultiDub",
            "author": "@AnimeMultiDub",
            "artist": "@AnimeMultiDub",
            "audio": "By @AnimeMultiDub",
            "subtitle": "By @AnimeMultiDub",
            "video": "Encoded By @AnimeMultiDub",
            "format_template": None,
            "media_type": "document",
            "ban_status": {
                "is_banned": False,
                "ban_duration": 0,
                "banned_on": datetime.max.isoformat(),
                "ban_reason": ''
            }
        }
    
    async def add_user(self, user_id):
        if not await self.is_user_exist(user_id):
            user = self.new_user(user_id)
            await self.col.insert_one(user)
    
    async def is_user_exist(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return bool(user)
    
    async def total_users_count(self):
        return await self.col.count_documents({})
    
    async def get_all_users(self):
        return self.col.find({})
    
    async def delete_user(self, user_id):
        await self.col.delete_many({"_id": int(user_id)})
    
    async def set_thumbnail(self, user_id, file_id):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"file_id": file_id}})
    
    async def get_thumbnail(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("file_id", None) if user else None
    
    async def set_caption(self, user_id, caption):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"caption": caption}})
    
    async def get_caption(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("caption", None) if user else None
    
    async def set_format_template(self, user_id, format_template):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"format_template": format_template}})
    
    async def get_format_template(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("format_template", None) if user else None
    
    async def set_media_preference(self, user_id, media_type):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"media_type": media_type}})
    
    async def get_media_preference(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("media_type", "document") if user else "document"
    
    async def get_metadata(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("metadata", True) if user else True
    
    async def set_metadata(self, user_id, metadata):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"metadata": metadata}})
    
    async def get_title(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("title", "Encoded by @AnimeMultiDub") if user else "Encoded by @AnimeMultiDub"
    
    async def set_title(self, user_id, title):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"title": title}})
    
    async def get_author(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("author", "@AnimeMultiDub") if user else "@AnimeMultiDub"
    
    async def set_author(self, user_id, author):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"author": author}})
    
    async def get_artist(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("artist", "@AnimeMultiDub") if user else "@AnimeMultiDub"
    
    async def set_artist(self, user_id, artist):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"artist": artist}})
    
    async def get_audio(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("audio", "By @AnimeMultiDub") if user else "By @AnimeMultiDub"
    
    async def set_audio(self, user_id, audio):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"audio": audio}})
    
    async def get_subtitle(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("subtitle", "By @AnimeMultiDub") if user else "By @AnimeMultiDub"
    
    async def set_subtitle(self, user_id, subtitle):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"subtitle": subtitle}})
    
    async def get_video(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("video", "Encoded By @AnimeMultiDub") if user else "Encoded By @AnimeMultiDub"
    
    async def set_video(self, user_id, video):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"video": video}})
    
    async def add_group(self, group_id):
        group = {
            "_id": int(group_id),
            "added_date": datetime.now().isoformat(),
            "added_by": "admin"
        }
        await self.groups_col.update_one({"_id": int(group_id)}, {"$set": group}, upsert=True)
        Config.ALLOWED_GROUPS.add(int(group_id))
    
    async def remove_group(self, group_id):
        await self.groups_col.delete_one({"_id": int(group_id)})
        Config.ALLOWED_GROUPS.discard(int(group_id))
    
    async def is_group_allowed(self, group_id):
        return int(group_id) in Config.ALLOWED_GROUPS
    
    async def get_all_groups(self):
        groups = await self.groups_col.find({}).to_list(length=None)
        return groups

db = Database()

# ==================== UTILITY FUNCTIONS ====================
def humanbytes(size):
    if not size:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"

def TimeFormatter(milliseconds: int) -> str:
    seconds, milliseconds = divmod(int(milliseconds), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    tmp = ((str(days) + "ᴅ, ") if days else "") + \
          ((str(hours) + "ʜ, ") if hours else "") + \
          ((str(minutes) + "ᴍ, ") if minutes else "") + \
          ((str(seconds) + "ꜱ, ") if seconds else "")
    return tmp[:-2] or "0 s"

async def progress_for_pyrogram(current, total, ud_type, message, start):
    now = time.time()
    diff = now - start
    if round(diff % 10.00) == 0 or current == total:
        percentage = current * 100 / total
        speed = current / diff if diff > 0 else 0
        elapsed_time = round(diff) * 1000
        time_to_completion = round((total - current) / speed) * 1000 if speed > 0 else 0
        estimated_total_time = elapsed_time + time_to_completion

        elapsed_time = TimeFormatter(milliseconds=elapsed_time)
        estimated_total_time = TimeFormatter(milliseconds=estimated_total_time)

        progress = "{0}{1}".format(
            ''.join(["█" for _ in range(math.floor(percentage / 5))]),
            ''.join(["░" for _ in range(20 - math.floor(percentage / 5))])
        )
        
        tmp = f"""\n
<b>» Size</b> : {humanbytes(current)} | {humanbytes(total)}
<b>» Done</b> : {round(percentage, 2)}%
<b>» Speed</b> : {humanbytes(speed)}/s
<b>» ETA</b> : {estimated_total_time if estimated_total_time else "0 s"} """
        
        try:
            if message and hasattr(message, 'edit'):
                await message.edit(text=f"{ud_type}\n\n{progress}{tmp}")
        except:
            pass

async def safe_send_message(chat_id, text, reply_to_message_id=None, retry_count=3):
    for attempt in range(retry_count):
        try:
            return await app.send_message(
                chat_id=chat_id,
                text=text,
                reply_to_message_id=reply_to_message_id
            )
        except FloodWait as e:
            if attempt < retry_count - 1:
                await asyncio.sleep(e.value)
                continue
            else:
                raise
        except Exception as e:
            print(f"Error sending message: {e}")
            if attempt < retry_count - 1:
                await asyncio.sleep(2)
                continue
            else:
                raise

async def cleanup_files(*paths):
    for path in paths:
        try:
            if path and os.path.exists(path):
                if os.path.isfile(path):
                    os.remove(path)
                elif os.path.isdir(path):
                    shutil.rmtree(path)
        except Exception as e:
            print(f"Error removing {path}: {e}")

async def process_thumbnail(thumb_path):
    if not thumb_path or not os.path.exists(thumb_path):
        return None
    
    try:
        with Image.open(thumb_path) as img:
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img.thumbnail((320, 320))
            img.save(thumb_path, "JPEG", quality=85)
        return thumb_path
    except Exception as e:
        print(f"Thumbnail processing error: {e}")
        await cleanup_files(thumb_path)
        return None

async def add_metadata_correct(input_path, output_path, user_id):
    ffmpeg_path = None
    for path in ['ffmpeg', '/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/bin/ffmpeg']:
        if shutil.which(path):
            ffmpeg_path = path
            break
    
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg not found.")
    
    title = await db.get_title(user_id)
    artist = await db.get_artist(user_id)
    author = await db.get_author(user_id)
    video_title = await db.get_video(user_id)
    audio_title = await db.get_audio(user_id)
    subtitle_title = await db.get_subtitle(user_id)
    
    def escape_metadata(text):
        return text.replace('"', '\\"').replace("'", "\\'")
    
    cmd = [
        ffmpeg_path,
        '-i', input_path,
        '-map', '0',
        '-c:v', 'copy',
        '-c:a', 'copy',
        '-c:s', 'copy',
        '-metadata', f'title={escape_metadata(title)}',
        '-metadata', f'artist={escape_metadata(artist)}',
        '-metadata', f'author={escape_metadata(author)}',
        '-metadata:s:v', f'title={escape_metadata(video_title)}',
        '-metadata:s:a', f'title={escape_metadata(audio_title)}',
        '-metadata:s:s', f'title={escape_metadata(subtitle_title)}',
        '-y',
        output_path
    ]
    
    try:
        process = await asyncio.wait_for(
            asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            ),
            timeout=180
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            # Try simpler command
            alt_cmd = [
                ffmpeg_path, '-i', input_path,
                '-map', '0',
                '-c', 'copy',
                '-metadata', f'title={escape_metadata(title)}',
                '-metadata', f'artist={escape_metadata(artist)}',
                '-metadata', f'author={escape_metadata(author)}',
                '-y', output_path
            ]
            
            process2 = await asyncio.wait_for(
                asyncio.create_subprocess_exec(
                    *alt_cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                ),
                timeout=180
            )
            
            await process2.communicate()
            
            if process2.returncode != 0:
                # Skip metadata
                shutil.copy2(input_path, output_path)
                return output_path
    except asyncio.TimeoutError:
        # Skip metadata on timeout
        shutil.copy2(input_path, output_path)
        return output_path
    
    if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
        shutil.copy2(input_path, output_path)
    
    return output_path

# ==================== SIMPLIFIED QUEUE WORKER ====================
async def queue_worker():
    """Simplified queue worker without complex session management"""
    print("👷 Queue Worker: Started")
    
    while True:
        try:
            # Wait if queue is empty
            if processing_queue.get_queue_length() == 0:
                await asyncio.sleep(2)
                continue
            
            # Check if already processing
            if processing_queue.is_processing:
                # Check for timeout
                if processing_queue.check_timeout():
                    print(f"⚠️ Task timeout detected: {processing_queue.current_task_id}")
                    processing_queue.is_processing = False
                    processing_queue.current_task = None
                    processing_queue.current_task_id = None
                    processing_queue.task_start_time = None
                    processing_queue.failed_tasks += 1
                
                await asyncio.sleep(1)
                continue
            
            # Start processing next task
            async with processing_queue.lock:
                processing_queue.is_processing = True
                task = processing_queue.get_next_task()
                
                if not task:
                    processing_queue.is_processing = False
                    await asyncio.sleep(2)
                    continue
                
                # Update task status
                processing_queue.current_task = task
                processing_queue.current_task_id = task['task_id']
                processing_queue.task_start_time = time.time()
                task['status'] = 'processing'
                task['start_time'] = time.time()
                
                print(f"Processing task: {task['task_id']} - Admin: {task.get('is_admin')}")
                
                # Try to get the message
                try:
                    message = await app.get_messages(
                        chat_id=task['chat_id'],
                        message_ids=task['message_id']
                    )
                    
                    if not message:
                        print(f"Message not found: {task['message_id']}")
                        processing_queue.completed_tasks += 1
                        processing_queue.failed_tasks += 1
                        processing_queue.is_processing = False
                        processing_queue.current_task = None
                        processing_queue.current_task_id = None
                        continue
                    
                    # Process the file
                    try:
                        await process_queue_file(message, task['user_id'], task)
                        processing_queue.completed_tasks += 1
                        processing_queue.mark_task_completed(task['task_id'], success=True)
                        print(f"✅ Task completed successfully: {task['task_id']}")
                        
                    except asyncio.TimeoutError:
                        print(f"⏰ Task {task['task_id']} timed out")
                        processing_queue.failed_tasks += 1
                        processing_queue.mark_task_completed(task['task_id'], success=False)
                    except Exception as e:
                        print(f"❌ Error in task processing: {str(e)[:100]}")
                        processing_queue.failed_tasks += 1
                        processing_queue.mark_task_completed(task['task_id'], success=False)
                
                except Exception as e:
                    print(f"❌ Error getting message: {e}")
                    processing_queue.failed_tasks += 1
                    processing_queue.mark_task_completed(task['task_id'], success=False)
                
                finally:
                    # Clear current task
                    processing_queue.is_processing = False
                    processing_queue.current_task = None
                    processing_queue.current_task_id = None
                    processing_queue.task_start_time = None
                    await asyncio.sleep(1)
        
        except Exception as e:
            print(f"⚠️ Queue worker error: {e}")
            await asyncio.sleep(5)

async def process_queue_file(message, user_id, task_info):
    """Process a single file from the queue"""
    # Check if user has set rename format
    format_template = await db.get_format_template(user_id)
    if not format_template:
        try:
            await safe_send_message(
                chat_id=user_id,
                text="❌ Please set a rename format first in private chat!\n"
                     "Use: `/autorename Your Format Here`\n\n"
                     "**Example:** `/autorename {filename} [S{season}E{episode}]`",
            )
        except:
            pass
        return
    
    # Get file info
    if message.document:
        file_id = message.document.file_id
        file_name = message.document.file_name or "file"
        file_size = message.document.file_size
        media_type = "document"
        duration = 0
    elif message.video:
        file_id = message.video.file_id
        file_name = message.video.file_name or "video.mp4"
        file_size = message.video.file_size
        media_type = "video"
        duration = message.video.duration
    elif message.audio:
        file_id = message.audio.file_id
        file_name = message.audio.file_name or "audio.mp3"
        file_size = message.audio.file_size
        media_type = "audio"
        duration = message.audio.duration
    else:
        return
    
    # Check file size
    if file_size and file_size > Config.MAX_FILE_SIZE:
        try:
            await message.reply_text(
                f"❌ **File Too Large**\n\n"
                f"File `{file_name}` is {humanbytes(file_size)} which exceeds "
                f"the maximum limit of {humanbytes(Config.MAX_FILE_SIZE)}."
            )
        except:
            pass
        return
    
    # Extract filename components
    base_name = os.path.splitext(file_name)[0]
    ext = os.path.splitext(file_name)[1] or ('.mp4' if media_type == 'video' else '.mp3')
    
    # Extract season and episode
    season, episode = '01', '01'
    try:
        patterns = [
            (r'S(\d+)(?:E|EP)(\d+)', ('season', 'episode')),
            (r'S(\d+)[\s-]*(?:E|EP)(\d+)', ('season', 'episode')),
            (r'Season\s*(\d+)\s*Episode\s*(\d+)', ('season', 'episode')),
            (r'\[S(\d+)\]\[E(\d+)\]', ('season', 'episode')),
        ]
        
        for pattern, (season_group, episode_group) in patterns:
            match = re.search(pattern, file_name, re.IGNORECASE)
            if match:
                season = match.group(1) if season_group else ''
                episode = match.group(2) if episode_group else ''
                break
    except:
        pass
    
    # Extract quality
    quality = "HD"
    try:
        if '4k' in file_name.lower() or '2160p' in file_name.lower():
            quality = "4K"
        elif '2k' in file_name.lower() or '1440p' in file_name.lower():
            quality = "2K"
        elif '1080p' in file_name.lower():
            quality = "1080p"
        elif '720p' in file_name.lower():
            quality = "720p"
        elif '480p' in file_name.lower():
            quality = "480p"
    except:
        pass
    
    # Replace variables in template
    new_filename = format_template
    replacements = {
        '{filename}': base_name,
        '{season}': season,
        '{episode}': episode,
        '{quality}': quality,
        '{filesize}': humanbytes(file_size),
        '{duration}': str(timedelta(seconds=duration)) if duration else '00:00:00',
    }
    
    for key, value in replacements.items():
        new_filename = new_filename.replace(key, value)
    
    # Clean filename
    new_filename = re.sub(r'[<>:"/\\|?*]', '', new_filename)
    new_filename = new_filename.strip() + ext
    
    # Send processing started message
    try:
        status_msg = await message.reply_text(
            f"🔄 **Processing Started**\n"
            f"**File:** `{file_name}`\n"
            f"**New Name:** `{new_filename[:50]}`"
        )
    except Exception as e:
        print(f"Error sending status message: {e}")
        status_msg = None
    
    download_path = f"downloads/{user_id}_{int(time.time())}{ext}"
    
    try:
        # Download file
        start_time = time.time()
        if status_msg:
            try:
                await status_msg.edit_text(f"📥 **Downloading...**\n`{file_name}`")
            except:
                pass
        
        try:
            file_path = await message.download(
                file_name=download_path,
                progress=progress_for_pyrogram,
                progress_args=("📥 Downloading...", status_msg if status_msg else message, start_time)
            )
        except TypeError:
            # Fallback download
            file_path = await message.download(file_name=download_path)
        
        if not file_path or not os.path.exists(file_path):
            if status_msg:
                try:
                    await status_msg.edit_text("❌ Download failed!")
                except:
                    pass
            return
        
        file_size = os.path.getsize(file_path)
        if status_msg:
            try:
                await status_msg.edit_text(f"✅ **Downloaded!**\n\n**Size:** {humanbytes(file_size)}\n\n⚙️ **Processing...**")
            except:
                pass
        
        # Process metadata if enabled
        output_path = file_path
        metadata_enabled = await db.get_metadata(user_id)
        
        if metadata_enabled:
            try:
                metadata_path = f"temp/{user_id}_metadata{ext}"
                output_path = await add_metadata_correct(file_path, metadata_path, user_id)
                if output_path != file_path:
                    await cleanup_files(file_path)
            except Exception as e:
                print(f"Metadata error: {e}")
                output_path = file_path
        
        # Get thumbnail
        thumb_path = None
        user_thumb = await db.get_thumbnail(user_id)
        
        if user_thumb:
            try:
                thumb_path = f"temp/{user_id}_thumb.jpg"
                await app.download_media(user_thumb, file_name=thumb_path)
                thumb_path = await process_thumbnail(thumb_path)
            except:
                thumb_path = None
        
        if not thumb_path and media_type == "video" and message.video.thumbs:
            try:
                thumb = message.video.thumbs[0]
                thumb_path = f"temp/{user_id}_video_thumb.jpg"
                await app.download_media(thumb.file_id, file_name=thumb_path)
                thumb_path = await process_thumbnail(thumb_path)
            except:
                thumb_path = None
        
        # Get caption
        caption_template = await db.get_caption(user_id) or "{filename}"
        caption = caption_template.replace("{filename}", os.path.splitext(new_filename)[0])\
                                 .replace("{filesize}", humanbytes(file_size))\
                                 .replace("{duration}", str(timedelta(seconds=duration)) if duration else '00:00:00')
        
        # Get media type preference
        media_pref = await db.get_media_preference(user_id)
        
        if status_msg:
            try:
                await status_msg.edit_text("📤 **Uploading renamed file...**")
            except:
                pass
        
        # Upload file
        upload_start = time.time()
        
        try:
            if media_pref == "document" or media_type == "document":
                sent_msg = await app.send_document(
                    chat_id=message.chat.id,
                    document=output_path,
                    caption=caption[:1024] if caption else None,
                    thumb=thumb_path,
                    file_name=new_filename,
                    progress=progress_for_pyrogram,
                    progress_args=("📤 Uploading...", status_msg if status_msg else message, upload_start),
                    reply_to_message_id=message.id
                )
            elif media_pref == "video" and media_type == "video":
                sent_msg = await app.send_video(
                    chat_id=message.chat.id,
                    video=output_path,
                    caption=caption[:1024] if caption else None,
                    thumb=thumb_path,
                    duration=duration,
                    progress=progress_for_pyrogram,
                    progress_args=("📤 Uploading...", status_msg if status_msg else message, upload_start),
                    reply_to_message_id=message.id
                )
            elif media_pref == "audio" and media_type == "audio":
                sent_msg = await app.send_audio(
                    chat_id=message.chat.id,
                    audio=output_path,
                    caption=caption[:1024] if caption else None,
                    thumb=thumb_path,
                    duration=duration,
                    progress=progress_for_pyrogram,
                    progress_args=("📤 Uploading...", status_msg if status_msg else message, upload_start),
                    reply_to_message_id=message.id
                )
            else:
                sent_msg = await app.send_document(
                    chat_id=message.chat.id,
                    document=output_path,
                    caption=caption[:1024] if caption else None,
                    thumb=thumb_path,
                    file_name=new_filename,
                    progress=progress_for_pyrogram,
                    progress_args=("📤 Uploading...", status_msg if status_msg else message, upload_start),
                    reply_to_message_id=message.id
                )
            
            if status_msg:
                try:
                    await status_msg.delete()
                except:
                    pass
            
            # Forward to user
            try:
                await sent_msg.copy(user_id)
            except:
                pass
            
        except Exception as upload_error:
            if status_msg:
                try:
                    await status_msg.edit_text(f"❌ **Upload Error:** {str(upload_error)[:200]}")
                except:
                    pass
            raise
            
    except asyncio.TimeoutError:
        error_text = "⏰ **Processing timeout!**"
        try:
            if status_msg:
                await status_msg.edit_text(error_text)
        except:
            pass
        raise
    except Exception as e:
        error_text = f"❌ **Error:** {str(e)[:200]}"
        try:
            if status_msg:
                await status_msg.edit_text(error_text)
        except:
            pass
        raise
    finally:
        # Cleanup
        await cleanup_files(
            download_path if 'download_path' in locals() else None,
            output_path if 'output_path' in locals() and output_path != download_path else None,
            thumb_path if 'thumb_path' in locals() else None
        )

# ==================== BOT CLIENT ====================
# Create necessary directories
os.makedirs("downloads", exist_ok=True)
os.makedirs("temp", exist_ok=True)

# Initialize bot with FEWER WORKERS and better settings
app = Client(
    "auto_rename_bot",
    api_id=Config.API_ID,
    api_hash=Config.API_HASH,
    bot_token=Config.BOT_TOKEN,
    workers=10,  # FEWER WORKERS
    sleep_threshold=10,  # LOWER SLEEP THRESHOLD
    no_updates=False,  # ENABLE UPDATES
    in_memory=True  # USE IN-MEMORY SESSION
)

# ==================== GROUP FILE HANDLER ====================
@app.on_message(filters.group & (filters.document | filters.video | filters.audio))
async def group_file_handler(client, message):
    try:
        # Check if group is allowed
        if len(Config.ALLOWED_GROUPS) > 0 and message.chat.id not in Config.ALLOWED_GROUPS:
            if message.from_user.id in Config.ADMIN:
                try:
                    await message.reply_text(
                        "❌ This group is not allowed. Use `/add_group {group_id}` to add this group."
                    )
                except:
                    pass
            else:
                try:
                    await message.reply_text("❌ This bot is not enabled for this group.")
                except:
                    pass
            return
        
        # Check file size
        file_size = 0
        if message.document:
            file_size = message.document.file_size or 0
        elif message.video:
            file_size = message.video.file_size or 0
        elif message.audio:
            file_size = message.audio.file_size or 0
        
        if file_size > Config.MAX_FILE_SIZE:
            try:
                await message.reply_text(
                    f"❌ **File Too Large**\n\n"
                    f"File size ({humanbytes(file_size)}) exceeds the maximum limit of {humanbytes(Config.MAX_FILE_SIZE)}."
                )
            except:
                pass
            return
        
        # Add file to queue
        queue_position, task_id, task_item = processing_queue.add_to_queue(message, message.from_user.id)
        
        # Get file info
        if message.document:
            file_name = message.document.file_name or "file"
        elif message.video:
            file_name = message.video.file_name or "video.mp4"
        elif message.audio:
            file_name = message.audio.file_name or "audio.mp3"
        else:
            file_name = "Unknown"
        
        # Send queue confirmation
        status_text = f"✅ **File added to queue!**\n\n"
        status_text += f"**File:** `{file_name[:50]}`\n"
        status_text += f"**Queue Position:** `{queue_position}`\n"
        status_text += f"**Queue Size:** `{processing_queue.get_queue_length()}`\n\n"
        status_text += "⏳ **Please wait, files are processed one by one...**"
        
        try:
            await message.reply_text(status_text)
        except Exception as e:
            print(f"Error sending queue message: {e}")
        
        print(f"Added file to queue. Task ID: {task_id}, Position: {queue_position}")
        
    except Exception as e:
        print(f"Error in group file handler: {e}")

# ==================== PRIVATE COMMAND HANDLERS ====================
@app.on_message(filters.command("start") & filters.private)
async def start_handler(client, message):
    try:
        user = message.from_user
        await db.add_user(user.id)
        
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("📚 ʜᴇʟᴘ", callback_data='help'), InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata')],
            [
                InlineKeyboardButton('📢 ᴜᴘᴅᴀᴛᴇs', url='https://t.me/AnimeMultiDub'),
                InlineKeyboardButton('🆘 sᴜᴘᴘᴏʀᴛ', url='https://t.me/CodeflixSupport')
            ],
            [
                InlineKeyboardButton('📊 Queue Stats', callback_data='queue_status'),
                InlineKeyboardButton('👑 Admin Priority', callback_data='admin_priority')
            ]
        ])
        
        if Config.START_PIC:
            await message.reply_photo(
                Config.START_PIC,
                caption=Txt.START_TXT.format(user.mention),
                reply_markup=buttons
            )
        else:
            await message.reply_text(
                Txt.START_TXT.format(user.mention),
                reply_markup=buttons
            )
    except Exception as e:
        print(f"Error in start handler: {e}")

@app.on_message(filters.command("help") & filters.private)
async def help_handler(client, message):
    try:
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')],
            [InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata'), InlineKeyboardButton("📊 Queue", callback_data='queue_status')],
            [InlineKeyboardButton("👑 Admin Priority", callback_data='admin_priority')]
        ])
        
        await message.reply_text(
            Txt.HELP_TXT,
            reply_markup=buttons,
            disable_web_page_preview=True
        )
    except Exception as e:
        print(f"Error in help handler: {e}")

# ==================== AUTO RENAME COMMAND ====================
@app.on_message(filters.command("autorename") & filters.private)
async def autorename_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text(
                "**Please provide a rename format!**\n\n"
                "**Example:** `/autorename {filename} [S{season}E{episode}] - {quality}`\n\n"
                "**Available variables:**\n"
                "- `{filename}`: Original filename\n"
                "- `{season}`: Season number\n"
                "- `{episode}`: Episode number\n"
                "- `{quality}`: Video quality\n"
                "- `{filesize}`: File size\n"
                "- `{duration}`: Duration (for videos)\n\n"
                "**Note:** This setting is saved per user."
            )
            return
        
        format_template = message.text.split(" ", 1)[1]
        await db.set_format_template(user_id, format_template)
        
        await message.reply_text(
            f"**✅ Rename format set successfully!**\n\n"
            f"**Your format:** `{format_template}`\n\n"
            "Now send me any file in an allowed group to rename it automatically."
        )
    except Exception as e:
        print(f"Error in autorename handler: {e}")

# ==================== CAPTION COMMANDS ====================
@app.on_message(filters.command("set_caption") & filters.private)
async def set_caption_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text(
                "**Please provide a caption format!**\n\n"
                "**Example:** `/set_caption {filename} | {filesize}`\n\n"
                "**Available variables:**\n"
                "- `{filename}`: Original filename\n"
                "- `{filesize}`: File size\n"
                "- `{duration}`: Duration (for videos)\n\n"
                "**Note:** Leave empty to remove caption."
            )
            return
        
        caption = message.text.split(" ", 1)[1]
        await db.set_caption(user_id, caption)
        
        await message.reply_text(f"**✅ Caption format set successfully!**\n\n**Your caption:** `{caption}`")
    except Exception as e:
        print(f"Error in set_caption handler: {e}")

@app.on_message(filters.command("view_caption") & filters.private)
async def view_caption_handler(client, message):
    try:
        user_id = message.from_user.id
        caption = await db.get_caption(user_id)
        
        if caption:
            await message.reply_text(
                f"**📝 Your Current Caption Format:**\n\n"
                f"`{caption}`\n\n"
                "**Variables Available:**\n"
                "- `{filename}`: Original filename\n"
                "- `{filesize}`: File size\n"
                "- `{duration}`: Duration (for videos)"
            )
        else:
            await message.reply_text(
                "**❌ No caption format set!**\n\n"
                "Use `/set_caption [format]` to set a caption format."
            )
    except Exception as e:
        print(f"Error in view_caption handler: {e}")

# ==================== METADATA COMMANDS ====================
@app.on_message(filters.command("metadata") & filters.private)
async def metadata_toggle_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        current = await db.get_metadata(user_id)
        new_value = not current
        
        await db.set_metadata(user_id, new_value)
        
        status = "✅ **ENABLED**" if new_value else "❌ **DISABLED**"
        await message.reply_text(
            f"**Metadata setting updated!**\n\n"
            f"**Status:** {status}\n\n"
            "Metadata will now be " + ("added" if new_value else "skipped") + " for your files."
        )
    except Exception as e:
        print(f"Error in metadata handler: {e}")

@app.on_message(filters.command("view_metadata") & filters.private)
async def view_metadata_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        title = await db.get_title(user_id)
        author = await db.get_author(user_id)
        artist = await db.get_artist(user_id)
        audio = await db.get_audio(user_id)
        subtitle = await db.get_subtitle(user_id)
        video = await db.get_video(user_id)
        metadata_enabled = await db.get_metadata(user_id)
        
        status = "✅ **ENABLED**" if metadata_enabled else "❌ **DISABLED**"
        
        await message.reply_text(
            f"**📊 Your Metadata Settings**\n\n"
            f"**Metadata Status:** {status}\n\n"
            f"**Title:** `{title}`\n"
            f"**Author:** `{author}`\n"
            f"**Artist:** `{artist}`\n"
            f"**Audio:** `{audio}`\n"
            f"**Subtitle:** `{subtitle}`\n"
            f"**Video:** `{video}`\n\n"
            f"**Commands to change:**\n"
            f"- `/settitle [text]`\n"
            f"- `/setauthor [text]`\n"
            f"- `/setartist [text]`\n"
            f"- `/setaudio [text]`\n"
            f"- `/setsubtitle [text]`\n"
            f"- `/setvideo [text]`\n"
            f"- `/metadata` to toggle on/off"
        )
    except Exception as e:
        print(f"Error in view_metadata handler: {e}")

@app.on_message(filters.command("delete_metadata") & filters.private)
async def delete_metadata_handler(client, message):
    try:
        user_id = message.from_user.id
        
        await db.set_title(user_id, "Encoded by @AnimeMultiDub")
        await db.set_author(user_id, "@AnimeMultiDub")
        await db.set_artist(user_id, "@AnimeMultiDub")
        await db.set_audio(user_id, "By @AnimeMultiDub")
        await db.set_subtitle(user_id, "By @AnimeMultiDub")
        await db.set_video(user_id, "Encoded By @AnimeMultiDub")
        
        await message.reply_text(
            "**✅ Metadata reset to default values!**\n\n"
            "All metadata fields have been reset to default values."
        )
    except Exception as e:
        print(f"Error in delete_metadata handler: {e}")

@app.on_message(filters.command("showmetadata") & filters.private)
async def showmetadata_handler(client, message):
    await view_metadata_handler(client, message)

# ==================== METADATA SETTING COMMANDS ====================
@app.on_message(filters.command("settitle") & filters.private)
async def settitle_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide a title!**\n\nExample: `/settitle My Custom Title`")
            return
        
        title = message.text.split(" ", 1)[1]
        await db.set_title(user_id, title)
        
        await message.reply_text(f"**✅ Title set to:** `{title}`")
    except Exception as e:
        print(f"Error in settitle handler: {e}")

@app.on_message(filters.command("setauthor") & filters.private)
async def setauthor_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide an author!**\n\nExample: `/setauthor Author Name`")
            return
        
        author = message.text.split(" ", 1)[1]
        await db.set_author(user_id, author)
        
        await message.reply_text(f"**✅ Author set to:** `{author}`")
    except Exception as e:
        print(f"Error in setauthor handler: {e}")

@app.on_message(filters.command("setartist") & filters.private)
async def setartist_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide an artist!**\n\nExample: `/setartist Artist Name`")
            return
        
        artist = message.text.split(" ", 1)[1]
        await db.set_artist(user_id, artist)
        
        await message.reply_text(f"**✅ Artist set to:** `{artist}`")
    except Exception as e:
        print(f"Error in setartist handler: {e}")

@app.on_message(filters.command("setaudio") & filters.private)
async def setaudio_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide audio metadata!**\n\nExample: `/setaudio Audio Metadata`")
            return
        
        audio = message.text.split(" ", 1)[1]
        await db.set_audio(user_id, audio)
        
        await message.reply_text(f"**✅ Audio metadata set to:** `{audio}`")
    except Exception as e:
        print(f"Error in setaudio handler: {e}")

@app.on_message(filters.command("setsubtitle") & filters.private)
async def setsubtitle_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide subtitle metadata!**\n\nExample: `/setsubtitle Subtitle Metadata`")
            return
        
        subtitle = message.text.split(" ", 1)[1]
        await db.set_subtitle(user_id, subtitle)
        
        await message.reply_text(f"**✅ Subtitle metadata set to:** `{subtitle}`")
    except Exception as e:
        print(f"Error in setsubtitle handler: {e}")

@app.on_message(filters.command("setvideo") & filters.private)
async def setvideo_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text("**Please provide video metadata!**\n\nExample: `/setvideo Video Metadata`")
            return
        
        video = message.text.split(" ", 1)[1]
        await db.set_video(user_id, video)
        
        await message.reply_text(f"**✅ Video metadata set to:** `{video}`")
    except Exception as e:
        print(f"Error in setvideo handler: {e}")

# ==================== THUMBNAIL COMMANDS ====================
@app.on_message(filters.command("set_thumbnail") & filters.private)
async def set_thumbnail_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if message.reply_to_message and message.reply_to_message.photo:
            photo = message.reply_to_message.photo
            file_id = photo.file_id
            
            await db.set_thumbnail(user_id, file_id)
            await message.reply_text(
                "**✅ Thumbnail set successfully!**\n\n"
                "This thumbnail will be used for your uploaded files.\n"
                "Use `/view_thumbnail` to see it or `/delete_thumbnail` to remove it."
            )
        else:
            await message.reply_text(
                "**Please reply to a photo to set it as thumbnail!**\n\n"
                "**Usage:**\n"
                "1. Send a photo\n"
                "2. Reply to it with `/set_thumbnail`"
            )
    except Exception as e:
        print(f"Error in set_thumbnail handler: {e}")

@app.on_message(filters.command("view_thumbnail") & filters.private)
async def view_thumbnail_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        thumbnail = await db.get_thumbnail(user_id)
        
        if thumbnail:
            await message.reply_photo(
                thumbnail,
                caption="**📸 Your Current Thumbnail**\n\n"
                        "Use `/delete_thumbnail` to remove this thumbnail."
            )
        else:
            await message.reply_text(
                "**📸 No thumbnail set!**\n\n"
                "Use `/set_thumbnail` to set a thumbnail from a photo.\n"
                "Reply to any photo with `/set_thumbnail` to set it as your thumbnail."
            )
    except Exception as e:
        print(f"Error in view_thumbnail handler: {e}")

@app.on_message(filters.command("delete_thumbnail") & filters.private)
async def delete_thumbnail_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.set_thumbnail(user_id, None)
        
        await message.reply_text(
            "**✅ Thumbnail deleted successfully!**\n\n"
            "Your files will now use default thumbnails.\n"
            "Use `/set_thumbnail` to set a new thumbnail."
        )
    except Exception as e:
        print(f"Error in delete_thumbnail handler: {e}")

@app.on_message(filters.command("view_thumb") & filters.private)
async def view_thumb_handler(client, message):
    await view_thumbnail_handler(client, message)

# ==================== MEDIA TYPE COMMAND ====================
@app.on_message(filters.command("mediatype") & filters.private)
async def mediatype_handler(client, message):
    try:
        user_id = message.from_user.id
        await db.add_user(user_id)
        
        if len(message.command) < 2:
            await message.reply_text(
                "**Please specify media type!**\n\n"
                "**Available options:**\n"
                "- `document` - Upload as document (default)\n"
                "- `video` - Upload videos as video files\n"
                "- `audio` - Upload audios as audio files\n\n"
                "**Usage:** `/mediatype [document/video/audio]`"
            )
            return
        
        media_type = message.command[1].lower()
        
        if media_type not in ["document", "video", "audio"]:
            await message.reply_text(
                "**Invalid media type!**\n\n"
                "**Available options:** document, video, audio\n"
                "**Example:** `/mediatype video`"
            )
            return
        
        await db.set_media_preference(user_id, media_type)
        
        await message.reply_text(
            f"**✅ Media type preference set to:** `{media_type}`\n\n"
            f"Your files will now be uploaded as **{media_type}** files."
        )
    except Exception as e:
        print(f"Error in mediatype handler: {e}")

# ==================== QUEUE COMMANDS ====================
@app.on_message(filters.command("queue") & filters.private)
async def queue_handler(client, message):
    try:
        user_id = message.from_user.id
        queue_info = processing_queue.get_queue_info()
        
        # Find user's tasks in queue
        user_tasks = []
        for task in queue_info['waiting_list']:
            if task['user_id'] == user_id:
                user_tasks.append(task)
        
        if not user_tasks and queue_info['current'] and queue_info['current']['user_id'] != user_id:
            await message.reply_text(
                "**📭 You have no files in the queue!**\n\n"
                "Send any file in an allowed group to add it to the queue."
            )
            return
        
        response = "**📊 Your Queue Status**\n\n"
        
        # Check if currently processing user's file
        if queue_info['current'] and queue_info['current']['user_id'] == user_id:
            current = queue_info['current']
            response += f"🔄 **Currently Processing:**\n"
            response += f"• `{current.get('file_name', 'Unknown')[:40]}`\n"
            if 'start_time' in current:
                elapsed = time.time() - current['start_time']
                response += f"• Processing for: `{TimeFormatter(elapsed*1000)}`\n"
            response += "\n"
        
        if user_tasks:
            response += f"**📋 Waiting in Queue:** `{len(user_tasks)}` files\n\n"
            for i, task in enumerate(user_tasks[:5]):
                wait_time = time.time() - task['added_time']
                response += f"**#{task['position']}** - `{task['file_name'][:40]}`\n"
                response += f"  ⏱️ Waiting: `{TimeFormatter(wait_time*1000)}`\n\n"
            
            if len(user_tasks) > 5:
                response += f"... and {len(user_tasks) - 5} more files\n\n"
        
        # Add queue statistics
        response += f"**📈 Queue Statistics:**\n"
        response += f"• Total in queue: `{queue_info['total']}`\n"
        response += f"• Admin waiting: `{queue_info['admin_waiting']}`\n"
        response += f"• Users waiting: `{queue_info['user_waiting']}`\n"
        response += f"• Currently processing: `{'Yes' if queue_info['is_processing'] else 'No'}`\n"
        
        await message.reply_text(response)
    except Exception as e:
        print(f"Error in queue handler: {e}")

@app.on_message(filters.command("queue_stats") & filters.private)
async def queue_stats_handler(client, message):
    try:
        queue_info = processing_queue.get_queue_info()
        
        if queue_info['total'] == 0 and not queue_info['is_processing'] and queue_info['paused'] == 0:
            await message.reply_text("📭 **Queue is empty!**\nNo files in processing queue.")
            return
        
        status_text = "📊 **Queue Statistics**\n\n"
        
        # Admin priority status
        admin_priority_status = "✅ **ENABLED**" if queue_info['admin_priority'] else "❌ **DISABLED**"
        status_text += f"**Admin Priority:** {admin_priority_status}\n"
        
        # Admin mode status
        if queue_info['admin_mode']:
            status_text += "**Admin Mode:** 🚨 **ACTIVE**\n\n"
        else:
            status_text += "**Admin Mode:** ✅ **INACTIVE**\n\n"
        
        # Current task
        if queue_info['is_processing'] and queue_info.get('current'):
            current = queue_info['current']
            priority_text = "🚨 **ADMIN**" if current.get('is_admin') else "👤 **USER**"
            status_text += f"🔄 **Currently Processing ({priority_text}):**\n"
            status_text += f"   • `{current.get('file_name', 'Unknown')[:30]}`\n"
            status_text += f"   • User ID: `{current.get('user_id', 'Unknown')}`\n"
            if 'start_time' in current:
                elapsed = time.time() - current['start_time']
                status_text += f"   • Processing for: `{TimeFormatter(elapsed*1000)}`\n"
            status_text += "\n"
        
        status_text += f"📋 **Waiting in Queue:** `{queue_info['total']}` files\n"
        status_text += f"   • 👑 Admin: `{queue_info['admin_waiting']}`\n"
        status_text += f"   • 👤 Users: `{queue_info['user_waiting']}`\n"
        
        # User-specific stats
        if message.from_user.id in queue_info['user_stats']:
            status_text += f"\n**Your Tasks in Queue:** `{queue_info['user_stats'][message.from_user.id]}`\n"
        
        status_text += f"\n**Overall Statistics:**\n"
        status_text += f"• ✅ Completed: `{queue_info['completed']}`\n"
        status_text += f"• ❌ Failed: `{queue_info['failed']}`\n"
        status_text += f"• ⏸️ Paused: `{queue_info['paused']}`\n"
        
        await message.reply_text(status_text)
    except Exception as e:
        print(f"Error in queue_stats handler: {e}")

# ==================== ADMIN COMMANDS ====================
@app.on_message(filters.command("admin_priority_on") & filters.private)
async def admin_priority_on_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        processing_queue.admin_priority_mode = True
        
        await message.reply_text(
            "✅ **Admin Priority Mode ENABLED!**\n\n"
            "Admin files will now be processed with highest priority.\n"
            "User files may be paused if admin files are added to queue."
        )
    except Exception as e:
        print(f"Error in admin_priority_on handler: {e}")

@app.on_message(filters.command("admin_priority_off") & filters.private)
async def admin_priority_off_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        processing_queue.admin_priority_mode = False
        
        await message.reply_text(
            "✅ **Admin Priority Mode DISABLED!**\n\n"
            "All files will now be processed in normal queue order."
        )
    except Exception as e:
        print(f"Error in admin_priority_off handler: {e}")

@app.on_message(filters.command("clear_queue") & filters.private)
async def clear_queue_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        queue_length = processing_queue.get_queue_length()
        
        processing_queue.clear_queue()
        
        await message.reply_text(
            f"✅ **Queue cleared successfully!**\n\n"
            f"• Removed `{queue_length}` waiting tasks\n"
            f"• Queue is now empty"
        )
    except Exception as e:
        print(f"Error in clear_queue handler: {e}")

@app.on_message(filters.command("stats") & filters.private)
async def stats_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        # Get bot uptime
        uptime_seconds = time.time() - Config.BOT_UPTIME
        uptime_str = str(timedelta(seconds=int(uptime_seconds)))
        
        # Get total users
        total_users = await db.total_users_count()
        
        # Get queue stats
        queue_info = processing_queue.get_queue_info()
        
        # Get allowed groups count
        total_groups = len(Config.ALLOWED_GROUPS)
        
        stats_text = f"""
📊 **Bot Statistics**

🤖 **Bot Info:**
• Uptime: `{uptime_str}`
• Pyrogram Version: `{__version__}`
• Total Users: `{total_users}`
• Allowed Groups: `{total_groups}`

👑 **Admin Priority:**
• Status: `{"✅ ENABLED" if processing_queue.admin_priority_mode else "❌ DISABLED"}`

📋 **Queue Status:**
• Currently Processing: `{"Yes" if queue_info['is_processing'] else "No"}`
• Waiting in Queue: `{queue_info['total']}`
• Admin Waiting: `{queue_info['admin_waiting']}`
• Users Waiting: `{queue_info['user_waiting']}`

📈 **Task History:**
• Completed Tasks: `{queue_info['completed']}`
• Failed Tasks: `{queue_info['failed']}`
• Total Processed: `{queue_info['completed'] + queue_info['failed']}`
"""
        
        await message.reply_text(stats_text)
        
    except Exception as e:
        print(f"Error in stats handler: {e}")

@app.on_message(filters.command("add_group") & filters.private)
async def add_group_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        if len(message.command) < 2:
            await message.reply_text(
                "**Please provide a group ID!**\n\n"
                "**Usage:** `/add_group [group_id]`\n\n"
                "**How to get group ID:**\n"
                "1. Add `@MissRose_bot` to your group\n"
                "2. Use `/id` command\n"
                "3. Copy the group ID (negative number)"
            )
            return
        
        group_id = int(message.command[1])
        
        # Check if already added
        if group_id in Config.ALLOWED_GROUPS:
            await message.reply_text(f"❌ Group `{group_id}` is already in the allowed list!")
            return
        
        await db.add_group(group_id)
        
        await message.reply_text(
            f"✅ **Group added successfully!**\n\n"
            f"**Group ID:** `{group_id}`\n\n"
            f"Now users can use the bot in this group."
        )
            
    except ValueError:
        await message.reply_text("❌ **Invalid group ID!** Please provide a valid numeric group ID.")
    except Exception as e:
        print(f"Error in add_group handler: {e}")

@app.on_message(filters.command("remove_group") & filters.private)
async def remove_group_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        if len(message.command) < 2:
            await message.reply_text(
                "**Please provide a group ID!**\n\n"
                "**Usage:** `/remove_group [group_id]`\n\n"
                "**View allowed groups:** `/list_groups`"
            )
            return
        
        group_id = int(message.command[1])
        
        # Check if exists
        if group_id not in Config.ALLOWED_GROUPS:
            await message.reply_text(f"❌ Group `{group_id}` is not in the allowed list!")
            return
        
        await db.remove_group(group_id)
        
        await message.reply_text(
            f"✅ **Group removed successfully!**\n\n"
            f"**Group ID:** `{group_id}`\n\n"
            f"Users can no longer use the bot in this group."
        )
            
    except ValueError:
        await message.reply_text("❌ **Invalid group ID!** Please provide a valid numeric group ID.")
    except Exception as e:
        print(f"Error in remove_group handler: {e}")

@app.on_message(filters.command("list_groups") & filters.private)
async def list_groups_handler(client, message):
    try:
        if message.from_user.id not in Config.ADMIN:
            await message.reply_text("❌ **Admin only command!**")
            return
        
        groups = await db.get_all_groups()
        
        if not groups:
            await message.reply_text("📭 **No groups in allowed list!**")
            return
        
        response = f"📋 **Allowed Groups ({len(groups)})**\n\n"
        
        for i, group in enumerate(groups, 1):
            group_id = group['_id']
            added_date = group.get('added_date', 'Unknown')
            
            # Try to get group info
            try:
                chat = await app.get_chat(group_id)
                group_name = chat.title if hasattr(chat, 'title') else f"Group {group_id}"
                response += f"{i}. **{group_name}**\n"
                response += f"   • ID: `{group_id}`\n"
            except:
                response += f"{i}. **Group {group_id}**\n"
            
            response += f"   • Added: `{added_date[:10]}`\n"
            response += f"   • Remove: `/remove_group {group_id}`\n\n"
        
        await message.reply_text(response[:4000])
        
    except Exception as e:
        print(f"Error in list_groups handler: {e}")

# ==================== CALLBACK QUERY HANDLER ====================
@app.on_callback_query()
async def callback_query_handler(client, callback_query):
    try:
        user_id = callback_query.from_user.id
        
        if callback_query.data == 'help':
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')],
                [InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata'), 
                 InlineKeyboardButton("📊 Queue", callback_data='queue_status')],
                [InlineKeyboardButton("👑 Admin Priority", callback_data='admin_priority')]
            ])
            
            await callback_query.message.edit_text(
                Txt.HELP_TXT,
                reply_markup=buttons,
                disable_web_page_preview=True
            )
        
        elif callback_query.data == 'home':
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("📚 ʜᴇʟᴘ", callback_data='help'), 
                 InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata')],
                [
                    InlineKeyboardButton('📢 ᴜᴘᴅᴀᴛᴇs', url='https://t.me/AnimeMultiDub'),
                    InlineKeyboardButton('🆘 sᴜᴘᴘᴏʀᴛ', url='https://t.me/CodeflixSupport')
                ],
                [
                    InlineKeyboardButton('📊 Queue Stats', callback_data='queue_status'),
                    InlineKeyboardButton('👑 Admin Priority', callback_data='admin_priority')
                ]
            ])
            
            await callback_query.message.edit_text(
                Txt.START_TXT.format(callback_query.from_user.mention),
                reply_markup=buttons
            )
        
        elif callback_query.data == 'metadata':
            metadata_enabled = await db.get_metadata(user_id)
            status = "✅ **ENABLED**" if metadata_enabled else "❌ **DISABLED**"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔧 View Metadata", callback_data='view_metadata')],
                [InlineKeyboardButton(f"{'❌ Disable' if metadata_enabled else '✅ Enable'} Metadata", 
                                      callback_data='toggle_metadata')],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')]
            ])
            
            await callback_query.message.edit_text(
                f"**⚙️ Metadata Settings**\n\n"
                f"**Current Status:** {status}\n\n"
                f"Metadata adds title, author, artist, and other info to your files."
                f"How to set metadata : use /settitle /setauthor /setartist /setaudio /setsubtile /setvideo \n like /setaudio @AnimeMultiDub",
                reply_markup=buttons
            )
        
        elif callback_query.data == 'toggle_metadata':
            current = await db.get_metadata(user_id)
            new_value = not current
            await db.set_metadata(user_id, new_value)
            
            status = "✅ **ENABLED**" if new_value else "❌ **DISABLED**"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔧 View Metadata", callback_data='view_metadata')],
                [InlineKeyboardButton(f"{'❌ Disable' if new_value else '✅ Enable'} Metadata", 
                                      callback_data='toggle_metadata')],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')]
            ])
            
            await callback_query.message.edit_text(
                f"**✅ Metadata setting updated!**\n\n"
                f"**New Status:** {status}",
                reply_markup=buttons
            )
        
        elif callback_query.data == 'view_metadata':
            title = await db.get_title(user_id)
            author = await db.get_author(user_id)
            artist = await db.get_artist(user_id)
            audio = await db.get_audio(user_id)
            subtitle = await db.get_subtitle(user_id)
            video = await db.get_video(user_id)
            metadata_enabled = await db.get_metadata(user_id)
            
            status = "✅ **ENABLED**" if metadata_enabled else "❌ **DISABLED**"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Back to Settings", callback_data='metadata')],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')]
            ])
            
            await callback_query.message.edit_text(
                f"**📊 Your Metadata Settings**\n\n"
                f"**Metadata Status:** {status}\n\n"
                f"**Title:** `{title}`\n"
                f"**Author:** `{author}`\n"
                f"**Artist:** `{artist}`\n"
                f"**Audio:** `{audio}`\n"
                f"**Subtitle:** `{subtitle}`\n"
                f"**Video:** `{video}`",
                reply_markup=buttons
            )
        
        elif callback_query.data == 'queue_status':
            await callback_query.answer()
            await queue_stats_handler(client, callback_query.message)
        
        elif callback_query.data == 'admin_priority':
            if user_id not in Config.ADMIN:
                await callback_query.answer("❌ Admin only feature!", show_alert=True)
                return
            
            status = "✅ **ENABLED**" if processing_queue.admin_priority_mode else "❌ **DISABLED**"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"{'❌ Disable' if processing_queue.admin_priority_mode else '✅ Enable'} Priority", 
                                      callback_data='toggle_admin_priority')],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')]
            ])
            
            await callback_query.message.edit_text(
                f"**👑 Admin Priority Settings**\n\n"
                f"**Current Status:** {status}",
                reply_markup=buttons
            )
        
        elif callback_query.data == 'toggle_admin_priority':
            if user_id not in Config.ADMIN:
                await callback_query.answer("❌ Admin only feature!", show_alert=True)
                return
            
            processing_queue.admin_priority_mode = not processing_queue.admin_priority_mode
            status = "✅ **ENABLED**" if processing_queue.admin_priority_mode else "❌ **DISABLED**"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"{'❌ Disable' if processing_queue.admin_priority_mode else '✅ Enable'} Priority", 
                                      callback_data='toggle_admin_priority')],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data='home')]
            ])
            
            await callback_query.message.edit_text(
                f"**✅ Admin Priority updated!**\n\n"
                f"**New Status:** {status}",
                reply_markup=buttons
            )
        
        await callback_query.answer()
    except Exception as e:
        print(f"Error in callback handler: {e}")

# ==================== MAIN ====================
async def main():
    """Main function to start the bot"""
    # Start the bot
    await app.start()
    
    # Initialize database
    await db.init_db()
    
    # Start queue worker as background task
    asyncio.create_task(queue_worker())
    
    # Get bot info
    me = await app.get_me()
    print(f"✅ Bot started as @{me.username}")
    print(f"✅ Bot ID: {me.id}")
    print(f"✅ Allowed Groups: {len(Config.ALLOWED_GROUPS)} groups")
    print("✅ Bot is ready and commands will work continuously!")
    
    # Send startup message
    try:
        await app.send_message(
            Config.LOG_CHANNEL,
            f"🤖 **Bot Started Successfully!**\n\n"
            f"**Name:** {me.first_name}\n"
            f"**Username:** @{me.username}\n"
            f"**ID:** `{me.id}`\n"
            f"**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
    except:
        pass
    
    # Keep the bot running
    await idle()
    
    # Stop the bot
    await app.stop()

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Check for ffmpeg
    try:
        result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, check=True)
        print("✅ FFmpeg is installed and working")
    except:
        print("⚠️ WARNING: FFmpeg not found! Metadata features will not work.")
    
    print("\n" + "="*60)
    print("🚀 Starting FINAL FIXED Auto Rename Bot...")
    print("="*60)
    print(f"🤖 Bot Name: {Config.BOT_TOKEN.split(':')[0]}")
    print(f"👑 Admins: {Config.ADMIN}")
    print(f"📋 Allowed Groups: {len(Config.ALLOWED_GROUPS)}")
    print(f"👷 Queue System: ACTIVE ({Config.TIMEOUT_SECONDS} second timeout)")
    print(f"📦 Max File Size: {humanbytes(Config.MAX_FILE_SIZE)}")
    print("👑 Admin Priority: DISABLED by default")
    print("🔧 Commands: Private chat only for setup")
    print("📁 Groups: Bot works only in allowed groups")
    print("✅ IMPORTANT: Commands will work continuously now!")
    print("🤖 Bot is running. Press Ctrl+C to stop.")
    print("="*60 + "\n")
    
    try:
        app.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()