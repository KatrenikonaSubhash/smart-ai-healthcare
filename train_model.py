import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

np.random.seed(42)
n_samples = 2000

# Generate realistic clinical vitals
age = np.random.randint(18, 85, n_samples)
heart_rate = np.random.normal(78, 18, n_samples).clip(45, 160)
spo2 = np.random.normal(97, 3, n_samples).clip(80, 100)
systolic_bp = np.random.normal(122, 20, n_samples).clip(80, 200)
temperature = np.random.normal(36.8, 0.7, n_samples).clip(35.0, 40.5)

# Define clinical high-risk label (1 = High Risk, 0 = Normal)
risk_score = (
    (heart_rate > 110).astype(int) * 2
    + (heart_rate < 52).astype(int) * 2
    + (spo2 < 92).astype(int) * 3
    + (systolic_bp > 150).astype(int) * 2
    + (temperature > 38.3).astype(int) * 2
    + (age > 65).astype(int) * 1
)
high_risk = (risk_score >= 3).astype(int)

df = pd.DataFrame({
    "age": age,
    "heart_rate": np.round(heart_rate, 1),
    "spo2": np.round(spo2, 1),
    "systolic_bp": np.round(systolic_bp, 1),
    "temperature": np.round(temperature, 1),
    "high_risk": high_risk,
})

X = df[["age", "heart_rate", "spo2", "systolic_bp", "temperature"]]
y = df["high_risk"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

model = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=42)
model.fit(X_train, y_train)

print("Model Evaluation:\n", classification_report(y_test, model.predict(X_test)))

os.makedirs("models", exist_ok=True)
joblib.dump(model, "models/risk_model.joblib")
print("Saved model to models/risk_model.joblib")