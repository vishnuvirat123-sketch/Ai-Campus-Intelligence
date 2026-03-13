import numpy as np
import random
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
import warnings
warnings.filterwarnings('ignore')

# ---------------------------------------------------------------------------
# 1.  DROPOUT RISK MODEL (Random Forest)
# ---------------------------------------------------------------------------
_rf_model = None
_scaler = None

def _train_dropout_model():
    global _rf_model, _scaler
    random.seed(42)
    np.random.seed(42)

    # Synthetic training data: [attendance%, gpa, activity, fee_paid, social]
    X, y = [], []
    for _ in range(1000):
        att   = random.gauss(72, 15)
        gpa   = random.gauss(6.5, 1.5)
        act   = random.gauss(5, 2)
        fee   = random.choice([0, 1])          # 0=unpaid, 1=paid
        social= random.gauss(5, 2)

        # Risk probability heuristic
        risk = 0
        if att < 60:  risk += 3
        if gpa < 5.0: risk += 2
        if act < 3:   risk += 1
        if fee == 0:  risk += 2
        if social < 3:risk += 1

        label = 1 if risk >= 4 else 0  # 1 = high risk
        X.append([att, gpa, act, fee, social])
        y.append(label)

    X = np.clip(X, [0, 0, 0, 0, 0], [100, 10, 10, 1, 10])
    _scaler = StandardScaler()
    Xs = _scaler.fit_transform(X)
    _rf_model = RandomForestClassifier(n_estimators=100, random_state=42)
    _rf_model.fit(Xs, y)

_train_dropout_model()

def predict_dropout_risk(attendance_pct, gpa, activity_score, fee_paid, social_score):
    """Returns (risk_score 0-100, risk_level str)."""
    feat = np.array([[attendance_pct, gpa, activity_score,
                      1 if fee_paid else 0, social_score]])
    feat = np.clip(feat, [0, 0, 0, 0, 0], [100, 10, 10, 1, 10])
    feat_s = _scaler.transform(feat)
    proba  = _rf_model.predict_proba(feat_s)[0][1]  # prob of high risk

    # Blend with heuristic for smoother scores
    heuristic = 0.0
    if attendance_pct < 50:  heuristic += 0.35
    elif attendance_pct < 65: heuristic += 0.20
    if gpa < 4.5:  heuristic += 0.25
    elif gpa < 6.0: heuristic += 0.12
    if social_score < 3: heuristic += 0.15
    if not fee_paid: heuristic += 0.15
    if activity_score < 3: heuristic += 0.10

    combined = 0.6 * proba + 0.4 * min(heuristic, 1.0)
    score = round(combined * 100, 1)

    if score >= 70:   level = 'Critical'
    elif score >= 50: level = 'High'
    elif score >= 30: level = 'Medium'
    else:             level = 'Low'

    return score, level


# ---------------------------------------------------------------------------
# 2.  SENTIMENT ANALYSIS (keyword-based + weighted scoring)
# ---------------------------------------------------------------------------
NEGATIVE_WORDS = {
    'stressed': -2, 'overwhelmed': -2, 'depressed': -3, 'anxious': -2,
    'lonely': -2, 'hopeless': -3, 'sad': -1, 'tired': -1, 'exhausted': -2,
    'failing': -2, 'failed': -2, 'helpless': -3, 'worthless': -3,
    'scared': -2, 'afraid': -1, 'panic': -2, 'crying': -2, 'pain': -2,
    'hate': -2, 'quit': -2, 'give up': -3, 'end it': -4, 'suicidal': -5,
    'die': -4, 'pressure': -1, 'confused': -1, 'lost': -1,
}
POSITIVE_WORDS = {
    'happy': 2, 'great': 2, 'excellent': 2, 'fine': 1, 'good': 1,
    'motivated': 2, 'confident': 2, 'calm': 1, 'relaxed': 1, 'focused': 2,
    'productive': 2, 'energetic': 2, 'cheerful': 2, 'positive': 2,
    'optimistic': 2, 'enjoying': 2, 'love': 1, 'excited': 2,
}

