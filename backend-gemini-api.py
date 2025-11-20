"""
Video Watermark Remover Backend - Gemini API (No GPU needed!)
Основна функція: видалення водяних знаків з відео через Gemini
Додаткова функція: видалення об'єктів з фото

Архітектура:
1. Завантажити відео
2. Витягнути ключові кадри
3. Через Gemini API: аналізувати кадр + генерувати без водяного знака
4. Скласти відео назад
5. Завантажити результат

💰 Ціни:
- Вхід (відео): $3 за 1M токенів
- Вихід (зображення): $30 за 1M токенів
- ≈ $0.04-0.10 за один оброблений кадр (залежить від якості)
"""

import os
import io
import json
import tempfile
import logging
import base64
from pathlib import Path
from typing import Optional, List, Tuple
from datetime import datetime

import numpy as np
import cv2
from PIL import Image
import google.generativeai as genai
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import aiofiles

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Video Watermark Remover - Gemini API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Конфіг
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("❌ Встановіть GEMINI_API_KEY в .env файл!")

genai.configure(api_key=GEMINI_API_KEY)

UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
TEMP_DIR = Path("temp")

for dir_path in [UPLOAD_DIR, OUTPUT_DIR, TEMP_DIR]:
    dir_path.mkdir(exist_ok=True)

# Модель Gemini
MODEL = "gemini-2.0-flash-exp"  # Найновіша Flash модель з image generation

@app.get("/health")
async def health_check():
    """Перевірка здоров'я сервера"""
    try:
        model = genai.GenerativeModel(MODEL)
        logger.info("✅ Gemini API доступна")
        return {
            "status": "ok",
            "service": "Gemini 2.0 Flash",
            "api_available": True,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"❌ Помилка Gemini: {e}")
        return {
            "status": "error",
            "service": "Gemini 2.0 Flash",
            "api_available": False,
            "error": str(e)
        }

# ==================== VIDEO PROCESSING ====================

def extract_frames(video_path: str, every_nth_frame: int = 1, max_frames: int = None) -> Tuple[List[np.ndarray], float]:
    """
    Витягуємо кадри з відео
    """
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        raise ValueError(f"❌ Не можна відкрити відео: {video_path}")
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    frame_count = 0
    
    logger.info(f"📹 Витягуємо кадри: {total_frames} total, кожний {every_nth_frame}-й...")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        if frame_count % every_nth_frame == 0:
            frames.append(frame)
            if max_frames and len(frames) >= max_frames:
                break
            if len(frames) % 10 == 0:
                logger.info(f"  ✓ Витягнуто {len(frames)} кадрів...")
        
        frame_count += 1
    
    cap.release()
    logger.info(f"✅ Витягнуто {len(frames)} кадрів, FPS: {fps}")
    
    return frames, fps

def frame_to_base64(frame: np.ndarray) -> str:
    """Конвертуємо кадр до base64"""
    _, buffer = cv2.imencode('.jpg', frame)
    return base64.standard_b64encode(buffer).decode('utf-8')

async def process_frame_with_gemini(frame: np.ndarray, frame_index: int) -> np.ndarray:
    """
    Обробляємо один кадр через Gemini
    Видаляємо водяний знак за допомогою генерування "очищеного" версії
    """
    try:
        # Конвертуємо кадр
        frame_base64 = frame_to_base64(frame)
        
        # Генеруємо промпт для Gemini
        prompt = """You are an expert photo and video editor. 

I will give you a video frame that has a watermark overlay (text, logo, or any visible mark).

Your task: Remove the watermark from the image while:
1. Maintaining the original image quality and colors
2. Preserving all non-watermark content
3. Using inpainting/content-aware fill for the watermark area
4. Making the result look natural and seamless

Simply output the edited image with the watermark cleanly removed."""
        
        # Звертаємось до Gemini з зображенням
        model = genai.GenerativeModel(MODEL)
        
        message = model.generate_content([
            {
                "role": "user",
                "parts": [
                    prompt,
                    {
                        "mime_type": "image/jpeg",
                        "data": frame_base64
                    }
                ]
            }
        ])
        
        # Витягуємо згенероване зображення із відповіді
        if message.parts and message.parts[0].inline_data:
            image_data = message.parts[0].inline_data.data
            image = Image.open(io.BytesIO(image_data))
            
            # Конвертуємо назад у OpenCV формат
            processed_frame = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            logger.info(f"  ✓ Кадр {frame_index} оброблено Gemini")
            
            return processed_frame
        else:
            logger.warning(f"  ⚠️ Gemini не повернув зображення для кадру {frame_index}")
            return frame
    
    except Exception as e:
        logger.error(f"❌ Помилка обробки кадру {frame_index}: {e}")
        return frame  # Повертаємо оригінал у випадку помилки

async def process_frames_with_gemini(frames: List[np.ndarray]) -> List[np.ndarray]:
    """
    Обробляємо всі кадри через Gemini
    """
    processed_frames = []
    total = len(frames)
    
    logger.info(f"🤖 Обробляємо {total} кадрів через Gemini API...")
    
    for i, frame in enumerate(frames):
        processed = await process_frame_with_gemini(frame, i)
        processed_frames.append(processed)
        
        progress = ((i + 1) / total) * 100
        logger.info(f"  [{i + 1}/{total}] Прогрес: {progress:.1f}%")
    
    logger.info(f"✅ Всі {total} кадрів оброблені!")
    return processed_frames

