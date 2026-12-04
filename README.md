# Cloud Research Paper Assistant

A cloud-based research paper assistant powered by Retrieval-Augmented Generation (RAG), built with FastAPI, Google Gemini, ChromaDB, AWS, and Terraform.

## Project Overview

This project allows users to upload research papers in PDF format and ask questions about their contents. Instead of relying solely on the language model's existing knowledge, the system retrieves relevant information from the uploaded document to generate grounded answers.

The application combines an AI-powered backend, a web frontend, and cloud infrastructure managed through Terraform.

## Key Features

- PDF upload and text extraction
- Document chunking and local embedding generation
- Semantic retrieval using ChromaDB
- RAG-based question answering using Google Gemini
- Multilingual question support
- Document-grounded answer generation
- PDF storage in Amazon S3
- AWS EC2 deployment
- Infrastructure as Code with Terraform

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Web Frontend]
    B --> C[Nginx]
    C --> D[FastAPI Backend]
    D --> E[Amazon S3]
    D --> F[PDF Text Extraction]
    F --> G[Text Chunking]
    G --> H[Embedding Model]
    H --> I[ChromaDB]
    D --> J[Question Processing]
    J --> I
    I --> K[Relevant Document Chunks]
    K --> L[Google Gemini]
    L --> D
```

## RAG Pipeline

### Document Processing

1. The user uploads a PDF through the web interface.
2. The backend processes the PDF and stores it in Amazon S3.
3. Text is extracted and divided into smaller chunks.
4. The chunks are converted into vector embeddings.
5. The embeddings are stored in ChromaDB.

### Question Answering

1. The user submits a question.
2. Non-English questions are translated into English for retrieval.
3. Relevant document chunks are retrieved from ChromaDB.
4. The retrieved context and question are provided to Gemini.
5. The generated answer is returned to the frontend.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Language Model | Google Gemini |
| Vector Database | ChromaDB |
| Object Storage | Amazon S3 |
| Cloud Computing | Amazon EC2 |
| Reverse Proxy | Nginx |
| Service Management | systemd |
| Infrastructure as Code | Terraform |
| Secret Management | AWS Systems Manager Parameter Store |
| Version Control | Git and GitHub |

## Cloud Infrastructure

The application infrastructure is managed using Terraform.

The cloud configuration includes:

- Amazon EC2 application server
- Private Amazon S3 bucket with server-side encryption
- IAM roles and least-privilege permissions
- VPC and security groups
- AWS Systems Manager access
- Secure API key management
- Nginx and systemd deployment configuration

## Repository Structure

- `backend/`: FastAPI backend and RAG pipeline
- `frontend/`: Web interface for PDF upload and question answering
- `deployment/`: Application deployment scripts and service configurations
- `infra/`: Terraform infrastructure configuration
- `docs/`: Project documentation and deployment instructions
- `.gitignore`: Rules for excluding secrets, runtime data, and generated files
- `README.md`: Project overview and documentation

## Setup and Deployment

Refer to the following documentation for setup, deployment, and testing:

- [API Contract](docs/api-contract.md)
- [Backend Deployment](docs/backend-deployment.md)
- [RAG Pipeline](docs/rag-pipeline.md)
- [Cloud Architecture](docs/cloud-architecture.md)
- [Cloud Deployment](docs/cloud-deployment.md)
- [Integration Testing](docs/integration-testing.md)

The application requires appropriate Python dependencies, Gemini API access, AWS configuration, and environment variables.

API keys, credentials, Terraform state files, and local runtime data must not be committed to the repository.

## Testing and Validation

The deployed application was manually evaluated using a synthetic three-page research paper.

| Test Scenario | Result |
|---|---|
| PDF upload and processing | Passed |
| Research paper summarization | Passed |
| Numerical information extraction | Passed |
| Technical detail retrieval | Passed |
| Document-based reasoning | Passed |
| Handling missing information | Passed |
| Correction of incorrect assumptions | Passed |

These results represent the initial functional demonstration using a single test document. Additional testing is required to evaluate general reliability and validate the final integrated version.

## Team Contributions

### Hairui Dou - Backend and AI

- FastAPI backend development
- API contract design
- PDF text extraction and chunking
- Local embedding generation
- ChromaDB integration
- Semantic retrieval
- RAG answer generation
- Gemini API integration
- Multilingual question processing
- Backend S3 integration
- Backend testing and documentation

### Jing-Yang Wang - Frontend and Cloud Infrastructure

- Web interface development
- AWS infrastructure design
- Terraform configuration
- EC2 and S3 provisioning
- IAM permissions and network security
- Application deployment
- Nginx and systemd configuration
- Cloud deployment documentation

## Future Improvements

- Multiple-document question answering
- Improved citation accuracy and page references
- User authentication
- Document management
- Expanded automated testing
- Improved retrieval and answer evaluation
