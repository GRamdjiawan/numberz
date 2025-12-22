from PIL import Image, ImageOps
import io
import base64
import torch
import torchvision.transforms as transforms
from app.config import IMAGE_SIZE
import numpy as np

def preprocess_image(base64_str: str):
    image_data = base64.b64decode(base64_str.split(",")[1])
    image = Image.open(io.BytesIO(image_data)).convert("L")

    # 👉 ARRAY VOOR BLANK CHECK
    np_img = np.array(image)

    # Leeg = bijna alles wit
    blank_score = np.mean(np_img)

    # Invert NA blank check
    image = ImageOps.invert(image)

    transform = transforms.Compose([
        transforms.Resize((28, 28)),
        transforms.ToTensor(),
        transforms.Normalize((0.5,), (0.5,))
    ])

    tensor = transform(image).unsqueeze(0)

    return tensor, blank_score

def is_blank(tensor, threshold=0.005):
    # Absolute waarden, debug output
    mean_val = tensor.abs().mean().item()
    print(f"[DEBUG] Mean pixel value: {mean_val}")
    return mean_val < threshold
