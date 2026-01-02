import os
import json
import PyPDF2
from flask import Flask, request, jsonify, render_template
from google import genai
from werkzeug.utils import secure_filename

# ================= CONFIGURATION =================
# REPLACE WITH YOUR *NEW* API KEY
API_KEY = "API KEY" 

# Configure Upload Folder
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # Limit file size to 16MB

# Initialize Gemini Client
client = genai.Client(api_key=API_KEY)

# ================= HELPER FUNCTIONS =================
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        with open(pdf_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() or ""
    except Exception as e:
        print(f"Error reading PDF: {e}")
    return text

def analyze_with_gemini(resume_text, jd_text):
    # We ask Gemini to return ONLY raw JSON.
    prompt = f"""
    You are an expert Applicant Tracking System (ATS) and Technical Recruiter.
    
    JOB DESCRIPTION:
    {jd_text}
    
    RESUME TEXT:
    {resume_text}
    
    TASK:
    Compare the resume against the job description. Analyze rigorously.
    
    OUTPUT FORMAT:
    Return a valid JSON object strictly following this structure (do not add Markdown backticks):
    {{
        "match_percentage": <integer between 0 and 100>,
        "missing_keywords": [<list of string skills missing from resume>],
        "matching_keywords": [<list of string skills present in resume>],
        "summary": "<A 2-sentence professional summary of the candidate's fit>",
        "strengths": [<list of strong points>],
        "weaknesses": [<list of improvement areas>],
        "formatting_advice": "<Advice on the resume layout/structure>"
    }}
    """
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash", # Or "gemini-1.5-flash"
            contents=prompt,
            config={
                'response_mime_type': 'application/json' # Forces JSON response
            }
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return None

# ================= ROUTES =================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    # 1. Validation
    if 'resume' not in request.files:
        return jsonify({"error": "No resume file uploaded"}), 400
    
    file = request.files['resume']
    jd = request.form.get('jd', '').strip()
    
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if not jd:
        return jsonify({"error": "Job Description is required"}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        try:
            # 2. Save & Extract
            file.save(filepath)
            resume_text = extract_text_from_pdf(filepath)
            
            # 3. Analyze
            analysis_result = analyze_with_gemini(resume_text, jd)
            
            if not analysis_result:
                return jsonify({"error": "Failed to analyze resume"}), 500
                
            return jsonify(analysis_result)
            
        finally:
            # 4. Cleanup (Delete file after processing)
            if os.path.exists(filepath):
                os.remove(filepath)
    
    return jsonify({"error": "Invalid file type. Only PDF allowed."}), 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)
