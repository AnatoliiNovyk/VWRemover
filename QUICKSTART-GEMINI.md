# 🚀 Video Watermark Remover - Gemini API (No GPU!)

## Швидкий старт за 5 хвилин

### Варіант 1: Localy (Recommended for testing)

```bash
# 1. Отримайте Gemini API ключ
# → https://ai.google.dev/ (free tier доступний!)

# 2. Клонуємо репо
git clone <repo>
cd video-watermark-remover

# 3. Установка
pip install -r requirements-gemini.txt

# 4. Налаштування
cp .env.gemini .env
# ✏️ Впишіть свій GEMINI_API_KEY в .env

# 5. Запуск бекенду
python backend-gemini-api.py

# 6. Фронтенд (нова табуляція)
cd frontend
python -m http.server 3000

# 7. Браузер
# http://localhost:3000
```

---

## 💰 Вартість (Gemini 2.0 Flash)

| Параметр | Ціна |
|----------|------|
| Вхід (відео) | $0.30 за 1M токенів |
| Вихід (зображення) | $30 за 1M токенів |
| Per frame | ≈ $0.05-0.10 |
| Per video (1 min) | ≈ $1.50-3.00 |
| Free tier | 60 запитів/день |

**Приклад:**
- 5-хвилинне відео = 150 кадрів (при вибірці кожний 2-й)
- Вартість ≈ $7.50-15.00
- Без GPU, без інфраструктури!

---

## 🔄 Як це працює

```
Відео (MP4)
    ↓
Витягнення кадрів (cv2 OpenCV)
    ↓
Для кожного кадру:
  ├─ Конвертуємо у base64
  ├─ Відправляємо Gemini з промптом
  ├─ Gemini генерує версію БЕЗ водяного знака
  └─ Зберігаємо результат
    ↓
Складаємо кадри у відео
    ↓
Завантажуємо (MP4 H.264)
```

---

## ✅ Переваги Gemini підходу

✅ **Нема GPU потреби** - обробка в хмарі
✅ **Нема інфраструктури** - тільки API ключ
✅ **Дешево** - платиш за використання
✅ **Швидко** - паралельна обробка 
✅ **Якісно** - Gemini 2.0 Flash відмінно видаляє
✅ **Простий deploy** - тільки Python скрипт

---

## 🎯 Отримання Gemini API ключа

### Крок 1: Перейти на https://ai.google.dev/

### Крок 2: Натиснути "Get API Key"

### Крок 3: Вибрати Google проект
- Якщо немаєте → create new

### Крок 4: Скопіювати ключ

### Крок 5: Встановити в .env
```bash
# .env
GEMINI_API_KEY=AIzaSy...your-key-here
```

---

## 🧪 Тестування

### Перевірити API доступ
```bash
curl http://localhost:8000/health
```

Повинно вивести:
```json
{
  "status": "ok",
  "service": "Gemini 2.0 Flash",
  "api_available": true
}
```

### Тестовий запит
```bash
curl -X POST http://localhost:8000/api/pricing
```

### Тестовий видеофайл
```bash
# Створити маленький тестовий MP4
ffmpeg -f lavfi -i testsrc=duration=5:size=1280x720:rate=30 \
  -f lavfi -i sine=frequency=1000:duration=5 \
  test_video.mp4

# Додати водяний знак (текст) - для тесту
ffmpeg -i test_video.mp4 \
  -vf "drawtext=text='WATERMARK':fontsize=60:x=10:y=10:fontcolor=white" \
  test_video_watermark.mp4
```

---

## 📊 Обробка велико відео

### Для 1-годинного відео

**Питання:** Чи обробляємо всі 108,000 кадрів?

**Відповідь:** НІ! Використовуємо вибірку:

```python
# backend-gemini-api.py

every_nth = 2  # Обробляємо кожний 2-й кадр
# 1 hour = 108,000 frames
# 108,000 / 2 = 54,000 кадрів
# Усім: 54,000 × $0.05 = $2,700 (дорого!)

# Краще:
every_nth = 10  # Кожний 10-й кадр
# 108,000 / 10 = 10,800 кадрів
# Вартість: 10,800 × $0.05 = $540

# Ще краще - інтерполяція:
# Обробляємо кожний 30-й кадр + інтерполюємо між ними
```

---

## 🛠️ Налаштування параметрів

### backend-gemini-api.py

```python
# Змінте якість обробки
every_nth = 2  # 1=all, 2=every 2nd, 5=every 5th

# Максимум кадрів для тесту
max_frames = 50  # Для швидкого тесту

# Модель (якщо доступна новіша)
MODEL = "gemini-2.5-flash"  # Коли буде випущена
```

---

## 🐛 Troubleshooting

### "GEMINI_API_KEY not found"
```bash
# Перевірити .env файл
cat .env

# Має бути:
# GEMINI_API_KEY=AIzaSy...
```

### "API quota exceeded"
- Free tier: 60 запитів/день
- Купіть більше на https://console.cloud.google.com
- Або чекайте до наступного дня

### "Gemini didn't return image"
- Спробуйте інший промпт
- Перевірте розмір кадру (>100x100px)
- Зменшіть кількість кадрів

### Медленна обробка
- Це нормально! Gemini обробляє на серверах Google
- Чекайте 10-30 сек за кадр
- Можна зберігати проміжні результати

---

## 🚀 Deployment

### Docker + Gemini

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements-gemini.txt .
RUN pip install -r requirements-gemini.txt

COPY backend-gemini-api.py .
COPY .env .env

EXPOSE 8000

CMD ["python", "backend-gemini-api.py"]
```

### Запуск
```bash
docker build -t watermark-remover-gemini .
docker run -p 8000:8000 \
  -e GEMINI_API_KEY="your-key" \
  watermark-remover-gemini
```

---

## 💡 Pro Tips

### 1. Кешування результатів
```python
# Зберігайте оброблені кадри
# Якщо потрібно переробити - використовуйте cache
```

### 2. Batch обробка
```python
# Для 1000+ відео - використовуйте Batch API
# Ціна: -50% на вхід/вихід
```

### 3. Оптимізація
```python
# Зменшіть розмір кадру перед відправкою
image = image.resize((1280, 720))  # Замість 4K
```

---

## 📚 Додаткові ресурси

- [Gemini API Docs](https://ai.google.dev/docs)
- [Pricing Calculator](https://ai.google.dev/pricing)
- [Image Generation API](https://ai.google.dev/docs/vision)
- [Video Processing Guide](https://ai.google.dev/docs/multimodal)

---

**Готово! Тепер у тебе є Video Watermark Remover БЕЗ GPU!** 🎉

Просто беріш Gemini API ключ → запускаєш скрипт → готово!