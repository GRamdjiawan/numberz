import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from torchvision import datasets, transforms
from torchvision.datasets import ImageFolder
from torch.utils.data import DataLoader, ConcatDataset
from pathlib import Path

# =====================
# Paden
# =====================
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "model"
OWN_DATA_DIR = DATA_DIR / "mydata"
FEEDBACK_DIR = DATA_DIR / "feedback"

MODEL_DIR.mkdir(exist_ok=True)
MODEL_PATH = MODEL_DIR / "mnist_cnn.pt"

# =====================
# Model (identiek aan backend)
# =====================
class SimpleCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv2d(1, 32, 3, 1)
        self.conv2 = nn.Conv2d(32, 64, 3, 1)
        self.fc1 = nn.Linear(9216, 128)
        self.fc2 = nn.Linear(128, 10)

    def forward(self, x):
        x = F.relu(self.conv1(x))
        x = F.relu(self.conv2(x))
        x = F.max_pool2d(x, 2)
        x = torch.flatten(x, 1)
        x = F.relu(self.fc1(x))
        return self.fc2(x)

# =====================
# Hyperparameters
# =====================
BATCH_SIZE = 64
EPOCHS = 8
LR = 0.001

device = torch.device("cpu")

# =====================
# Transforms
# =====================

train_transform = transforms.Compose([
    transforms.Grayscale(num_output_channels=1),  # 🔥 CRUCIAAL
    transforms.RandomRotation(10),
    transforms.RandomAffine(
        degrees=0,
        translate=(0.1, 0.1),
        scale=(0.9, 1.1)
    ),
    transforms.Resize((28, 28)),
    transforms.ToTensor(),
    transforms.Normalize((0.5,), (0.5,))
])

test_transform = transforms.Compose([
    transforms.Grayscale(num_output_channels=1),
    transforms.Resize((28, 28)),
    transforms.ToTensor(),
    transforms.Normalize((0.5,), (0.5,))
])

# =====================
# Datasets
# =====================

mnist_train = datasets.MNIST(
    root=DATA_DIR,
    train=True,
    download=True,
    transform=train_transform
)

mnist_test = datasets.MNIST(
    root=DATA_DIR,
    train=False,
    transform=test_transform
)

if OWN_DATA_DIR.exists():
    own_dataset = ImageFolder(
        root=OWN_DATA_DIR,
        transform=train_transform
    )
    print(f"✅ Eigen dataset geladen: {len(own_dataset)} afbeeldingen")
    train_dataset = ConcatDataset([mnist_train, own_dataset])
else:
    print("⚠️ Geen eigen cijfers gevonden, alleen MNIST wordt gebruikt")
    train_dataset = mnist_train

# =====================
# Feedback Datasets (hoogwaardige gebruikersdata)
# =====================
feedback_datasets = []

if (FEEDBACK_DIR / "correct").exists():
    correct_folders = [d for d in (FEEDBACK_DIR / "correct").iterdir() if d.is_dir()]
    has_images = any(list(d.glob("*.png")) for d in correct_folders)
    if has_images:
        correct_dataset = ImageFolder(
            root=FEEDBACK_DIR / "correct",
            transform=train_transform
        )
        feedback_datasets.append(correct_dataset)
        print(f"✅ Correct feedback geladen: {len(correct_dataset)} afbeeldingen")

if (FEEDBACK_DIR / "incorrect").exists():
    incorrect_folders = [d for d in (FEEDBACK_DIR / "incorrect").iterdir() if d.is_dir()]
    has_images = any(list(d.glob("*.png")) for d in incorrect_folders)
    if has_images:
        incorrect_dataset = ImageFolder(
            root=FEEDBACK_DIR / "incorrect",
            transform=train_transform
        )
        feedback_datasets.append(incorrect_dataset)
        print(f"✅ Incorrect feedback geladen: {len(incorrect_dataset)} afbeeldingen (corrective learning)")

# Combineer alle datasets
# Feedback data is waardevoller, dus we voegen het toe aan de training mix
if feedback_datasets:
    all_datasets = [train_dataset] + feedback_datasets
    train_dataset = ConcatDataset(all_datasets)
    print(f"📊 Totale training dataset: {len(train_dataset)} afbeeldingen")
else:
    print("ℹ️ Geen feedback data gevonden")

# =====================
# Dataloaders
# =====================
train_loader = DataLoader(
    train_dataset,
    batch_size=BATCH_SIZE,
    shuffle=True
)

test_loader = DataLoader(
    mnist_test,
    batch_size=1000,
    shuffle=False
)

# =====================
# Training setup
# =====================
model = SimpleCNN().to(device)
optimizer = optim.Adam(model.parameters(), lr=LR)
# Label smoothing helpt het model beter te generaliseren
# en maakt het minder overconfident
criterion = nn.CrossEntropyLoss(label_smoothing=0.1)

# =====================
# Training loop
# =====================
for epoch in range(EPOCHS):
    model.train()
    total_loss = 0

    for data, target in train_loader:
        data, target = data.to(device), target.to(device)

        optimizer.zero_grad()
        output = model(data)
        loss = criterion(output, target)
        loss.backward()
        optimizer.step()

        total_loss += loss.item()

    print(f"Epoch {epoch + 1}/{EPOCHS} - Loss: {total_loss:.4f}")

# =====================
# Evaluatie
# =====================
model.eval()
correct = 0

with torch.no_grad():
    for data, target in test_loader:
        data, target = data.to(device), target.to(device)
        output = model(data)
        pred = output.argmax(dim=1)
        correct += pred.eq(target).sum().item()

accuracy = correct / len(mnist_test)
print(f"🎯 Test accuracy (MNIST): {accuracy:.4f}")

# =====================
# Model opslaan
# =====================
torch.save(model.state_dict(), MODEL_PATH)
print(f"✅ Model opgeslagen op: {MODEL_PATH}")
