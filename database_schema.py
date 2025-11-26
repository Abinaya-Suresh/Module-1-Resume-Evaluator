"""
MongoDB Collections Schema Documentation
This file documents the database structure for the Resume Evaluator System
"""


# COLLECTION: jobs

jobs_schema = {
    "_id": "ObjectId",  # Auto-generated MongoDB ID
    "job_id": "string",  # Same as _id, for convenience
    "job_title": "string",  # e.g., "Senior Python Developer"
    "department": "string",  # e.g., "Engineering", "Sales"
    "experience_required": "string",  # e.g., "3-5 years"
    "skills_required": ["array of strings"],  # ["Python", "FastAPI", "MongoDB"]
    "description": "string",  # Full job description
    "responsibilities": "string",  # Role responsibilities
    "threshold_score": "integer",  # Minimum score to qualify (0-100)
    "created_by": "string",  # HR email
    "created_at": "datetime",  # UTC timestamp
}

# Sample Document
jobs_example = {
    "_id": "65abc123def456789",
    "job_id": "65abc123def456789",
    "job_title": "Senior Python Developer",
    "department": "Engineering",
    "experience_required": "3-5 years",
    "skills_required": ["Python", "FastAPI", "MongoDB", "Docker", "Machine Learning"],
    "description": "We are looking for an experienced Python developer...",
    "responsibilities": "Develop APIs, work with AI models, optimize performance...",
    "threshold_score": 70,
    "created_by": "hr@company.com",
    "created_at": "2024-11-06T10:30:00Z"
}


# COLLECTION: evaluations

evaluations_schema = {
    "_id": "ObjectId",  # Auto-generated MongoDB ID
    "evaluation_id": "string",  # Same as _id
    "job_id": "string",  # Reference to jobs collection
    "candidate_name": "string",  # From form submission
    "candidate_email": "string",  # Unique identifier
    "candidate_phone": "string",
    "candidate_education": "string",
    "extracted_skills": ["array of strings"],  # Skills found in resume
    "experience_years": "float",  # Calculated from resume
    "technical_fit": "float",  # Score 0-10
    "culture_fit": "float",  # Score 0-10
    "motivation_communication": "float",  # Score 0-10
    "project_relevance": "float",  # Score 0-10
    "professionalism": "float",  # Score 0-10
    "experience_match": "float",  # Score 0-10
    "skill_match": "float",  # Score 0-10
    "overall_score": "float",  # Weighted average (0-100)
    "status": "string",  # "pending", "qualified", "rejected"
    "evaluation_date": "datetime",  # UTC timestamp
    "resume_path": "string",  # File path to uploaded resume
}

# Sample Document
evaluations_example = {
    "_id": "65xyz789abc123",
    "evaluation_id": "65xyz789abc123",
    "job_id": "65abc123def456789",
    "candidate_name": "John Doe",
    "candidate_email": "john.doe@example.com",
    "candidate_phone": "+1234567890",
    "candidate_education": "Bachelor in Computer Science",
    "extracted_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
    "experience_years": 4.5,
    "technical_fit": 8.5,
    "culture_fit": 7.5,
    "motivation_communication": 8.0,
    "project_relevance": 9.0,
    "professionalism": 8.5,
    "experience_match": 8.0,
    "skill_match": 7.5,
    "overall_score": 82.5,
    "status": "qualified",
    "evaluation_date": "2024-11-06T14:30:00Z",
    "resume_path": "uploads/resumes/john.doe@example.com_20241106143000_resume.pdf"
}


# INDEXES FOR OPTIMIZATION

"""
Run these commands in MongoDB shell to create indexes:

use resume_evaluator

// Index on job_id for faster lookups
db.evaluations.createIndex({ "job_id": 1 })

// Compound index for filtering by job and date
db.evaluations.createIndex({ "job_id": 1, "evaluation_date": -1 })

// Index on candidate email to prevent duplicates
db.evaluations.createIndex({ "candidate_email": 1, "job_id": 1 }, { unique: true })

// Index on status for filtering
db.evaluations.createIndex({ "status": 1 })

// Index on overall_score for sorting
db.evaluations.createIndex({ "overall_score": -1 })

// Index on job creation date
db.jobs.createIndex({ "created_at": -1 })
"""


# QUERIES EXAMPLES

# 1. Find all qualified candidates for a job
query_qualified = {
    "job_id": "65abc123def456789",
    "status": "qualified"
}

# 2. Find candidates with score > 80
query_high_scorers = {
    "overall_score": {"$gte": 80}
}

# 3. Find candidates with specific skills
query_skills = {
    "extracted_skills": {"$in": ["Python", "Machine Learning"]}
}

# 4. Aggregate: Average score per job
aggregate_avg_score = [
    {
        "$group": {
            "_id": "$job_id",
            "avg_score": {"$avg": "$overall_score"},
            "total_candidates": {"$sum": 1}
        }
    }
]

# 5. Find recent evaluations (last 7 days)
from datetime import datetime, timedelta
query_recent = {
    "evaluation_date": {
        "$gte": datetime.utcnow() - timedelta(days=7)
    }
}

# DATA VALIDATION RULES

"""
MongoDB Validation Schema (Optional but recommended)

db.createCollection("evaluations", {
   validator: {
      $jsonSchema: {
         bsonType: "object",
         required: ["job_id", "candidate_email", "overall_score", "status"],
         properties: {
            job_id: {
               bsonType: "string",
               description: "must be a string and is required"
            },
            candidate_email: {
               bsonType: "string",
               pattern: "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$",
               description: "must be a valid email"
            },
            overall_score: {
               bsonType: "double",
               minimum: 0,
               maximum: 100,
               description: "must be between 0 and 100"
            },
            status: {
               enum: ["pending", "qualified", "rejected"],
               description: "can only be one of the enum values"
            }
         }
      }
   }
})
"""