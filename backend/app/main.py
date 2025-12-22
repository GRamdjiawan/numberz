from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import torch

from app.model import model
from app.utils import preprocess_image
from app.config import CONFIDENCE_THRESHOLD

from app.Clear_cache import Clear_cache
import base64

Clear_cache()

app = FastAPI(title="Digit Recognition API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictRequest(BaseModel):
    image_base64: str


class PredictResponse(BaseModel):
    prediction: str
    confidence: float
    probabilities: list[float]
    warning: str = ""


@app.post("/predict", response_model=PredictResponse)
def predict_digit(request: PredictRequest):

    print(request.image_base64)

    # with open("output.png", "wb") as f:
    #     f.write(base64.b64decode(request.image_base64.split(",")[1]))

    # ⬇️ preprocess_image moet (tensor, blank_score) teruggeven
    tensor, blank_score = preprocess_image(request.image_base64)

    # ==========================
    # FIX 1: BLANK DETECTIE
    # ==========================
    if blank_score > 250:
        return {
            "prediction": "?",
            "confidence": 0.0,
            "probabilities": [0.0] * 10,
            "warning": "Empty canvas detected"
        }

    with torch.no_grad():
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1)

        confidence, pred_idx = torch.max(probs, dim=1)
        confidence = confidence.item()
        pred_idx = pred_idx.item()

        probabilities = probs.squeeze().tolist()

        prediction = str(pred_idx)
        warning = ""

        # ==========================
        # FIX 2: SANITY CHECKS
        # ==========================

        # Te zeker = verdacht (lege blob / noise)
        if confidence > 0.995:
            prediction = "?"
            warning = "Prediction rejected: too confident"

        # 0/8 bias check (klassieke fout)
        if pred_idx in [0, 8] and probabilities[1] > 0.05:
            prediction = "?"
            warning = "Ambiguous between 1 and round digit"

        # Originele threshold
        if confidence < CONFIDENCE_THRESHOLD:
            prediction = "?"
            warning = "Model is unsure about this prediction"

    # ==========================
    # DEBUG LOGGING
    # ==========================
    print("=== PREDICT CALL ===")
    print(f"Blank score: {blank_score:.2f}")
    print(f"Confidence: {confidence:.4f}")
    print(f"Probabilities: {probabilities}")
    print(f"Prediction: {prediction}")
    print(f"Warning: {warning}")

    return {
        "prediction": prediction,
        "confidence": confidence,
        "probabilities": probabilities,
        "warning": warning
    }
