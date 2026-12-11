import os
import io
import base64
import requests
import numpy as np
import matplotlib
matplotlib.use('Agg') # Важно для работы без GUI на сервере
import matplotlib.pyplot as plt
from PIL import Image

from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI()

# Подключение статики и шаблонов
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ВАШИ КЛЮЧИ ОТ GOOGLE RECAPTCHA (Замените на свои)
RECAPTCHA_SECRET_KEY = "6LfUZUUuAAAAADCN35yb7ExJFDPTPuG8NDUBZqCN"

# Функция для создания и сохранения гистограмм
def create_histogram(image_array, filename):
    plt.figure(figsize=(8, 4))
    colors = ('r', 'g', 'b')
    for i, color in enumerate(colors):
        # Вычисляем гистограмму для каждого канала (0-255)
        hist, bins = np.histogram(image_array[:, :, i], bins=256, range=(0, 256))
        plt.plot(bins[:-1], hist, color=color, alpha=0.7)
    
    plt.title('Распределение цветов (RGB)')
    plt.xlabel('Интенсивность')
    plt.ylabel('Количество пикселей')
    plt.xlim([0, 256])
    plt.tight_layout()
    plt.savefig(f"static/{filename}")
    plt.close()

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.post("/process", response_class=HTMLResponse)
async def process_image(
    request: Request, 
    brightness: float = Form(...), 
    g_recaptcha_response: str = Form(...), 
    file: UploadFile = File(...)
):
    # 1. Проверка капчи
    payload = {
        'secret': RECAPTCHA_SECRET_KEY,
        'response': g_recaptcha_response
    }
    captcha_res = requests.post('https://www.google.com/recaptcha/api/siteverify', data=payload)
    captcha_result = captcha_res.json()
    
    if not captcha_result.get('success'):
        raise HTTPException(status_code=400, detail="Ошибка проверки капчи")

    # 2. Обработка изображения
    content = await file.read()
    image = Image.open(io.BytesIO(content)).convert('RGB')
    
    # Сохраняем исходное
    orig_path = "static/original.jpg"
    image.save(orig_path)
    
    # Преобразуем в numpy для работы
    img_array = np.array(image)
    
    # Изменяем яркость (умножаем на коэффициент)
    # np.clip обрезает значения, чтобы они не выходили за пределы 0-255
    new_img_array = np.clip(img_array * brightness, 0, 255).astype(np.uint8)
    new_image = Image.fromarray(new_img_array)
    
    # Сохраняем результат
    result_path = "static/result.jpg"
    new_image.save(result_path)
    
    # 3. Создаем графики распределения цветов
    create_histogram(img_array, "hist_original.png")
    create_histogram(new_img_array, "hist_result.png")

    # 4. Возвращаем результат
    return templates.TemplateResponse(
        request=request, 
        name="result.html", 
        context={
            "orig_img": "/static/original.jpg",
            "res_img": "/static/result.jpg",
            "hist_orig": "/static/hist_original.png",
            "hist_res": "/static/hist_result.png"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)