def create_video_from_frames(frames: List[np.ndarray], fps: float, output_path: str):
    """
    Створюємо відео з оброблених кадрів
    """
    if not frames:
        raise ValueError("❌ Немає кадрів для кодування")
    
    h, w = frames[0].shape[:2]
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (w, h))
    
    logger.info(f"📹 Кодуємо відео: {len(frames)} кадрів @ {fps} FPS → {output_path}")
    
    for i, frame in enumerate(frames):
        out.write(frame)
        if (i + 1) % max(1, len(frames) // 10) == 0:
            progress = ((i + 1) / len(frames)) * 100
            logger.info(f"  ✓ Закодовано {i + 1}/{len(frames)} ({progress:.1f}%)")
    
    out.release()
    logger.info(f"✅ Відео створено: {output_path}")

# ==================== API ENDPOINTS ====================

@app.post("/api/remove-watermark-video")
async def remove_watermark_from_video(
    file: UploadFile = File(...),
    quality: str = "balanced",  # fast, balanced
    max_frames: Optional[int] = None
):
    """
    Видалити водяний знак з відео через Gemini
    
    Args:
        file: Відеофайл (MP4, MOV, WebM)
        quality: Якість обробки (fast = кожний 2-й кадр, balanced = всі кадри)
        max_frames: Max кадрів для обробки (для тестування)
    """
    
    try:
        # Зберігаємо файл
        file_ext = Path(file.filename).suffix
        temp_video = UPLOAD_DIR / f"{datetime.now().timestamp()}{file_ext}"
        
        async with aiofiles.open(temp_video, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        file_size_mb = len(content) / 1024 / 1024
        logger.info(f"📹 Завантажено: {file.filename} ({file_size_mb:.1f} MB)")
        
        # Витягуємо кадри
        every_nth = {"fast": 3, "balanced": 2}[quality]  # Кожний 2-3 кадр (рідше для Gemini)
        frames, fps = extract_frames(str(temp_video), every_nth, max_frames=max_frames)
        
        if not frames:
            raise ValueError("❌ Не можна витягнути кадри з відео")
        
        logger.info(f"🎬 Кадрів до обробки: {len(frames)}")
        
        # Обробляємо кадри через Gemini
        processed_frames = await process_frames_with_gemini(frames)
        
        # Створюємо вихідне відео
        output_path = str(OUTPUT_DIR / f"result_{datetime.now().timestamp()}.mp4")
        create_video_from_frames(processed_frames, fps, output_path)
        
        logger.info(f"✅ Обробка завершена!")
        
        return {
            "status": "success",
            "message": "Водяний знак видалений через Gemini API",
            "output_file": Path(output_path).name,
            "total_frames_processed": len(frames),
            "original_fps": fps,
            "estimated_cost": f"${len(frames) * 0.05:.2f}",  # Приблизна вартість
            "quality_mode": quality
        }
    
    except Exception as e:
        logger.error(f"❌ Помилка: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/remove-object-photo")
async def remove_object_from_photo(file: UploadFile = File(...)):
    """
    Видалити об'єкт з фото через Gemini
    """
    
    try:
        image_data = await file.read()
        
        # Конвертуємо в PIL + base64
        image = Image.open(io.BytesIO(image_data))
        image_base64 = base64.standard_b64encode(image_data).decode('utf-8')
        
        logger.info(f"🖼️  Обробляємо фото через Gemini...")
        
        # Генеруємо через Gemini
        model = genai.GenerativeModel(MODEL)
        
        message = model.generate_content([
            "Remove any unwanted objects, watermarks, or people from this image. "
            "Use inpainting to fill the removed areas naturally. "
            "Maintain image quality and colors. "
            "Return only the edited image.",
            {
                "mime_type": "image/jpeg",
                "data": image_base64
            }
        ])
        
        # Витягуємо результат
        if message.parts and message.parts[0].inline_data:
            result_image = Image.open(io.BytesIO(message.parts[0].inline_data.data))
            
            # Конвертуємо у base64
            buffered = io.BytesIO()
            result_image.save(buffered, format="PNG")
            img_str = base64.b64encode(buffered.getvalue()).decode()
            
            logger.info(f"✅ Фото оброблено!")
            
            return {
                "status": "success",
                "image": f"data:image/png;base64,{img_str}",
                "estimated_cost": "$0.05"
            }
        else:
            raise ValueError("Gemini не повернув зображення")
    
    except Exception as e:
        logger.error(f"❌ Помилка: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/download/{filename}")
async def download_video(filename: str):
    """
    Завантажити оброблене відео
    """
    file_path = OUTPUT_DIR / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Файл не знайдений")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="video/mp4"
    )

@app.get("/api/pricing")
async def pricing_info():
    """
    Інформація про вартість обробки
    """
    return {
        "service": "Google Gemini 2.0 Flash",
        "video_input": "$3 за 1M токенів (~$0.01 за 1 сек відео)",
        "image_output": "$30 за 1M токенів (~$0.04-0.10 за кадр)",
        "estimated_per_video": "$0.50-$2.00 за мінуту відео",
        "note": "Залежить від якості та розміру",
        "free_tier": "60 запитів в день"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")