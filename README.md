# Cloud Research Paper Assistant

A cloud-based research paper assistant powered by Retrieval-Augmented Generation (RAG), built with FastAPI, Google Gemini, ChromaDB, AWS, and Terraform.

## Project Overview

This project allows users to upload research papers in PDF format and ask questions about their contents. Instead of relying solely on the language model's existing knowledge, the system retrieves relevant information from the uploaded document to generate grounded answers.

The application combines an AI-powered backend, a web frontend, and cloud infrastructure managed through Terraform.

## Key Features

- PDF upload and text extraction
- Document chunking and local embedding generation
- Semantic retrieval using ChromaDB
- Local Cross-Encoder reranking using ONNX Runtime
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
    I --> K[Vector Retrieval - Top 10]
    K --> M[Cross-Encoder Reranker]
    M --> N[Selected Top 4 Chunks]
    K -->|Reranker unavailable| N
    N --> L[Google Gemini]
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
3. The 10 most similar document chunks are retrieved from ChromaDB.
4. A local Cross-Encoder reranker re-orders them by relevance to the question and the
   best 4 are kept (falls back to the vector search Top 4 if the reranker is unavailable).
5. The selected context and question are provided to Gemini.
6. The generated answer is returned to the frontend.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Language Model | Google Gemini |
| Vector Database | ChromaDB |
| Reranking | Cross-Encoder, ONNX Runtime |
| Object Storage | Amazon S3 |
| Cloud Computing | Amazon EC2 |
| Reverse Proxy | Nginx |
| Service Management | systemd |
| Infrastructure as Code | Terraform |
| Secret Management | AWS Systems Manager Parameter Store |
| Version Control | Git and GitHub |

## Cloud Infrastructure

The application infrastructure is managed using Terraform and deployed in the AWS us-east-2 region.

The cloud configuration includes:

- Amazon EC2 application server with persistent EBS storage.
- Private Amazon S3 bucket with server-side encryption and Block Public Access.
- EC2 instance role and scoped IAM permissions without hardcoded AWS credentials.
- Custom VPC, public subnet, internet gateway, and security groups.
- AWS Systems Manager Session Manager access without opening SSH ports.
- AWS Systems Manager Parameter Store SecureString for Gemini API key management.
- Temporary IP-restricted HTTP access for controlled team testing.
- Nginx reverse proxy and systemd service management.
- Local persistent storage for ChromaDB and SQLite.

The architecture prioritizes cost efficiency, simplicity, and security for an academic MVP rather than production-scale availability.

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

## Final Project Presentation

The final project presentation summarizes the system architecture, cloud infrastructure, RAG pipeline, reranker integration, testing results, engineering trade-offs, and future improvements.

- [Final Project Presentation (PDF)](Cloud%20Research%20Paper%20Assistant.pdf)

## Testing and Validation

The application was evaluated through automated backend testing, manual functional testing, cloud infrastructure validation, and final end-to-end integration testing.

### Functional Testing

The initial manual functional evaluation used a synthetic three-page research paper.

| Test Scenario | Result |
|---|---|
| PDF upload and processing | Passed |
| Research paper summarization | Passed |
| Numerical information extraction | Passed |
| Technical detail retrieval | Passed |
| Document-based reasoning | Passed |
| Handling missing information | Passed |
| Correction of incorrect assumptions | Passed |

### Initial Cloud Integration Testing

Initial cloud integration validation was completed on December 4, 2026.

| Test Scenario | Result |
|---|---|
| Backend automated tests | 66/66 Passed |
| Clean Python environment installation | Passed |
| Dependency compatibility verification | Passed |
| Terraform initialization | Passed |
| Terraform formatting and validation | Passed |
| EC2 stop/start service recovery | Passed |
| Existing document persistence | Passed |
| S3 object storage verification | Passed |
| Team cross-device access | Passed |
| Cloud source code consistency | 14/14 Matched |
| Final end-to-end RAG workflow | Passed |
| Citation accuracy for final single-page test | Passed |

All seven pinned OpenTelemetry dependency versions matched the working EC2 environment.

The final integrated application successfully demonstrated PDF processing, semantic retrieval, Gemini-powered question answering, and source reference presentation.

These results validate the tested academic MVP workflows but do not establish production-level reliability or comprehensive citation accuracy.

Detailed test procedures, results, and known issues are documented in [Integration Testing](docs/integration-testing.md).

### Final Reranker Integration Testing

Final reranker integration and cloud validation were completed on December 17, 2026.

| Test Scenario | Result |
|---|---|
| Backend automated tests | 81/81 Passed |
| Python dependency compatibility | Passed |
| Reranker deployment on AWS EC2 | Passed |
| Backend and Nginx service health | Passed |
| Frontend reranker score presentation | Passed |
| Cloud source code consistency | 15/15 Matched |
| Backend requirements.txt consistency | Matched |
| Selected end-to-end demo questions | 4/4 Answered Correctly |

SHA-256 verification confirmed that all 12 backend Python source files, three frontend source files, and the backend requirements.txt were identical between the local project and the deployed EC2 application.

The Cross-Encoder reranker was successfully integrated into the existing CPU-based EC2 deployment without changing the Terraform infrastructure.

The frontend displays reranker relevance scores when available and falls back to vector similarity scores otherwise. These scores are not calibrated probabilities of answer correctness.

The four selected demonstration questions covered AWS storage, secret management, numerical information retrieval, and handling missing information.

These results demonstrate successful integration under the tested single-user conditions. They do not establish comprehensive retrieval accuracy, citation accuracy, or production-scale performance.

## Team Contributions

### Hairui Dou - Backend and AI

- FastAPI backend development
- API contract design
- PDF text extraction and chunking
- Local embedding generation
- ChromaDB integration
- Semantic retrieval
- Cross-Encoder reranker implementation and backend integration
- Reranker fallback mechanism and automated testing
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
- Frontend and backend integration
- Cloud integration and end-to-end testing
- Dependency compatibility troubleshooting
- Deployment consistency and reproducibility verification
- Integration testing documentation
- Reranker deployment and validation on AWS EC2
- Frontend integration of reranker relevance scores
- Cloud resource monitoring and final deployment consistency verification

## Known Limitations

The current implementation is designed as a functional academic MVP.

- The application runs on a single EC2 instance without high availability.
- ChromaDB and SQLite rely on local persistent storage.
- Application-level authentication and HTTPS are not implemented.
- AI-generated page citations may occasionally be inaccurate for multi-page documents.
- Answer grounding requires further systematic evaluation.
- Infrastructure provisioning is managed through Terraform, but application deployment still includes manual steps.
- Concurrent multi-user workloads and large-scale performance have not been comprehensively evaluated.
- Reranker relevance scores are not calibrated probabilities of answer correctness.
- The local reranker increases CPU and memory requirements, leaving limited memory headroom on the current EC2 instance.
- Reranking effectiveness and latency improvements have not been systematically benchmarked.

The application is suitable for controlled academic demonstrations rather than unrestricted public or production use.


## Future Improvements

- Multiple-document question answering
- Improved citation accuracy and page references
- User authentication
- Document management
- Expanded automated testing
- Improved retrieval and answer evaluation
