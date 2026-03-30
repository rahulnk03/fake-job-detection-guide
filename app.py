import streamlit as st
import joblib
import pandas as pd
import re
from PIL import Image
import pytesseract
import os

# --- 0. CONFIGURATION (MAC FIX) ---
path_m1 = r'/opt/homebrew/bin/tesseract'
path_intel = r'/usr/local/bin/tesseract'
if os.path.exists(path_m1):
    pytesseract.pytesseract.tesseract_cmd = path_m1
elif os.path.exists(path_intel):
    pytesseract.pytesseract.tesseract_cmd = path_intel

# --- 1. Load Model ---
try:
    model = joblib.load('model.pkl')
except:
    st.error("⚠️ Model file not found!")
    st.stop()

def clean_text(text):
    text = re.sub(r'[^a-zA-Z\s]', '', text) 
    text = text.lower() 
    return text

# --- 2. SMART PATTERN DETECTOR (The Logic Upgrade) ---
def scan_for_scam_patterns(text):
    text = text.lower()
    flags = []
    
    # PATTERN 1: The "Easy Money" Promise
    # Looks for things like "Salary: 1 hour" or "Payment: daily"
    # Matches: "Salary: 1 hour", "Income daily", "Pay per hour"
    if re.search(r'(salary|income|pay).*?(hour|daily|day|week)', text):
        flags.append("Suspicious Wage Structure (e.g., 'Salary per hour')")

    # PATTERN 2: Specific Currency Formatting
    # Looks for any number followed immediately by Rs/Rupees
    # Matches: "2400 Rs", "5000Rupees", "100 rs"
    if re.search(r'\d+\s*(rs|rupees|inr)', text):
        flags.append("Specific Cash Promise (e.g., '2400 Rs')")

    # PATTERN 3: The "No Experience" Trap
    # Matches: "No experience", "fresher welcome", "start immediately"
    if re.search(r'(no experience|start immediately|students)', text):
        flags.append("Targeting Vulnerable Groups ('No experience' required)")

    # PATTERN 4: Recruitment on Chat Apps
    # Matches: "WhatsApp", "Telegram", "Message me"
    if re.search(r'(whatsapp|telegram|message)', text):
        flags.append("Unprofessional Contact Method (WhatsApp/Telegram)")

    return flags

# --- 3. UI SETUP ---
st.set_page_config(page_title="Fake Job Detector", page_icon="🕵️")
st.title("🕵️ AI Fake Job Hunt")
st.markdown("### Pattern-Based Scam Analysis")

# --- 4. INPUTS ---
col1, col2 = st.columns([2, 1])
with col1:
    input_method = st.radio("Input Source:", ["Paste Text", "Upload Screenshot"], horizontal=True)

with col2:
    st.caption("Verify Metadata:")
    has_logo = st.checkbox("Has Company Logo?", value=False)
    has_profile = st.checkbox("Has Detailed Profile?", value=False)

job_description = ""

if input_method == "Paste Text":
    job_description = st.text_area("Paste text here:", height=200)
else:
    uploaded_file = st.file_uploader("Upload Ad Image", type=["png", "jpg", "jpeg"])
    if uploaded_file:
        image = Image.open(uploaded_file)
        st.image(image, caption='Ad Preview', width=300)
        with st.spinner("Extracting text patterns..."):
            job_description = pytesseract.image_to_string(image)
        
        with st.expander("🔍 View Extracted Text"):
            st.text(job_description)

# --- 5. ANALYSIS ---
if st.button("Run Analysis", type="primary"):
    if not job_description:
        st.warning("Please provide input first.")
    else:
        # A. Run the Smart Pattern Scan
        detected_patterns = scan_for_scam_patterns(job_description)
        
        # B. Prepare Data for RF Model
        clean_desc = clean_text(job_description)
        input_data = pd.DataFrame({
            'text_data': [clean_desc],
            'has_logo': [1 if has_logo else 0],
            'has_profile': [1 if has_profile else 0],
            'desc_length': [len(job_description)]
        })

        # C. Get Base Prediction
        prediction = model.predict(input_data)[0]
        probability = model.predict_proba(input_data)[0][1]

        # D. PATTERN OVERRIDE LOGIC
        # If we find 2 or more strong scam patterns, we classify as Fake
        # regardless of what the Random Forest (or the logo) says.
        if len(detected_patterns) >= 1:
            final_prediction = 1
            final_prob = max(probability, 0.90) # Boost confidence
            override = True
        else:
            final_prediction = prediction
            final_prob = probability
            override = False

        # --- 6. DISPLAY RESULTS ---
        st.divider()
        
        if final_prediction == 1:
            st.error("🚨 FAKE JOB DETECTED")
            st.progress(int(final_prob * 100))
            
            # Show exactly WHY (The Patterns)
            st.write("### 🚩 Detected Scam Patterns:")
            if detected_patterns:
                for p in detected_patterns:
                    st.write(f"- {p}")
            else:
                st.write("- General Scam Language Detected")

            if override:
                st.info("ℹ️ **AI Analysis:** The model detected structural scam patterns (like 'Hourly Salary' or 'Cash Promises') that override the presence of a legitimate logo.")

        else:
            st.success("✅ LIKELY REAL JOB")
            st.progress(int((1-final_prob) * 100))
            st.write("No suspicious patterns detected.")