def analyze_sentiment(text: str):
    """Returns (score -10..+10, label str, crisis_flag bool)."""
    if not text:
        return 0.0, 'Neutral', False

    lower = text.lower()
    score = 0.0
    words = lower.split()

    for word, val in NEGATIVE_WORDS.items():
        if word in lower:
            score += val
    for word, val in POSITIVE_WORDS.items():
        if word in lower:
            score += val

    crisis = score <= -4 or any(w in lower for w in ['suicidal', 'end it', 'die', 'kill myself'])
    score = max(-10, min(10, score))

    if score <= -3:   label = 'Very Negative'
    elif score <= -1: label = 'Negative'
    elif score >= 3:  label = 'Very Positive'
    elif score >= 1:  label = 'Positive'
    else:             label = 'Neutral'

    return score, label, crisis


# ---------------------------------------------------------------------------
# 3.  ENERGY ANOMALY DETECTION (Z-score)
# ---------------------------------------------------------------------------
def detect_energy_anomalies(readings: list):
    """
    readings: list of floats (kWh values)
    Returns list of bools (True = anomaly)
    """
    if len(readings) < 3:
        return [False] * len(readings)
    arr = np.array(readings, dtype=float)
    mean, std = arr.mean(), arr.std()
    if std == 0:
        return [False] * len(readings)
    z = np.abs((arr - mean) / std)
    return (z > 2.0).tolist()


# ---------------------------------------------------------------------------
# 4.  ANONYMOUS CHATBOT (rule-based with empathy)
# ---------------------------------------------------------------------------
CHATBOT_RULES = [
    (['suicidal','kill myself','end it','want to die'],
     "I'm really concerned about you. Please reach out to the counsellor immediately — they're available 24/7. You are not alone. 💙",
     True),
    (['depressed','hopeless','worthless','helpless'],
     "I hear you, and what you're feeling is valid. Our counsellors are here to help — would you like me to book a confidential appointment?",
     False),
    (['stressed','overwhelmed','anxious','panic'],
     "It sounds like you're under a lot of pressure. Try a quick breathing exercise: inhale 4s, hold 4s, exhale 4s. I can also connect you with a counsellor anytime.",
     False),
    (['fail','failed','failing','grades','exam'],
     "Academic pressure can be really tough. Have you spoken with your mentor? Academic support sessions are available — I can help schedule one.",
     False),
    (['lonely','alone','no friends','isolated'],
     "Feeling lonely is more common than you'd think. There are student clubs, peer support groups, and open events on campus. Want me to show what's happening this week?",
     False),
    (['tired','exhausted','sleep','burnout'],
     "Rest is crucial for well-being. Try to maintain a sleep schedule. If you feel this is ongoing, the wellness centre has resources for you.",
     False),
    (['bully','bullied','ragging','harassed'],
     "This is serious and should not happen to anyone. Please report this to the Anti-Ragging Cell or speak with a counsellor confidentially.",
     True),
    (['help','support','talk','someone'],
     "I'm here for you. Our counselling team is available every day. Would you like to book an anonymous appointment?",
     False),
    (['happy','good','great','fine','okay'],
     "That's wonderful to hear! Keep taking care of yourself. 😊 Is there anything else you'd like support with?",
     False),
]

DEFAULT_RESPONSE = (
    "Thank you for sharing. Remember, you're not alone — "
    "our counsellors and peer support teams are always here. "
    "Would you like help finding resources or booking an appointment?"
)

def chatbot_respond(user_message: str):
    lower = user_message.lower()
    crisis = False
    for keywords, response, is_crisis in CHATBOT_RULES:
        if any(kw in lower for kw in keywords):
            crisis = crisis or is_crisis
            return response, is_crisis
    return DEFAULT_RESPONSE, False
