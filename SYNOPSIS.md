# AI-Based Mock Interview Assistant with Resume Analysis and Performance Feedback

**Application name:** Intervue  
**Student name:** [FILL]  
**Roll number:** [FILL]  
**Course / department:** [FILL]  
**College:** [FILL]  
**Project guide:** [FILL]  
**Team members and roles:** [FILL]

## Abstract
Intervue is a web-based interview preparation application that combines resume text extraction, configurable AI question generation and structured answer feedback. Users can create accounts, practice five-question interviews and review private reports. The application uses Python/FastAPI for backend APIs, HTML/CSS/JavaScript for the interface, a normalised SQLite database accessed through the SQLAlchemy ORM for persistence, PyMuPDF for PDF extraction and OpenRouter or Gemini for AI generation. Scores are computed from validated AI rubric ratings and presented as practice estimates rather than hiring decisions.

## Problem statement
Students often lack convenient access to repeated mock interviews and feedback tailored to their experience. Generic question lists may not reflect their resume or target role. A structured, resume-informed practice environment can help them identify weaknesses and refine answers, subject to the limitations of AI-generated feedback.

## Objectives
1. Provide authenticated accounts and private interview history.
2. Extract readable text from PDF resumes with review and consent.
3. Generate role-, difficulty- and resume-informed interview questions.
4. Save ordered text answers in resumable sessions.
5. Provide answer-specific feedback, improvement suggestions and rubric scores.
6. Offer persistent reports, dashboard summaries and export.

## Functional modules
- Registration, login, logout and session authentication.
- Resume PDF upload and text extraction.
- AI question generation.
- Mock interview session management.
- Answer evaluation and AI feedback.
- Performance score aggregation.
- Private history, report export and data deletion.
- Normalized database design: 9 related tables (users, sessions, resumes, interviews, questions, answers, evaluations, rubric criteria, reports) with primary keys, foreign keys, unique constraints and cascading deletes.

## Architecture
Browser interface → FastAPI APIs → authentication/validation → PDF processing, SQLite storage via the SQLAlchemy ORM and the selected AI provider.

## Technologies and requirements
Python 3.11+ recommended; FastAPI, Uvicorn, Pydantic, SQLAlchemy ORM over the built-in SQLite database, PyMuPDF, HTTPX, python-dotenv and vanilla HTML/CSS/JS. A modern browser and ordinary laptop are sufficient for the API-based local application; 8 GB RAM recommended. Internet, provider credentials and an available model are required for live AI features. No GPU, microphone or webcam is needed.

## Workflow
Register/Login → Upload and Review Resume → Select Role/Type/Difficulty → Consent → Generate Questions → Submit Five Answers → AI Evaluation → Calculate Scores → View/Export Report → Revisit History.

## Implementation and verification status
The application code implements the modules above. Automated tests verify local flows and simulated provider responses. Live provider connectivity, model output quality and account quota require verification with the owner's API credentials. No locally trained model or measured learning-improvement claim is made.

## Scoring
Each of five answers is rated on relevance, correctness, completeness and clarity from 0 to 10. The overall score is the equal-weighted mean of these twenty values. The ratings themselves are model judgments; the score is not a validated hiring assessment.

## Limitations
Text-based PDFs only; OCR, voice/video, email verification and password recovery are not included. AI outputs can be inaccurate or inconsistent. The local SQLite database file is not encrypted, so the laptop and the database file must still be protected. This single-process local implementation needs additional hardening for public deployment.

## Future scope
Verified accounts, password recovery, background AI jobs, Alembic schema migrations, deployment hardening, systematic evaluation against human rubrics and optional voice practice.

## Expected outcome
A usable local interview-practice system that demonstrates backend authentication, PDF processing, REST API design, external AI integration, structured validation and persistent user-specific reporting.
