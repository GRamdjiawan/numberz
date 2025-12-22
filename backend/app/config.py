from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "model" / "mnist_cnn.pt"
CONFIDENCE_THRESHOLD = 0.6
IMAGE_SIZE = 28
