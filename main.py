from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr
from typing import List, Optional
import google.generativeai as genai
import pandas as pd
from datetime import datetime
import os
import json
import logging
from pathlib import Path
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from motor.motor_asyncio import AsyncIOMotorClient
import uvicorn
import PyPDF2
import docx
from dotenv import load_dotenv
load_dotenv()


app = FastAPI(title="AI Resume Evaluator", version="1.0.0")

# Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MONGODB_URI = os.getenv("MONGODB_URI", "")
DATABASE_NAME = "resume_evaluator"
UPLOAD_DIR = Path(r"C:\Users\abina\Desktop\Resume Evaluator - mol-1\uploads")
REPORTS_DIR = Path(r"C:\Users\abina\Desktop\Resume Evaluator - mol-1\reports")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Email Configuration
SMTP_SERVER = os.getenv("SMTP_SERVER", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", ""))
SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

# Initialize Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')


# Initialize MongoDB
mongo_client = AsyncIOMotorClient(MONGODB_URI)
db = mongo_client[DATABASE_NAME]

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('resume_evaluator.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# PYDANTIC MODELS
class JobDescription(BaseModel):
    job_id: Optional[str] = None
    job_title: str
    department: str
    experience_required: str
    skills_required: List[str]
    description: str
    responsibilities: str
    threshold_score: int = 70
    created_by: str
    created_at: Optional[datetime] = None

class CandidateInfo(BaseModel):
    name: str
    email: EmailStr
    phone: str
    education: str
    additional_info: Optional[dict] = {}

class EvaluationResult(BaseModel):
    evaluation_id: Optional[str] = None
    job_id: str
    candidate_name: str
    candidate_email: EmailStr
    extracted_skills: List[str]
    experience_years: float
    technical_fit: float
    culture_fit: float
    motivation_communication: float
    project_relevance: float
    professionalism: float
    experience_match: float
    skill_match: float
    overall_score: float
    evaluation_date: Optional[datetime] = None
    status: str = "pending"  # pending, qualified, rejected



def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF using PyPDF2"""
    try:
        text = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from PDF {file_path}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to extract PDF text: {str(e)}")

def extract_text_from_docx(file_path: str) -> str:
    """Extract text from DOCX using python-docx"""
    try:
        doc = docx.Document(file_path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from DOCX {file_path}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to extract DOCX text: {str(e)}")

def extract_text_from_resume(file_path: str) -> str:
    """Extract text from resume based on file extension"""
    file_ext = Path(file_path).suffix.lower()
    
    if file_ext == '.pdf':
        return extract_text_from_pdf(file_path)
    elif file_ext in ['.docx', '.doc']:
        return extract_text_from_docx(file_path)
    else:
        raise HTTPException(status_code=400, detail="Unsupported file format. Only PDF and DOCX are supported.")

async def evaluate_resume_with_gemini(resume_text: str, job_desc: JobDescription) -> dict:
    """Evaluate resume using Gemini API"""
    try:
        prompt = f"""
You are an expert HR recruiter and resume evaluator. Analyze the following resume against the job description and provide a detailed evaluation.

JOB DESCRIPTION:
- Job Title: {job_desc.job_title}
- Department: {job_desc.department}
- Experience Required: {job_desc.experience_required}
- Required Skills: {', '.join(job_desc.skills_required)}
- Description: {job_desc.description}
- Responsibilities: {job_desc.responsibilities}

RESUME TEXT:
{resume_text}

EVALUATION INSTRUCTIONS:
Evaluate the candidate on the following parameters (score each out of 10):
1. Technical Fit - How well technical skills match the job requirements
2. Culture Fit - Professional tone, values alignment, career trajectory
3. Motivation & Communication - Clarity of expression, enthusiasm indicators
4. Project/Portfolio Relevance - Relevance of past projects to this role
5. Professionalism & Presentation - Resume quality, formatting, completeness
6. Experience Match - Years and type of experience vs requirements
7. Skill Match - Percentage of required skills present in resume

Also extract:
- Name (from resume)
- All technical skills mentioned
- Total years of experience (calculate from work history)

Calculate Overall Score as weighted average:
- Technical Fit: 25%
- Skill Match: 20%
- Experience Match: 20%
- Project Relevance: 15%
- Professionalism: 10%
- Culture Fit: 5%
- Motivation & Communication: 5%

Return ONLY valid JSON in this exact format:
{{
  "Name": "candidate name",
  "Extracted Skills": ["skill1", "skill2", "skill3"],
  "Experience Years": 3.5,
  "Technical Fit": 8.5,
  "Culture Fit": 7.0,
  "Motivation & Communication": 8.0,
  "Project/Portfolio Relevance": 9.0,
  "Professionalism & Presentation": 8.5,
  "Experience Match": 7.5,
  "Skill Match": 9.0,
  "Overall Score": 82.5
}}
"""
        
        response = model.generate_content(prompt)
        result_text = response.text.strip()
        
        # Clean the response to extract JSON
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            result_text = result_text.split("```")[1].split("```")[0].strip()
        
        evaluation = json.loads(result_text)
        logger.info(f"Successfully evaluated resume for {evaluation.get('Name', 'Unknown')}")
        return evaluation
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing error: {str(e)}\nResponse: {result_text}")
        raise HTTPException(status_code=500, detail="Failed to parse AI response")
    except Exception as e:
        logger.error(f"Gemini API error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"AI evaluation failed: {str(e)}")

def send_email(to_email: str, subject: str, body: str):
    """Send email notification"""
    try:
        msg = MIMEMultipart()
        msg['From'] = SMTP_EMAIL
        msg['To'] = ''
        msg['Subject'] = 'Interview Enquiry'
        msg.attach(MIMEText(body, 'html'))
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.send_message(msg)
        
        logger.info(f"Email sent successfully to {to_email}")
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {str(e)}")
       
        pass

def generate_email_body(candidate_name: str, score: float, qualified: bool, job_title: str) -> str:
    """Generate email body based on qualification status"""
    if qualified:
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <h2 style="color: #28a745;">Congratulations, {candidate_name}! 🎉</h2>
            <p>We are pleased to inform you that your application for the position of <strong>{job_title}</strong> has successfully passed our initial screening process.</p>
            <p><strong>Your Resume Score: {score}%</strong></p>
            <p>You will receive a Google Meet link for the next round of AI-assisted interviews within the next 24-48 hours.</p>
            <p>Please keep an eye on your inbox for further instructions.</p>
            <br>
            <p>Best regards,<br>Recruitment Team</p>
        </body>
        </html>
        """
    else:
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <h2 style="color: #dc3545;">Thank You for Your Application</h2>
            <p>Dear {candidate_name},</p>
            <p>Thank you for applying for the position of <strong>{job_title}</strong>.</p>
            <p>After careful evaluation of your resume, we regret to inform you that your profile does not meet our current requirements for this role.</p>
            <p><strong>Your Resume Score: {score}%</strong></p>
            <p>We encourage you to apply for future opportunities that match your skills and experience.</p>
            <p>We wish you the best in your job search.</p>
            <br>
            <p>Best regards,<br>Recruitment Team</p>
        </body>
        </html>
        """

async def save_to_excel(evaluation: dict, job_desc: dict):
    """Save evaluation to Excel"""
    try:
        excel_file = REPORTS_DIR / f"resume_evaluations_{datetime.now().strftime('%Y%m')}.xlsx"
        
        data = {
            "Candidate Name": evaluation["candidate_name"],
            "Email": evaluation["candidate_email"],
            "Job Title": job_desc["job_title"],
            "Extracted Skills": ", ".join(evaluation["extracted_skills"]),
            "Experience Years": evaluation["experience_years"],
            "Technical Fit": evaluation["technical_fit"],
            "Culture Fit": evaluation["culture_fit"],
            "Motivation & Communication": evaluation["motivation_communication"],
            "Project/Portfolio Relevance": evaluation["project_relevance"],
            "Professionalism & Presentation": evaluation["professionalism"],
            "Experience Match": evaluation["experience_match"],
            "Skill Match": evaluation["skill_match"],
            "Overall Score": evaluation["overall_score"],
            "Status": evaluation["status"],
            "Evaluation Date": evaluation["evaluation_date"]
        }
        
        if excel_file.exists():
            df_existing = pd.read_excel(excel_file)
            df_new = pd.DataFrame([data])
            df = pd.concat([df_existing, df_new], ignore_index=True)
        else:
            df = pd.DataFrame([data])
        
        df.to_excel(excel_file, index=False, engine='openpyxl')
        logger.info(f"Evaluation saved to Excel: {excel_file}")
        
    except Exception as e:
        logger.error(f"Failed to save to Excel: {str(e)}")
        # Don't raise - Excel failure shouldn't stop the process
        pass

# API ENDPOINTS
@app.post("/api/jobs/create")
async def create_job(job: JobDescription):
    """HR creates a new job posting"""
    try:
        job.created_at = datetime.utcnow()
        job_dict = job.dict()
        
        result = await db.jobs.insert_one(job_dict)
        job_dict["job_id"] = str(result.inserted_id)
        job_dict["_id"] = str(result.inserted_id)
        
        logger.info(f"Job created: {job.job_title} (ID: {job_dict['job_id']})")
        return {"message": "Job created successfully", "job_id": job_dict["job_id"], "job": job_dict}
    
    except Exception as e:
        logger.error(f"Failed to create job: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/jobs/list")
async def list_jobs():
    """List all available jobs"""
    try:
        jobs = []
        async for job in db.jobs.find():
            job["_id"] = str(job["_id"])
            job["job_id"] = str(job.get("_id"))
            jobs.append(job)
        return {"jobs": jobs}
    except Exception as e:
        logger.error(f"Failed to list jobs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/candidates/submit-resume")
async def submit_resume(
    job_id: str = Form(...),
    name: str = Form(...),
    email: EmailStr = Form(...),
    phone: str = Form(...),
    education: str = Form(...),
    resume: UploadFile = File(...)
):
    """Candidate submits resume for evaluation"""
    try:
        # Validate file format
        if not resume.filename.lower().endswith(('.pdf', '.docx', '.doc')):
            raise HTTPException(status_code=400, detail="Only PDF and DOCX files are allowed")
        
        # Fetch job details
        from bson import ObjectId
        job = await db.jobs.find_one({"_id": ObjectId(job_id)})
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Save uploaded file
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        file_ext = Path(resume.filename).suffix
        file_path = UPLOAD_DIR / f"{email}_{timestamp}{file_ext}"
        
        with open(file_path, "wb") as f:
            content = await resume.read()
            f.write(content)
        
        logger.info(f"Resume uploaded: {file_path}")
        
        # Extract text from resume
        resume_text = extract_text_from_resume(str(file_path))
        
        if not resume_text or len(resume_text) < 50:
            raise HTTPException(status_code=400, detail="Could not extract sufficient text from resume. Please ensure the file is not corrupted or password-protected.")
        
        # Evaluate with Gemini
        job_desc = JobDescription(**job)
        evaluation_result = await evaluate_resume_with_gemini(resume_text, job_desc)
        
        # Prepare evaluation record
        overall_score = evaluation_result["Overall Score"]
        qualified = overall_score >= job_desc.threshold_score
        status = "qualified" if qualified else "rejected"
        
        evaluation = {
            "job_id": job_id,
            "candidate_name": name,
            "candidate_email": email,
            "candidate_phone": phone,
            "candidate_education": education,
            "extracted_skills": evaluation_result["Extracted Skills"],
            "experience_years": evaluation_result["Experience Years"],
            "technical_fit": evaluation_result["Technical Fit"],
            "culture_fit": evaluation_result["Culture Fit"],
            "motivation_communication": evaluation_result["Motivation & Communication"],
            "project_relevance": evaluation_result["Project/Portfolio Relevance"],
            "professionalism": evaluation_result["Professionalism & Presentation"],
            "experience_match": evaluation_result["Experience Match"],
            "skill_match": evaluation_result["Skill Match"],
            "overall_score": overall_score,
            "status": status,
            "evaluation_date": datetime.utcnow(),
            "resume_path": str(file_path)
        }
        
        # Save to MongoDB
        result = await db.evaluations.insert_one(evaluation)
        evaluation["evaluation_id"] = str(result.inserted_id)
        
        # Save to Excel
        await save_to_excel(evaluation, job)
        
        # Send email notification
        subject = f"Application Status: {job_desc.job_title}"
        body = generate_email_body(name, overall_score, qualified, job_desc.job_title)
        send_email(email, subject, body)
        
        logger.info(f"Evaluation completed for {name} ({email}): Score {overall_score}, Status: {status}")
        
        return {
            "message": "Resume evaluated successfully",
            "evaluation_id": evaluation["evaluation_id"],
            "overall_score": overall_score,
            "status": status,
            "qualified": qualified
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in resume submission: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/evaluations/job/{job_id}")
async def get_evaluations_by_job(job_id: str):
    """Get all evaluations for a specific job"""
    try:
        evaluations = []
        async for eval in db.evaluations.find({"job_id": job_id}):
            eval["_id"] = str(eval["_id"])
            evaluations.append(eval)
        return {"evaluations": evaluations, "count": len(evaluations)}
    except Exception as e:
        logger.error(f"Failed to fetch evaluations: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/reports/download/{year_month}")
async def download_report(year_month: str):
    """Download Excel report for specific month (format: YYYYMM)"""
    try:
        excel_file = REPORTS_DIR / f"resume_evaluations_{year_month}.xlsx"
        if not excel_file.exists():
            raise HTTPException(status_code=404, detail="Report not found")
        return FileResponse(excel_file, filename=excel_file.name)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to download report: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats/dashboard")
async def get_dashboard_stats():
    """Get dashboard statistics"""
    try:
        total_jobs = await db.jobs.count_documents({})
        total_evaluations = await db.evaluations.count_documents({})
        qualified = await db.evaluations.count_documents({"status": "qualified"})
        rejected = await db.evaluations.count_documents({"status": "rejected"})
        
        avg_score_pipeline = [
            {"$group": {"_id": None, "avg_score": {"$avg": "$overall_score"}}}
        ]
        avg_result = await db.evaluations.aggregate(avg_score_pipeline).to_list(1)
        avg_score = avg_result[0]["avg_score"] if avg_result else 0
        
        return {
            "total_jobs": total_jobs,
            "total_applications": total_evaluations,
            "qualified_candidates": qualified,
            "rejected_candidates": rejected,
            "average_score": round(avg_score, 2),
            "qualification_rate": round((qualified / total_evaluations * 100), 2) if total_evaluations > 0 else 0
        }
    except Exception as e:
        logger.error(f"Failed to get stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow()}


# STARTUP
if __name__ == "__main__":
    print("=" * 60)
    print("🚀 AI Resume Evaluator System Starting...")
    print("=" * 60)
    print(f"📁 Upload Directory: {UPLOAD_DIR}")
    print(f"📊 Reports Directory: {REPORTS_DIR}")
    print(f"🗄️  MongoDB: {MONGODB_URI}")
    print(f"📧 Email: {SMTP_EMAIL}")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")