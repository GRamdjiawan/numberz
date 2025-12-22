from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import torch
import base64
from pathlib import Path
from datetime import datetime

from app.model import model
from app.utils import preprocess_image
from app.config import CONFIDENCE_THRESHOLD

from app.Clear_cache import Clear_cache
Clear_cache()

# Feedback directories
BASE_DIR = Path(__file__).resolve().parent.parent
FEEDBACK_DIR = BASE_DIR / "data" / "feedback"
CORRECT_DIR = FEEDBACK_DIR / "correct"
INCORRECT_DIR = FEEDBACK_DIR / "incorrect"

# Create feedback directories
for digit in range(10):
    (CORRECT_DIR / str(digit)).mkdir(parents=True, exist_ok=True)
    (INCORRECT_DIR / str(digit)).mkdir(parents=True, exist_ok=True)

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

    # print(request.image_base64)


    with open("output.png", "wb") as f:
        f.write(base64.b64decode(request.image_base64.split(",")[1]))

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


# =============================================
# FEEDBACK ENDPOINT
# =============================================
class FeedbackRequest(BaseModel):
    image_base64: str
    predicted: int
    correct: bool
    correct_label: Optional[int] = None  # Alleen nodig als correct=False
    probabilities: list[float]


class FeedbackResponse(BaseModel):
    success: bool
    message: str
    saved_path: str = ""
    model_confidence_on_correct: Optional[float] = None


@app.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(request: FeedbackRequest):
    """
    Sla gebruikersfeedback op voor toekomstige training.
    - correct=True: opslaan in data/feedback/correct/{predicted}/
    - correct=False: opslaan in data/feedback/incorrect/{correct_label}/
    """
    try:
        # Validatie
        if not request.correct and request.correct_label is None:
            return FeedbackResponse(
                success=False,
                message="correct_label is required when correct=False"
            )

        # Bepaal label en directory
        if request.correct:
            label = request.predicted
            save_dir = CORRECT_DIR / str(label)
        else:
            label = request.correct_label
            save_dir = INCORRECT_DIR / str(label)

        # Genereer unieke bestandsnaam
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"digit_{label}_{timestamp}.png"
        save_path = save_dir / filename

        # Decodeer en sla afbeelding op
        image_data = base64.b64decode(request.image_base64.split(",")[1])
        save_path.write_bytes(image_data)

        # Bereken model's confidence op het juiste label
        model_confidence_on_correct = None
        if not request.correct and request.correct_label is not None:
            model_confidence_on_correct = request.probabilities[request.correct_label]

        # Log feedback
        print("=== FEEDBACK RECEIVED ===")
        print(f"Correct: {request.correct}")
        print(f"Predicted: {request.predicted}")
        if not request.correct:
            print(f"Correct label: {request.correct_label}")
            print(f"Model confidence on correct: {model_confidence_on_correct:.4f}")
        print(f"Saved to: {save_path}")

        return FeedbackResponse(
            success=True,
            message="Feedback saved successfully!" if request.correct else f"Thanks! Model gave {model_confidence_on_correct:.1%} confidence to the correct digit.",
            saved_path=str(save_path),
            model_confidence_on_correct=model_confidence_on_correct
        )

    except Exception as e:
        print(f"Error saving feedback: {e}")
        return FeedbackResponse(
            success=False,
            message=f"Failed to save feedback: {str(e)}"
        )


@app.get("/feedback/stats")
def get_feedback_stats():
    """Haal statistieken op over verzamelde feedback."""
    stats = {
        "correct": {},
        "incorrect": {},
        "total_correct": 0,
        "total_incorrect": 0
    }

    for digit in range(10):
        correct_count = len(list((CORRECT_DIR / str(digit)).glob("*.png")))
        incorrect_count = len(list((INCORRECT_DIR / str(digit)).glob("*.png")))
        stats["correct"][str(digit)] = correct_count
        stats["incorrect"][str(digit)] = incorrect_count
        stats["total_correct"] += correct_count
        stats["total_incorrect"] += incorrect_count

    stats["total"] = stats["total_correct"] + stats["total_incorrect"]
    return stats